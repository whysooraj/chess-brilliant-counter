import sqlite3
import threading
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


def test_database_close_actually_closes_connection_and_close_all_is_same_thread_only(tmp_path):
    db = Database(str(tmp_path / "lifecycle.db"))
    main_conn = db.get_connection()
    worker_conn_holder = {}
    worker_ready = threading.Event()
    allow_worker_close = threading.Event()

    def worker():
        conn = db.get_connection()
        worker_conn_holder["conn"] = conn
        worker_ready.set()
        allow_worker_close.wait(timeout=5.0)
        db.close()
        try:
            conn.execute("SELECT 1")
        except sqlite3.ProgrammingError as exc:
            worker_conn_holder["exc"] = exc

    t = threading.Thread(target=worker)
    t.start()
    assert worker_ready.wait(timeout=5.0)

    # close_all() from main thread only closes main thread's connection
    db.close_all()
    with pytest.raises(sqlite3.ProgrammingError, match="Cannot operate on a closed database."):
        main_conn.execute("SELECT 1")

    # Worker connection is still open until worker closes it on its own thread
    allow_worker_close.set()
    t.join(timeout=5.0)
    assert "exc" in worker_conn_holder
    assert "Cannot operate on a closed database." in str(worker_conn_holder["exc"])
    assert len(db._connections) == 0


def test_concurrent_jobs_separate_usernames_isolated(isolated_server):
    mock_engine = MagicMock()
    verifier_result = {
        "classification": CLASSIFICATION_VERIFIED_BRILLIANT,
        "best_uci": "c4f7",
        "eval_before": 50,
        "eval_after": 350,
        "acceptance_eval": 350,
        "continuation": "Kxf7",
        "notes": "brilliant",
    }

    def fake_fetch_archive_month(self, url, force_refresh=False):
        if "alice" in url:
            return {
                "games": [
                    {
                        "url": "https://www.chess.com/game/live/101",
                        "pgn": SAMPLE_PGN_1.replace('White "testuser"', 'White "alice"'),
                        "time_class": "blitz",
                        "rules": "chess",
                    }
                ]
            }
        return {
            "games": [
                {
                    "url": "https://www.chess.com/game/live/202",
                    "pgn": SAMPLE_PGN_2.replace('White "testuser"', 'White "bob"'),
                    "time_class": "blitz",
                    "rules": "chess",
                }
            ]
        }

    with (
        patch("web.server._get_worker_engine", return_value=mock_engine),
        patch("src.classifier.BrilliantClassifier.verify_candidate", return_value=verifier_result),
        patch(
            "src.downloader.ChessComDownloader.fetch_archives_list",
            side_effect=lambda self_or_url=None, *a, **kw: ["https://api.chess.com/pub/player/alice/games/2025/01"],
        ),
        patch("src.downloader.ChessComDownloader.fetch_archive_month", fake_fetch_archive_month),
        TestClient(app) as client,
    ):
        r1 = client.post("/api/analyze", json={"username": "alice", "mode": "quick"})
        r2 = client.post("/api/analyze", json={"username": "bob", "mode": "quick"})
        assert r1.status_code in (200, 202)
        assert r2.status_code in (200, 202)
        job1, job2 = r1.json()["job_id"], r2.json()["job_id"]

        s1 = _poll_until_done(client, job1)
        s2 = _poll_until_done(client, job2)
        assert s1["status"] == "completed"
        assert s2["status"] == "completed"

        res1 = client.get(f"/api/results/{job1}").json()
        res2 = client.get(f"/api/results/{job2}").json()
        assert res1["total_results"] == s1["confirmed_brilliants"]
        assert res2["total_results"] == s2["confirmed_brilliants"]


def test_concurrent_pgn_jobs_isolated(isolated_server):
    mock_engine = MagicMock()
    verifier_result = {
        "classification": CLASSIFICATION_VERIFIED_BRILLIANT,
        "best_uci": "c4f7",
        "eval_before": 50,
        "eval_after": 350,
        "acceptance_eval": 350,
        "continuation": "Kxf7",
        "notes": "brilliant",
    }

    with (
        patch("web.server._get_worker_engine", return_value=mock_engine),
        patch("src.classifier.BrilliantClassifier.verify_candidate", return_value=verifier_result),
        TestClient(app) as client,
    ):
        r1 = client.post("/api/analyze", json={"pgn": SAMPLE_PGN_1, "mode": "quick"})
        r2 = client.post("/api/analyze", json={"pgn": SAMPLE_PGN_2, "mode": "quick"})
        assert r1.status_code in (200, 202)
        assert r2.status_code in (200, 202)
        job1, job2 = r1.json()["job_id"], r2.json()["job_id"]
        assert job1 != job2

        s1 = _poll_until_done(client, job1)
        s2 = _poll_until_done(client, job2)
        assert s1["status"] == "completed"
        assert s2["status"] == "completed"

        res1 = client.get(f"/api/results/{job1}").json()
        res2 = client.get(f"/api/results/{job2}").json()
        assert res1["total_results"] == s1["confirmed_brilliants"]
        assert res2["total_results"] == s2["confirmed_brilliants"]


def test_shutdown_while_jobs_active(isolated_server):
    mock_engine = MagicMock()
    started = threading.Event()
    release = threading.Event()

    def slow_fetch_archives(self):
        started.set()
        release.wait(timeout=5.0)
        return []

    with (
        patch("web.server._get_worker_engine", return_value=mock_engine),
        patch("src.downloader.ChessComDownloader.fetch_archives_list", slow_fetch_archives),
    ):
        with TestClient(app) as client:
            resp = client.post("/api/analyze", json={"username": "testuser", "mode": "quick"})
            assert resp.status_code in (200, 202)
            assert started.wait(timeout=5.0)
            release.set()

        assert len(server._worker_engines) == 0
        assert len(server._get_jobs_db()._connections) == 0


def test_migration_from_pre_job_id_schema(tmp_path):
    db_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(
        """
        CREATE TABLE games (
            id TEXT PRIMARY KEY,
            url TEXT,
            status TEXT DEFAULT 'pending'
        );
        CREATE TABLE engine_analyses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            game_id TEXT,
            ply INTEGER
        );
        CREATE TABLE candidate_moves (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            game_id TEXT,
            ply INTEGER,
            status TEXT DEFAULT 'pending'
        );
        CREATE TABLE verified_brilliants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            game_id TEXT,
            ply INTEGER,
            classification TEXT
        );
        """
    )
    conn.close()

    db = Database(str(db_path))
    try:
        migrated_conn = db.get_connection()
        ea_cols = {r["name"] for r in migrated_conn.execute("PRAGMA table_info(engine_analyses)").fetchall()}
        cm_cols = {r["name"] for r in migrated_conn.execute("PRAGMA table_info(candidate_moves)").fetchall()}
        vb_cols = {r["name"] for r in migrated_conn.execute("PRAGMA table_info(verified_brilliants)").fetchall()}
        assert "multipv_data" in ea_cols
        assert "job_id" in cm_cols
        assert "job_id" in vb_cols
    finally:
        db.close_all()


def test_status_results_cancel_close_connections_on_all_paths(tmp_path, monkeypatch):
    import web.server as server
    from fastapi.testclient import TestClient

    jobs_db = Database(str(tmp_path / "jobs.db"))
    monkeypatch.setattr(server, "_jobs_db", jobs_db)

    try:
        jobs_db.create_job("job-queued", "alice", "quick")
        jobs_db.create_job("job-done", "alice", "quick")
        jobs_db.update_job("job-done", status="completed")
        jobs_db.close()
        assert len(jobs_db._connections) == 0

        client = TestClient(server.app, raise_server_exceptions=False)
        # Success paths
        assert client.get("/api/status/job-queued").status_code == 200
        assert len(jobs_db._connections) == 0

        assert client.get("/api/results/job-done").status_code == 200
        assert len(jobs_db._connections) == 0

        # Early return: 404
        assert client.get("/api/status/missing-job").status_code == 404
        assert len(jobs_db._connections) == 0

        assert client.get("/api/results/missing-job").status_code == 404
        assert len(jobs_db._connections) == 0

        assert client.post("/api/jobs/missing-job/cancel").status_code == 404
        assert len(jobs_db._connections) == 0

        # Early return: already terminal
        resp = client.post("/api/jobs/job-done/cancel")
        assert resp.status_code == 200
        assert resp.json()["status"] == "completed"
        assert len(jobs_db._connections) == 0

        # Success: cancel queued job
        resp = client.post("/api/jobs/job-queued/cancel")
        assert resp.status_code == 200
        assert resp.json()["status"] == "cancelled"
        assert len(jobs_db._connections) == 0

        # Error path: 400 invalid job_id
        assert client.get("/api/status/bad!id").status_code == 400
        assert len(jobs_db._connections) == 0

        assert client.get("/api/results/bad!id").status_code == 400
        assert len(jobs_db._connections) == 0

        assert client.post("/api/jobs/bad!id/cancel").status_code == 400
        assert len(jobs_db._connections) == 0

        # Error path: DB error
        def boom(_job_id):
            jobs_db.get_connection()
            raise RuntimeError("db failure")

        monkeypatch.setattr(jobs_db, "get_job", boom)
        assert client.get("/api/status/job-queued").status_code == 500
        assert len(jobs_db._connections) == 0

        assert client.get("/api/results/job-queued").status_code == 500
        assert len(jobs_db._connections) == 0

        assert client.post("/api/jobs/job-queued/cancel").status_code == 500
        assert len(jobs_db._connections) == 0
    finally:
        jobs_db.close_all()
