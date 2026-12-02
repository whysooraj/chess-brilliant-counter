import os
import re
import uuid
import threading
from typing import Dict, Any, List
from pathlib import Path
from fastapi import FastAPI, BackgroundTasks, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from src.app import BrilliantCounterApp
from src.db import Database
from src.parser import parse_game
from src.engine import StockfishEngine

from fastapi.staticfiles import StaticFiles

app = FastAPI(title="Chess.com Brilliant Counter Web")

BASE_DIR = Path(__file__).resolve().parent.parent
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "web" / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "web" / "templates"))

# In-memory job tracker for real-time progress
JOBS: Dict[str, Dict[str, Any]] = {}

class AnalysisRequest(BaseModel):
    username: str
    mode: str = "quick" # "quick" (last 100 games) or "full" (all archives)

def run_analysis_worker(job_id: str, username: str, mode: str):
    job = JOBS[job_id]
    try:
        job["status"] = "syncing"
        job["message"] = f"Fetching games from Chess.com for {username}..."
        
        db_path = str(BASE_DIR / "data" / f"user_{username}.db")
        app_instance = BrilliantCounterApp(username=username, db_path=db_path)
        
        archives = app_instance.downloader.fetch_archives_list()
        if not archives:
            job["status"] = "failed"
            job["error"] = f"Player '{username}' not found or has no games on Chess.com"
            return
            
        if mode == "quick":
            # Just take the latest 2 monthly archives
            archives = archives[-2:]
            
        total_games = 0
        total_candidates = 0
        
        for i, arch in enumerate(archives):
            job["message"] = f"Downloading archive {i+1} of {len(archives)}..."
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
                
                cands = [(f"cand_{m['id']}", m["game_id"], m["id"], m["candidate_reason"]) for m in moves_list if m["is_candidate"]]
                if cands:
                    with app_instance.db.get_connection() as conn:
                        conn.executemany("""
                            INSERT OR IGNORE INTO candidate_moves (id, game_id, move_id, reason, status)
                            VALUES (?, ?, ?, ?, 'pending')
                        """, cands)
                    total_candidates += len(cands)
                total_games += 1

        job["total_games"] = total_games
        job["total_candidates"] = total_candidates
        job["status"] = "analyzing"
        job["message"] = f"Analyzing {total_candidates} tactical candidate positions with Stockfish 18..."

        # Pass B deep verification
        app_instance.init_engine(threads=4, hash_mb=512)
        
        with app_instance.db.get_connection() as conn:
            cur = conn.execute("""
                SELECT c.id as cand_id, c.game_id, c.move_id, c.reason,
                       m.fen_before, m.uci, m.san, m.move_number, m.color,
                       g.player_rating, g.opponent_username, g.date
                FROM candidate_moves c
                JOIN moves m ON c.move_id = m.id
                JOIN games g ON c.game_id = g.id
                WHERE c.status = 'pending'
            """)
            pending = cur.fetchall()

        if mode == "quick" and len(pending) > 60:
            pending = pending[:60] # Fast turnaround for web UI

        job["pending_count"] = len(pending)
        job["processed_count"] = 0

        for idx, row in enumerate(pending):
            res = app_instance.classifier.verify_candidate(
                app_instance.engine,
                fen_before=row["fen_before"],
                move_uci=row["uci"],
                player_rating=row["player_rating"] or 1500
            )

            ver_id = f"ver_{row['cand_id']}"
            with app_instance.db.get_connection() as conn:
                conn.execute("""
                    INSERT OR REPLACE INTO verified_brilliants (
                        id, candidate_id, game_id, move_id, classification,
                        player_rating, fen_before, move_uci, move_san, best_uci,
                        eval_before, eval_after, acceptance_eval, continuation, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    ver_id, row["cand_id"], row["game_id"], row["move_id"], res["classification"],
                    row["player_rating"], row["fen_before"], row["uci"], row["san"], res["best_uci"],
                    res["eval_before"], res["eval_after"], res["acceptance_eval"], res["continuation"], res["notes"]
                ))
                conn.execute("UPDATE candidate_moves SET status = 'completed' WHERE id = ?", (row["cand_id"],))

            job["processed_count"] = idx + 1
            job["progress"] = int(((idx + 1) / max(1, len(pending))) * 100)

        app_instance.close()

        # Gather final report
        with app_instance.db.get_connection() as conn:
            confirmed = conn.execute("SELECT COUNT(*) FROM verified_brilliants WHERE classification = 'brilliant'").fetchone()[0]
            borderline = conn.execute("SELECT COUNT(*) FROM verified_brilliants WHERE classification = 'borderline'").fetchone()[0]
            cur = conn.execute("""
                SELECT v.classification, v.move_san, v.eval_after, v.continuation,
                       m.move_number, m.fen_before, m.color,
                       g.date, g.opponent_username, g.player_rating, g.url
                FROM verified_brilliants v
                JOIN moves m ON v.move_id = m.id
                JOIN games g ON v.game_id = g.id
                WHERE v.classification = 'brilliant'
                ORDER BY g.date DESC
            """)
            brilliants = [dict(r) for r in cur.fetchall()]

        job["status"] = "completed"
        job["confirmed_brilliants"] = confirmed
        job["borderline_candidates"] = borderline
        job["results"] = brilliants
        job["message"] = "Analysis complete!"

    except Exception as e:
        job["status"] = "failed"
        job["error"] = str(e)

@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(request=request, name="index.html", context={})

@app.post("/api/analyze")
def start_analysis(req: AnalysisRequest, background_tasks: BackgroundTasks):
    username = req.username.strip().lower()
    if not re.fullmatch(r"[a-z0-9_-]{1,64}", username):
        raise HTTPException(status_code=400, detail="Invalid username")

    job_id = str(uuid.uuid4())
    JOBS[job_id] = {
        "job_id": job_id,
        "username": username,
        "mode": req.mode,
        "status": "queued",
        "progress": 0,
        "message": "Job queued...",
        "total_games": 0,
        "total_candidates": 0,
        "processed_count": 0,
        "confirmed_brilliants": 0,
        "borderline_candidates": 0,
        "results": []
    }

    background_tasks.add_task(run_analysis_worker, job_id, username, req.mode)
    return {"job_id": job_id, "status": "queued"}

@app.get("/api/status/{job_id}")
def get_status(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job
