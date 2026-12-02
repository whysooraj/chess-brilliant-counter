import time
import threading
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from src.classifier import (
    BrilliantClassifier,
    CLASSIFICATION_UNVERIFIED,
    CLASSIFICATION_VERIFIED_BRILLIANT,
)
from src.db import Database
import web.server as server
from web.server import app


SAMPLE_PGN = """[Event "Test Game"]
[Site "Chess.com"]
[Date "2025.01.01"]
[White "testuser"]
[Black "opponent"]
[Result "1-0"]
[WhiteElo "1600"]
[BlackElo "1580"]

1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. Bxf7+ Kxf7 5. Nxe5+ Nxe5 6. Qh5+ 1-0
"""


@pytest.fixture
def isolated_server(tmp_path):
    """Isolate JOBS_DB_PATH and BASE_DIR/data to tmp_path for each test."""
    orig_jobs_db_path = server.JOBS_DB_PATH
    orig_jobs_db = server._jobs_db
    orig_base_dir = server.BASE_DIR

    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    server.JOBS_DB_PATH = tmp_path / "jobs.db"
    server._jobs_db = None
    server.BASE_DIR = tmp_path

    client = TestClient(app)
    yield client, tmp_path

    if server._jobs_db is not None:
        server._jobs_db.close_all()
    server._jobs_db = orig_jobs_db
    server.JOBS_DB_PATH = orig_jobs_db_path
    server.BASE_DIR = orig_base_dir


def _poll_until_done(client: TestClient, job_id: str, timeout: float = 5.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        resp = client.get(f"/api/status/{job_id}")
        assert resp.status_code == 200
        data = resp.json()
        if data["status"] in ("completed", "failed", "cancelled"):
            return data
        time.sleep(0.05)
    raise TimeoutError(f"Job {job_id} did not finish within {timeout}s")


def test_username_analysis_e2e(isolated_server):
    client, _ = isolated_server

    mock_engine = MagicMock()
    verdict = {
        "classification": CLASSIFICATION_VERIFIED_BRILLIANT,
        "best_uci": "c4f7",
        "eval_before": 50,
        "eval_after": 180,
        "acceptance_eval": 160,
        "continuation": "c4f7 e8f7",
        "notes": "Mocked brilliant sacrifice",
    }

    with (
        patch.object(server, "_get_worker_engine", return_value=mock_engine),
        patch(
            "src.downloader.ChessComDownloader.fetch_archives_list",
            return_value=["https://api.chess.com/pub/player/testuser/games/2025/01"],
        ),
        patch(
            "src.downloader.ChessComDownloader.fetch_archive_month",
            return_value={"games": [{"pgn": SAMPLE_PGN, "url": "https://chess.com/game/1"}]},
        ),
        patch.object(BrilliantClassifier, "verify_candidate", return_value=verdict),
    ):
        resp = client.post("/api/analyze", json={"username": "testuser", "mode": "quick"})
        assert resp.status_code == 202
        job_id = resp.json()["job_id"]

        status_data = _poll_until_done(client, job_id)
        assert status_data["status"] == "completed"
        assert status_data["total_games"] >= 1
        assert status_data["total_candidates"] >= 1

    res = client.get(f"/api/results/{job_id}")
    assert res.status_code == 200
    body = res.json()
    assert body["username"] == "testuser"
    assert body["status"] == "completed"
    assert body["counts"][CLASSIFICATION_VERIFIED_BRILLIANT] == body["total_results"]
    assert body["total_results"] >= 1
    assert all(r["classification"] == CLASSIFICATION_VERIFIED_BRILLIANT for r in body["results"])


def test_pgn_analysis_e2e(isolated_server):
    client, _ = isolated_server

    mock_engine = MagicMock()
    verdict = {
        "classification": CLASSIFICATION_VERIFIED_BRILLIANT,
        "best_uci": "c4f7",
        "eval_before": 40,
        "eval_after": 150,
        "acceptance_eval": 140,
        "continuation": "c4f7 e8f7",
        "notes": "PGN brilliant",
    }

    with (
        patch.object(server, "_get_worker_engine", return_value=mock_engine),
        patch.object(BrilliantClassifier, "verify_candidate", return_value=verdict),
    ):
        resp = client.post("/api/analyze", json={"pgn": SAMPLE_PGN, "mode": "quick"})
        assert resp.status_code == 202
        job_id = resp.json()["job_id"]

        status_data = _poll_until_done(client, job_id)
        assert status_data["status"] == "completed"

    res = client.get(f"/api/results/{job_id}")
    assert res.status_code == 200
    body = res.json()
    assert body["username"] is None
    assert body["total_results"] >= 1
    assert body["counts"][CLASSIFICATION_VERIFIED_BRILLIANT] >= 1


def test_results_pagination_404_and_share_link_template(isolated_server):
    client, _ = isolated_server

    # 404 on unknown job_id
    missing = client.get("/api/results/nonexistent-job-id")
    assert missing.status_code == 404

    # Seed a completed job with 5 results for pagination
    db = server._get_jobs_db()
    job_id = "job-page-test"
    db.create_job(job_id, "testuser", "quick")
    results = [
        {"classification": CLASSIFICATION_VERIFIED_BRILLIANT, "move_san": f"Qxh{i}+"}
        for i in range(5)
    ]
    db.update_job(job_id, status="completed", total_games=1, total_candidates=5, results=results)

    page1 = client.get(f"/api/results/{job_id}?page=1&page_size=2")
    assert page1.status_code == 200
    p1_data = page1.json()
    assert p1_data["page"] == 1
    assert p1_data["page_size"] == 2
    assert p1_data["total_results"] == 5
    assert len(p1_data["results"]) == 2

    page3 = client.get(f"/api/results/{job_id}?page=3&page_size=2")
    assert page3.status_code == 200
    assert len(page3.json()["results"]) == 1

    # Verify index.html handles ?job= via /api/results/ with error display on 404
    template_path = Path(__file__).resolve().parent.parent / "web" / "templates" / "index.html"
    html = template_path.read_text(encoding="utf-8")
    assert "params.get('job')" in html or 'params.get("job")' in html or "?job=" in html or "sharedJob" in html
    assert "/api/results/" in html
    assert "res.ok" in html


def test_job_cancellation(isolated_server):
    client, _ = isolated_server

    with patch.object(server._executor, "submit"):
        resp = client.post("/api/analyze", json={"username": "testuser", "mode": "quick"})
        assert resp.status_code == 202
        job_id = resp.json()["job_id"]

    cancel_resp = client.post(f"/api/jobs/{job_id}/cancel")
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "cancelled"

    status_resp = client.get(f"/api/status/{job_id}")
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] == "cancelled"


def test_incomplete_search_is_unverified_and_failed_job_sets_status(isolated_server):
    client, _ = isolated_server

    # 1. Incomplete engine search (search_complete=False) -> unverified, not rejected, no crash
    mock_engine = MagicMock()
    incomplete_verdict = {
        "classification": CLASSIFICATION_UNVERIFIED,
        "best_uci": None,
        "eval_before": None,
        "eval_after": None,
        "acceptance_eval": None,
        "continuation": "",
        "notes": "Incomplete engine search",
        "search_complete": False,
    }
    with (
        patch.object(server, "_get_worker_engine", return_value=mock_engine),
        patch.object(BrilliantClassifier, "verify_candidate", return_value=incomplete_verdict),
    ):
        resp = client.post("/api/analyze", json={"pgn": SAMPLE_PGN, "mode": "quick"})
        assert resp.status_code == 202
        job_id = resp.json()["job_id"]
        status_data = _poll_until_done(client, job_id)
        assert status_data["status"] == "completed"

    res = client.get(f"/api/results/{job_id}")
    assert res.status_code == 200
    body = res.json()
    assert body["counts"]["rejected"] == 0

    # Verify the underlying game DB recorded unverified (not rejected)
    _, tmp_path = isolated_server
    game_db = Database(str(tmp_path / "data" / f"pgn_{job_id}.db"))
    rows = game_db.get_connection().execute("SELECT classification FROM verified_brilliants").fetchall()
    game_db.close_all()
    classifications = [r["classification"] for r in rows]
    assert CLASSIFICATION_UNVERIFIED in classifications
    assert "rejected" not in classifications

    # 2. Failed job sets status="failed"
    with patch(
        "src.downloader.ChessComDownloader.fetch_archives_list",
        side_effect=RuntimeError("Simulated network failure"),
    ):
        resp2 = client.post("/api/analyze", json={"username": "testuser", "mode": "quick"})
        assert resp2.status_code == 202
        job_id2 = resp2.json()["job_id"]
        status_data2 = _poll_until_done(client, job_id2)
        assert status_data2["status"] == "failed"
        assert "Simulated network failure" in (status_data2.get("error") or "")


def test_database_close_all_and_fail_stale_jobs_cross_thread(tmp_path):
    db_path = tmp_path / "cross_thread.db"
    db = Database(str(db_path))

    # Create a stale job on main thread
    db.create_job("stale-1", "testuser", "quick")
    db.update_job("stale-1", status="analyzing")

    errors = []

    def worker():
        try:
            conn = db.get_connection()
            conn.execute("SELECT 1").fetchone()
            db.close()
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == []

    # fail_stale_jobs and close_all should work cleanly from main thread
    updated = db.fail_stale_jobs()
    assert updated >= 1
    job = db.get_job("stale-1")
    assert job["status"] == "failed"

    db.close_all()
