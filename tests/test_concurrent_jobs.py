import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from src.classifier import CLASSIFICATION_VERIFIED_BRILLIANT
from src.db import Database
import web.server as server
from web.server import app


SAMPLE_PGN_1 = """[Event "Game 1"]
[Site "Chess.com"]
[Date "2025.01.01"]
[White "testuser"]
[Black "opp1"]
[Result "1-0"]
[WhiteElo "1600"]
[BlackElo "1580"]

1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. Bxf7+ Kxf7 5. Nxe5+ Nxe5 6. Qh5+ 1-0
"""

SAMPLE_PGN_2 = """[Event "Game 2"]
[Site "Chess.com"]
[Date "2025.01.02"]
[White "testuser"]
[Black "opp2"]
[Result "1-0"]
[WhiteElo "1610"]
[BlackElo "1590"]

1. d4 d5 2. c4 e6 3. Nc3 Nf6 4. Bg5 Be7 5. e3 O-O 6. Nf3 1-0
"""


@pytest.fixture
def isolated_server(tmp_path):
    orig_jobs_db_path = server.JOBS_DB_PATH
    orig_jobs_db = server._jobs_db
    orig_base_dir = server.BASE_DIR
    orig_executor = server._executor

    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    server.JOBS_DB_PATH = tmp_path / "jobs.db"
    server._jobs_db = None
    server.BASE_DIR = tmp_path
    server._executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="test-sf")

    yield tmp_path

    if server._jobs_db is not None:
        server._jobs_db.close_all()
    server._jobs_db = orig_jobs_db
    server.JOBS_DB_PATH = orig_jobs_db_path
    server.BASE_DIR = orig_base_dir
    server._executor = orig_executor


def _poll_until_done(client: TestClient, job_id: str, timeout: float = 5.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        resp = client.get(f"/api/status/{job_id}")
        assert resp.status_code == 200
        data = resp.json()
        if data["status"] in ("completed", "failed", "cancelled"):
            return data
        time.sleep(0.02)
    raise AssertionError(f"Job {job_id} did not finish within {timeout}s")


def test_concurrent_jobs_same_username_isolated(isolated_server):
    mock_engine = MagicMock()
    mock_verifier = MagicMock()
    mock_verifier.verify_candidate.return_value = {
        "classification": CLASSIFICATION_VERIFIED_BRILLIANT,
        "best_uci": "c4f7",
        "eval_before": 50,
        "eval_after": 350,
        "acceptance_eval": 350,
        "continuation": "Kxf7",
        "notes": "brilliant",
    }

    call_count = 0

    def fake_fetch_archive_month(self, url, force_refresh=False):
        nonlocal call_count
        call_count += 1
        # Both jobs run concurrently against the same username DB; return game 1
        return {
            "games": [
                {
                    "url": f"https://www.chess.com/game/live/{call_count}",
                    "pgn": SAMPLE_PGN_1,
                    "time_class": "blitz",
                    "rules": "chess",
                }
            ]
        }

    with (
        patch("web.server._get_worker_engine", return_value=mock_engine),
        patch("src.classifier.BrilliantClassifier.verify_candidate", return_value=mock_verifier.verify_candidate.return_value),
        patch("src.downloader.ChessComDownloader.fetch_archives_list", return_value=["https://api.chess.com/pub/player/testuser/games/2025/01"]),
        patch("src.downloader.ChessComDownloader.fetch_archive_month", fake_fetch_archive_month),
        TestClient(app) as client,
    ):
        r1 = client.post("/api/analyze", json={"username": "testuser", "mode": "quick"})
        r2 = client.post("/api/analyze", json={"username": "testuser", "mode": "quick"})
        assert r1.status_code in (200, 202)
        assert r2.status_code in (200, 202)
        job1 = r1.json()["job_id"]
        job2 = r2.json()["job_id"]
        assert job1 != job2

        s1 = _poll_until_done(client, job1)
        s2 = _poll_until_done(client, job2)
        assert s1["status"] == "completed"
        assert s2["status"] == "completed"

        # Each job should only count its own candidates/results, never double-count
        assert s1["total_candidates"] > 0
        assert s1["confirmed_brilliants"] == s1["total_candidates"]
        assert s2["total_candidates"] == s1["total_candidates"]
        assert s2["confirmed_brilliants"] == s2["total_candidates"]

        res1 = client.get(f"/api/results/{job1}").json()
        res2 = client.get(f"/api/results/{job2}").json()
        assert res1["total_results"] == s1["confirmed_brilliants"]
        assert res2["total_results"] == s2["confirmed_brilliants"]
        assert res1["counts"][CLASSIFICATION_VERIFIED_BRILLIANT] == s1["confirmed_brilliants"]
        assert res2["counts"][CLASSIFICATION_VERIFIED_BRILLIANT] == s2["confirmed_brilliants"]


def test_lifespan_shutdown_closes_engines_and_db_connections(isolated_server):
    mock_engine = MagicMock()
    with server._engine_lock:
        server._worker_engines.append(mock_engine)

    with TestClient(app) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200

    mock_engine.close.assert_called_once()
    assert len(server._worker_engines) == 0
    assert len(server._get_jobs_db()._connections) == 0
