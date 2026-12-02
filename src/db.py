import json
import logging
import sqlite3
import threading
from pathlib import Path
from typing import Optional, List, Dict, Any, Set

logger = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS games (
    id TEXT PRIMARY KEY,
    url TEXT,
    archive_month TEXT,
    date TEXT,
    time_control TEXT,
    white_username TEXT,
    white_rating INTEGER,
    black_username TEXT,
    black_rating INTEGER,
    player_color TEXT,
    player_rating INTEGER,
    opponent_username TEXT,
    opponent_rating INTEGER,
    result TEXT,
    pgn TEXT,
    move_count INTEGER,
    status TEXT DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS moves (
    id TEXT PRIMARY KEY,
    game_id TEXT,
    move_number INTEGER,
    ply INTEGER,
    color TEXT,
    uci TEXT,
    san TEXT,
    fen_before TEXT,
    fen_after TEXT,
    is_player_move BOOLEAN,
    is_candidate BOOLEAN DEFAULT 0,
    candidate_reason TEXT,
    FOREIGN KEY(game_id) REFERENCES games(id)
);

CREATE TABLE IF NOT EXISTS engine_analyses (
    fen TEXT PRIMARY KEY,
    depth INTEGER,
    score_cp INTEGER,
    mate_score INTEGER,
    best_move TEXT,
    pv TEXT,
    nodes INTEGER,
    nps INTEGER,
    time_ms INTEGER,
    multipv_data TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS candidate_moves (
    id TEXT PRIMARY KEY,
    job_id TEXT DEFAULT '',
    game_id TEXT,
    move_id TEXT,
    reason TEXT,
    stage_a_score_diff INTEGER,
    status TEXT DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(game_id) REFERENCES games(id),
    FOREIGN KEY(move_id) REFERENCES moves(id)
);

CREATE TABLE IF NOT EXISTS verified_brilliants (
    id TEXT PRIMARY KEY,
    job_id TEXT DEFAULT '',
    candidate_id TEXT,
    game_id TEXT,
    move_id TEXT,
    classification TEXT, -- 'engine_verified_brilliant', 'borderline_candidate', 'rejected', 'unverified', 'heuristic_candidate'
    player_rating INTEGER,
    fen_before TEXT,
    move_uci TEXT,
    move_san TEXT,
    best_uci TEXT,
    eval_before INTEGER,
    eval_after INTEGER,
    acceptance_eval INTEGER,
    continuation TEXT,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(candidate_id) REFERENCES candidate_moves(id),
    FOREIGN KEY(game_id) REFERENCES games(id),
    FOREIGN KEY(move_id) REFERENCES moves(id)
);

CREATE TABLE IF NOT EXISTS processing_jobs (
    key TEXT PRIMARY KEY,
    value TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY,
    username TEXT,
    mode TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued',
    progress INTEGER NOT NULL DEFAULT 0,
    message TEXT DEFAULT '',
    error TEXT,
    total_games INTEGER NOT NULL DEFAULT 0,
    total_candidates INTEGER NOT NULL DEFAULT 0,
    pending_count INTEGER NOT NULL DEFAULT 0,
    processed_count INTEGER NOT NULL DEFAULT 0,
    verified_candidate_count INTEGER NOT NULL DEFAULT 0,
    borderline_count INTEGER NOT NULL DEFAULT 0,
    confirmed_brilliants INTEGER NOT NULL DEFAULT 0,
    borderline_candidates INTEGER NOT NULL DEFAULT 0,
    results_json TEXT DEFAULT '[]',
    cancel_requested INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_games_status ON games(status);
CREATE INDEX IF NOT EXISTS idx_moves_game_id ON moves(game_id);
CREATE INDEX IF NOT EXISTS idx_moves_candidate ON moves(is_candidate, is_player_move);
CREATE INDEX IF NOT EXISTS idx_candidates_status ON candidate_moves(status);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
"""

class Database:
    def __init__(self, db_path: str = "data/chess_brilliants.db"):
        self.db_path = Path(db_path).resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self._lock = threading.Lock()
        self._connections: Dict[int, sqlite3.Connection] = {}
        self.init_db()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close_all()

    def get_connection(self):
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(str(self.db_path), timeout=30.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA busy_timeout=5000;")
            conn.execute("PRAGMA foreign_keys=ON;")
            self._local.conn = conn
            tid = threading.get_ident()
            with self._lock:
                self._connections[tid] = conn
        return conn

    def close(self):
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            tid = threading.get_ident()
            with self._lock:
                self._connections.pop(tid, None)
            try:
                conn.close()
            finally:
                self._local.conn = None

    def close_all(self):
        self.close()
        with self._lock:
            remaining = len(self._connections)
        if remaining:
            logger.warning(
                "close_all() called with %d connection(s) still owned by other threads",
                remaining,
            )

    def init_db(self):
        conn = self.get_connection()
        conn.executescript(SCHEMA)
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(engine_analyses)").fetchall()}
        if "multipv_data" not in cols:
            conn.execute("ALTER TABLE engine_analyses ADD COLUMN multipv_data TEXT")
        for tbl in ("candidate_moves", "verified_brilliants"):
            tbl_cols = {row["name"] for row in conn.execute(f"PRAGMA table_info({tbl})").fetchall()}
            if "job_id" not in tbl_cols:
                conn.execute(f"ALTER TABLE {tbl} ADD COLUMN job_id TEXT DEFAULT ''")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_candidates_job_status ON candidate_moves(job_id, status)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_verified_job_class ON verified_brilliants(job_id, classification)")
        conn.commit()

    def insert_game(self, game_dict: Dict[str, Any]):
        conn = self.get_connection()
        conn.execute("""
            INSERT OR IGNORE INTO games (
                id, url, archive_month, date, time_control,
                white_username, white_rating, black_username, black_rating,
                player_color, player_rating, opponent_username, opponent_rating,
                result, pgn, move_count, status
            ) VALUES (
                :id, :url, :archive_month, :date, :time_control,
                :white_username, :white_rating, :black_username, :black_rating,
                :player_color, :player_rating, :opponent_username, :opponent_rating,
                :result, :pgn, :move_count, :status
            )
        """, game_dict)
        conn.commit()

    def insert_moves_batch(self, moves_list: List[Dict[str, Any]]):
        if not moves_list:
            return
        conn = self.get_connection()
        conn.executemany("""
            INSERT OR IGNORE INTO moves (
                id, game_id, move_number, ply, color,
                uci, san, fen_before, fen_after, is_player_move,
                is_candidate, candidate_reason
            ) VALUES (
                :id, :game_id, :move_number, :ply, :color,
                :uci, :san, :fen_before, :fen_after, :is_player_move,
                :is_candidate, :candidate_reason
            )
        """, moves_list)
        conn.commit()

    def get_job_state(self, key: str, default: Optional[str] = None) -> Optional[str]:
        conn = self.get_connection()
        cur = conn.execute("SELECT value FROM processing_jobs WHERE key = ?", (key,))
        row = cur.fetchone()
        return row["value"] if row else default

    def set_job_state(self, key: str, value: str):
        conn = self.get_connection()
        conn.execute("""
            INSERT INTO processing_jobs (key, value, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=CURRENT_TIMESTAMP
        """, (key, value))
        conn.commit()

    def save_analysis(self, fen: str, depth: int, score_cp: Optional[int], mate_score: Optional[int],
                      best_move: str, pv: str, nodes: int, nps: int, time_ms: int):
        conn = self.get_connection()
        conn.execute("""
            INSERT OR REPLACE INTO engine_analyses (
                fen, depth, score_cp, mate_score, best_move, pv, nodes, nps, time_ms
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (fen, depth, score_cp, mate_score, best_move, pv, nodes, nps, time_ms))
        conn.commit()

    def get_analysis(self, fen: str) -> Optional[sqlite3.Row]:
        conn = self.get_connection()
        cur = conn.execute("SELECT * FROM engine_analyses WHERE fen = ?", (fen,))
        return cur.fetchone()

    def create_job(self, job_id: str, username: Optional[str], mode: str, message: str = "Job queued...") -> Dict[str, Any]:
        conn = self.get_connection()
        conn.execute(
            """
            INSERT INTO jobs (job_id, username, mode, status, message)
            VALUES (?, ?, ?, 'queued', ?)
            """,
            (job_id, username, mode, message),
        )
        conn.commit()
        return self.get_job(job_id)

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        row = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["results"] = json.loads(d.pop("results_json", "[]") or "[]")
        d["cancel_requested"] = bool(d.get("cancel_requested", 0))
        return d

    def update_job(self, job_id: str, **fields: Any):
        if not fields:
            return
        if "results" in fields:
            fields["results_json"] = json.dumps(fields.pop("results"))
        if "cancel_requested" in fields:
            fields["cancel_requested"] = 1 if fields["cancel_requested"] else 0
        allowed = {
            "status", "progress", "message", "error",
            "total_games", "total_candidates", "pending_count", "processed_count",
            "verified_candidate_count", "borderline_count", "confirmed_brilliants",
            "borderline_candidates", "results_json", "cancel_requested",
        }
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return
        set_clause = ", ".join(f"{k} = ?" for k in updates) + ", updated_at = CURRENT_TIMESTAMP"
        values = list(updates.values()) + [job_id]
        conn = self.get_connection()
        conn.execute(f"UPDATE jobs SET {set_clause} WHERE job_id = ?", values)
        conn.commit()

    def count_active_jobs(self) -> int:
        conn = self.get_connection()
        row = conn.execute(
            "SELECT COUNT(*) FROM jobs WHERE status IN ('queued', 'syncing', 'analyzing')"
        ).fetchone()
        return int(row[0]) if row else 0

    def fail_stale_jobs(self, message: str = "Interrupted by server restart") -> int:
        conn = self.get_connection()
        cur = conn.execute(
            """
            UPDATE jobs
            SET status = 'failed',
                error = ?,
                message = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE status IN ('queued', 'syncing', 'analyzing', 'running')
            """,
            (message, message),
        )
        conn.commit()
        return cur.rowcount
