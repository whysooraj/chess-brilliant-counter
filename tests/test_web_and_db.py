import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.db import Database
import web.server as server
from web.server import app


class TestWebServer(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.orig_jobs_db_path = server.JOBS_DB_PATH
        self.orig_jobs_db = server._jobs_db
        server.JOBS_DB_PATH = Path(self.tmpdir.name) / "jobs.db"
        server._jobs_db = None
        self.client = TestClient(app)

    def tearDown(self):
        if server._jobs_db is not None:
            server._jobs_db.close_all()
        server._jobs_db = self.orig_jobs_db
        server.JOBS_DB_PATH = self.orig_jobs_db_path
        self.tmpdir.cleanup()

    def test_start_analysis_rejects_invalid_username(self):
        resp = self.client.post("/api/analyze", json={"username": "../evil", "mode": "quick"})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["detail"], "Invalid username")

    def test_get_status_unknown_job_returns_404(self):
        resp = self.client.get("/api/status/nonexistent-job-id")
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.json()["detail"], "Job not found")

    def test_health_and_cancel_and_active_limit(self):
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "ok")

        with patch.object(server._executor, "submit"):
            resp = self.client.post("/api/analyze", json={"username": "valid_user", "mode": "quick"})
        self.assertEqual(resp.status_code, 202)
        job_id = resp.json()["job_id"]

        cancel_resp = self.client.post(f"/api/jobs/{job_id}/cancel")
        self.assertEqual(cancel_resp.status_code, 200)
        self.assertEqual(cancel_resp.json()["status"], "cancelled")

        # Fill active jobs up to MAX_ACTIVE_JOBS
        db = server._get_jobs_db()
        for i in range(server.MAX_ACTIVE_JOBS):
            db.create_job(f"active-{i}", "user", "quick")
        limit_resp = self.client.post("/api/analyze", json={"username": "valid_user", "mode": "quick"})
        self.assertEqual(limit_resp.status_code, 429)

    def test_route_contracts(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(
            self.client.post("/api/analyze", json={"username": "valid_user", "mode": "bogus"}).status_code,
            400,
        )
        self.assertEqual(self.client.get("/api/results/nonexistent-job-id").status_code, 404)
        self.assertEqual(self.client.post("/api/jobs/nonexistent-job-id/cancel").status_code, 404)


class TestDatabase(unittest.TestCase):
    def test_migrates_engine_analyses_and_multithreaded_select(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "legacy.db"
            conn = sqlite3.connect(db_path)
            conn.execute(
                """
                CREATE TABLE engine_analyses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    fen TEXT NOT NULL,
                    move_uci TEXT NOT NULL,
                    depth INTEGER NOT NULL,
                    eval_cp INTEGER,
                    mate_in INTEGER,
                    best_move_uci TEXT,
                    pv_line TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(fen, move_uci, depth)
                )
                """
            )
            conn.commit()
            conn.close()

            db = Database(str(db_path))
            cols = [
                row[1]
                for row in db.get_connection().execute("PRAGMA table_info(engine_analyses)").fetchall()
            ]
            self.assertIn("multipv_data", cols)

            errors = []

            def worker():
                try:
                    row = db.get_connection().execute("SELECT 1").fetchone()
                    if row[0] != 1:
                        errors.append(RuntimeError(f"Unexpected result: {row}"))
                except Exception as exc:
                    errors.append(exc)
                finally:
                    db.close()

            threads = [threading.Thread(target=worker) for _ in range(4)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

            db.close()
            self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
