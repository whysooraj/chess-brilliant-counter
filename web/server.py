import logging
import os
import re
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from src.app import BrilliantCounterApp
from src.db import Database
from src.engine import StockfishEngine
from src.parser import parse_game

logger = logging.getLogger("web.server")
if not logger.handlers:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )

app = FastAPI(title="Chess.com Brilliant Counter Web")

BASE_DIR = Path(__file__).resolve().parent.parent
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "web" / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "web" / "templates"))

JOBS_DB_PATH = BASE_DIR / "data" / "jobs.db"
MAX_ACTIVE_JOBS = int(os.getenv("MAX_ACTIVE_JOBS", "4"))
STOCKFISH_POOL_SIZE = int(os.getenv("STOCKFISH_POOL_SIZE", "2"))

_jobs_db: Database | None = None
_jobs_db_lock = threading.Lock()

_worker_local = threading.local()
_worker_engines: List[StockfishEngine] = []
_engine_lock = threading.Lock()
_executor = ThreadPoolExecutor(max_workers=STOCKFISH_POOL_SIZE, thread_name_prefix="sf-worker")


def _get_jobs_db() -> Database:
    global _jobs_db
    with _jobs_db_lock:
        if _jobs_db is None:
            _jobs_db = Database(str(JOBS_DB_PATH))
        return _jobs_db


def _get_worker_engine() -> StockfishEngine:
    """Return a per-worker-thread StockfishEngine instance."""
    eng = getattr(_worker_local, "engine", None)
    if eng is None:
        eng = StockfishEngine(threads=1, hash_mb=256)
        _worker_local.engine = eng
        with _engine_lock:
            _worker_engines.append(eng)
    return eng


def _is_cancel_requested(job_id: str) -> bool:
    job = _get_jobs_db().get_job(job_id)
    return bool(job and job.get("cancel_requested"))


class AnalysisRequest(BaseModel):
    username: str
    mode: str = "quick"  # "quick", "standard", or "full"


def _validate_job_id(job_id: str) -> str:
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", job_id):
        raise HTTPException(status_code=400, detail="Invalid job_id")
    return job_id


def run_analysis_worker(job_id: str, username: str, mode: str):
    jobs_db = _get_jobs_db()
    app_instance: BrilliantCounterApp | None = None
    try:
        if _is_cancel_requested(job_id):
            jobs_db.update_job(job_id, status="cancelled", message="Analysis cancelled by user.")
            return

        jobs_db.update_job(
            job_id,
            status="syncing",
            message=f"Fetching games from Chess.com for {username}...",
        )
        logger.info("job=%s event=sync_start username=%s mode=%s", job_id, username, mode)

        db_path = str(BASE_DIR / "data" / f"user_{username}.db")
        app_instance = BrilliantCounterApp(username=username, db_path=db_path)

        archives = app_instance.downloader.fetch_archives_list()
        if not archives:
            jobs_db.update_job(
                job_id,
                status="failed",
                error=f"Player '{username}' not found or has no games on Chess.com",
            )
            return

        if mode == "quick":
            archives = archives[-2:]
        elif mode == "standard":
            archives = archives[-6:]
        # "full" keeps all archives without truncation

        total_games = 0
        total_candidates = 0

        for i, arch in enumerate(archives):
            if _is_cancel_requested(job_id):
                jobs_db.update_job(job_id, status="cancelled", message="Analysis cancelled by user.")
                logger.info("job=%s event=cancelled stage=sync", job_id)
                return

            jobs_db.update_job(job_id, message=f"Downloading archive {i + 1} of {len(archives)}...")
            data = app_instance.downloader.fetch_archive_month(arch, force_refresh=(i == len(archives) - 1))
            games = data.get("games", [])
            parts = arch.strip("/").split("/")
            month_str = f"{parts[-2]}-{parts[-1]}"

            for g in games:
                parsed = parse_game(g, target_username=username)
                if not parsed:
                    continue
                game_rec, moves_list = parsed
                game_rec["archive_month"] = month_str
                app_instance.db.insert_game(game_rec)
                app_instance.db.insert_moves_batch(moves_list)

                cands = [
                    (f"cand_{m['id']}", m["game_id"], m["id"], m["candidate_reason"])
                    for m in moves_list
                    if m["is_candidate"]
                ]
                if cands:
                    conn = app_instance.db.get_connection()
                    conn.executemany(
                        """
                        INSERT OR IGNORE INTO candidate_moves (id, game_id, move_id, reason, status)
                        VALUES (?, ?, ?, ?, 'pending')
                        """,
                        cands,
                    )
                    conn.commit()
                    total_candidates += len(cands)
                total_games += 1

        jobs_db.update_job(
            job_id,
            total_games=total_games,
            total_candidates=total_candidates,
            status="analyzing",
            message=f"Analyzing {total_candidates} tactical candidate positions with Stockfish 18...",
        )

        engine = _get_worker_engine()
        conn = app_instance.db.get_connection()
        pending = conn.execute(
            """
            SELECT c.id as cand_id, c.game_id, c.move_id, c.reason,
                   m.fen_before, m.uci, m.san, m.move_number, m.color,
                   g.player_rating, g.opponent_username, g.date
            FROM candidate_moves c
            JOIN moves m ON c.move_id = m.id
            JOIN games g ON c.game_id = g.id
            WHERE c.status = 'pending'
            """
        ).fetchall()

        if mode == "quick" and len(pending) > 60:
            pending = pending[:60]

        jobs_db.update_job(job_id, pending_count=len(pending), processed_count=0)

        for idx, row in enumerate(pending):
            if _is_cancel_requested(job_id):
                jobs_db.update_job(job_id, status="cancelled", message="Analysis cancelled by user.")
                logger.info("job=%s event=cancelled stage=analyze processed=%d", job_id, idx)
                return

            res = app_instance.classifier.verify_candidate(
                engine,
                fen_before=row["fen_before"],
                move_uci=row["uci"],
                player_rating=row["player_rating"] or 1500,
            )

            ver_id = f"ver_{row['cand_id']}"
            conn.execute(
                """
                INSERT OR REPLACE INTO verified_brilliants (
                    id, candidate_id, game_id, move_id, classification,
                    player_rating, fen_before, move_uci, move_san, best_uci,
                    eval_before, eval_after, acceptance_eval, continuation, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ver_id,
                    row["cand_id"],
                    row["game_id"],
                    row["move_id"],
                    res["classification"],
                    row["player_rating"],
                    row["fen_before"],
                    row["uci"],
                    row["san"],
                    res["best_uci"],
                    res["eval_before"],
                    res["eval_after"],
                    res["acceptance_eval"],
                    res["continuation"],
                    res["notes"],
                ),
            )
            conn.execute("UPDATE candidate_moves SET status = 'completed' WHERE id = ?", (row["cand_id"],))
            conn.commit()

            jobs_db.update_job(
                job_id,
                processed_count=idx + 1,
                progress=int(((idx + 1) / max(1, len(pending))) * 100),
            )

        confirmed = conn.execute(
            "SELECT COUNT(*) FROM verified_brilliants WHERE classification = 'brilliant'"
        ).fetchone()[0]
        borderline = conn.execute(
            "SELECT COUNT(*) FROM verified_brilliants WHERE classification = 'borderline'"
        ).fetchone()[0]
        brilliants = [
            dict(r)
            for r in conn.execute(
                """
                SELECT v.classification, v.move_san, v.eval_after, v.continuation,
                       m.move_number, m.fen_before, m.color,
                       g.date, g.opponent_username, g.player_rating, g.url
                FROM verified_brilliants v
                JOIN moves m ON v.move_id = m.id
                JOIN games g ON v.game_id = g.id
                WHERE v.classification = 'brilliant'
                ORDER BY g.date DESC
                """
            ).fetchall()
        ]

        jobs_db.update_job(
            job_id,
            status="completed",
            progress=100,
            verified_candidate_count=confirmed,
            borderline_count=borderline,
            confirmed_brilliants=confirmed,
            borderline_candidates=borderline,
            results=brilliants,
            message="Analysis complete!",
        )
        logger.info("job=%s event=completed confirmed=%d borderline=%d", job_id, confirmed, borderline)

    except Exception as exc:
        logger.exception("job=%s event=failed error=%s", job_id, exc)
        jobs_db.update_job(job_id, status="failed", error=str(exc))
    finally:
        if app_instance is not None:
            app_instance.close()


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(request=request, name="index.html", context={})


@app.get("/api/health")
def health():
    jobs_db = _get_jobs_db()
    return {
        "status": "ok",
        "active_jobs": jobs_db.count_active_jobs(),
        "max_active_jobs": MAX_ACTIVE_JOBS,
        "pool_workers": STOCKFISH_POOL_SIZE,
    }


@app.post("/api/analyze", status_code=202)
def start_analysis(req: AnalysisRequest):
    username = req.username.strip().lower()
    if not re.fullmatch(r"[a-z0-9_-]{1,64}", username):
        raise HTTPException(status_code=400, detail="Invalid username")
    if req.mode not in ("quick", "standard", "full"):
        raise HTTPException(status_code=400, detail="Invalid mode; expected quick, standard, or full")

    jobs_db = _get_jobs_db()
    if jobs_db.count_active_jobs() >= MAX_ACTIVE_JOBS:
        raise HTTPException(status_code=429, detail="Too many active analysis jobs; try again later")

    job_id = str(uuid.uuid4())
    jobs_db.create_job(job_id, username, req.mode)
    logger.info("job=%s event=queued username=%s mode=%s", job_id, username, req.mode)

    _executor.submit(run_analysis_worker, job_id, username, req.mode)
    return {"job_id": job_id, "status": "queued"}


@app.get("/api/status/{job_id}")
def get_status(job_id: str):
    _validate_job_id(job_id)
    job = _get_jobs_db().get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.post("/api/jobs/{job_id}/cancel")
def cancel_job(job_id: str):
    _validate_job_id(job_id)
    jobs_db = _get_jobs_db()
    job = jobs_db.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if job["status"] in ("completed", "failed", "cancelled"):
        return {"job_id": job_id, "status": job["status"]}

    if job["status"] == "queued":
        jobs_db.update_job(
            job_id,
            cancel_requested=True,
            status="cancelled",
            message="Analysis cancelled by user.",
        )
        return {"job_id": job_id, "status": "cancelled"}

    jobs_db.update_job(job_id, cancel_requested=True)
    return {"job_id": job_id, "status": job["status"], "cancel_requested": True}
