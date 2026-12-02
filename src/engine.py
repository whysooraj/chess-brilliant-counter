import logging
import os
import sqlite3
import subprocess
import time
import hashlib
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
import chess
import chess.engine

logger = logging.getLogger(__name__)

class EngineStateError(RuntimeError):
    """Raised when the engine state (transposition table) cannot be reset or verified."""


# Fixed position and depth used to verify that a hash clear really emptied the table.
_PROBE_FEN = "r1bq1rk1/pp2ppbp/2np1np1/8/3NP3/2N1BP2/PPPQ2PP/R3KB1R w KQ - 0 9"
_PROBE_DEPTH = 10


class StockfishEngine:
    def __init__(self, binary_path: str = None,
                 threads: int = 4, hash_mb: int = 1024, db_conn = None):
        if binary_path is None:
            project_root = Path(__file__).resolve().parent.parent
            bundled = project_root / "bin" / "stockfish" / "stockfish-ubuntu-x86-64-avx2"
            if bundled.exists():
                binary_path = str(bundled)
            else:
                import shutil
                binary_path = shutil.which("stockfish") or "/usr/games/stockfish"
        self.binary_path = os.path.abspath(binary_path)
        if not os.path.exists(self.binary_path):
            raise FileNotFoundError(f"Stockfish binary not found at {self.binary_path}")

        self.threads = min(threads, os.cpu_count() or 1)
        self.hash_mb = hash_mb
        self.engine_version = self._compute_engine_version(self.binary_path)
        self.engine: Optional[chess.engine.SimpleEngine] = None
        self.db_conn = db_conn
        self._start_engine()
        self.cache_hits = 0
        self.cache_misses = 0
        self.cache_read_errors = 0
        self.cache_write_errors = 0

    @staticmethod
    def _compute_engine_version(binary_path: str) -> str:
        """
        Compute engine signature by streaming SHA-256 over entire binary file
        plus any NNUE network files referenced or present in directory.
        Includes filenames, file sizes, and full contents with distinct boundaries.
        """
        hasher = hashlib.sha256()
        bin_p = Path(binary_path)
        if bin_p.exists() and bin_p.is_file():
            hasher.update(f"bin:{bin_p.name}:{bin_p.stat().st_size}:".encode("utf-8"))
            with open(bin_p, "rb") as f:
                while chunk := f.read(65536):
                    hasher.update(chunk)
            bin_hash = hasher.hexdigest()[:16]
        else:
            bin_hash = "missing_binary"

        # Check for any .nnue files in binary directory
        nnue_hasher = hashlib.sha256()
        nnue_found = False
        if bin_p.parent.exists():
            for nnue_path in sorted(bin_p.parent.glob("*.nnue")):
                nnue_found = True
                file_size = nnue_path.stat().st_size
                nnue_hasher.update(f"file:{nnue_path.name}:{file_size}:".encode("utf-8"))
                with open(nnue_path, "rb") as f:
                    while chunk := f.read(65536):
                        nnue_hasher.update(chunk)
                nnue_hasher.update(b":endfile:")
        nnue_hash = nnue_hasher.hexdigest()[:16] if nnue_found else "embedded_nnue"

        return f"Stockfish_18_{bin_hash}_{nnue_hash}"

    def _start_engine(self):
        if self.engine:
            try:
                self.engine.quit()
            except (chess.engine.EngineError, OSError) as exc:
                logger.warning("Engine quit failed: %s", exc)
        self.engine = chess.engine.SimpleEngine.popen_uci(self.binary_path)
        self.engine.configure({
            "Threads": self.threads,
            "Hash": self.hash_mb
        })
        # With one thread a depth-limited search is deterministic, so the node count on a
        # fresh process is the reference for "empty hash". Not available with >1 thread.
        self._probe_baseline = self._probe_nodes() if self.threads == 1 else None
        if self._probe_baseline is not None:
            self.engine.configure({"Clear Hash": None})

    def _probe_nodes(self) -> int:
        info = self.engine.analyse(chess.Board(_PROBE_FEN), chess.engine.Limit(depth=_PROBE_DEPTH))
        return int(info.get("nodes", 0))

    def close(self):
        if self.engine:
            try:
                self.engine.quit()
            except (chess.engine.EngineError, OSError) as exc:
                logger.warning("Engine quit failed: %s", exc)
            self.engine = None

    def restart_if_needed(self):
        try:
            if not self.engine or self.engine.transport.is_closing():
                self._start_engine()
        except Exception:
            self._start_engine()

    def clear_hash(self):
        """Empty the transposition table. Raises EngineStateError on any failure.

        With threads == 1 the clear is verified: a fixed probe search must use the same
        node count as on a freshly started process. With more threads search is not
        deterministic, so only the command itself is checked (it must not raise).
        """
        self.restart_if_needed()
        try:
            self.engine.configure({"Clear Hash": None})
            if self._probe_baseline is not None:
                nodes = self._probe_nodes()
                if nodes != self._probe_baseline:
                    raise EngineStateError(
                        f"hash clear not effective: probe nodes {nodes} != baseline {self._probe_baseline}")
                self.engine.configure({"Clear Hash": None})  # drop the probe's own entries
        except EngineStateError:
            raise
        except Exception as exc:
            raise EngineStateError(f"hash clear failed: {exc}") from exc

    def _make_cache_key(self, fen: str, time_limit: float, depth_limit: Optional[int], multipv: int) -> str:
        # Include FEN, engine version, search settings and MultiPV
        raw = f"{fen}|{self.engine_version}|t={time_limit}|d={depth_limit}|th={self.threads}|h={self.hash_mb}|mpv={multipv}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def evaluate_position(self, fen: str, time_limit: float = 1.0, depth_limit: Optional[int] = None, multipv: int = 1) -> Dict[str, Any]:
        """
        Evaluate a position with Stockfish. Supports SQLite evaluation caching.
        """
        cache_key = self._make_cache_key(fen, time_limit, depth_limit, multipv)

        # Check SQLite cache
        if self.db_conn:
            try:
                cur = self.db_conn.execute("SELECT best_move, score_cp, mate_score, pv, depth, nodes, multipv_data FROM engine_analyses WHERE fen = ?", (cache_key,))
                row = cur.fetchone()
                if row:
                    self.cache_hits += 1
                    import json
                    mpv_lines = json.loads(row["multipv_data"]) if row["multipv_data"] else []
                    return {
                        "fen": fen,
                        "best_move": row["best_move"],
                        "score_cp": row["score_cp"],
                        "mate_score": row["mate_score"],
                        "depth": row["depth"],
                        "nodes": row["nodes"],
                        "pv": row["pv"],
                        "multipv_lines": mpv_lines
                    }
            except (sqlite3.Error, ValueError) as exc:
                self.cache_read_errors = getattr(self, "cache_read_errors", 0) + 1
                logger.warning("Cache read failed key=%s: %s", cache_key[:12], exc)

        self.cache_misses += 1
        self.restart_if_needed()
        board = chess.Board(fen)

        limit_kwargs = {}
        if time_limit is not None:
            limit_kwargs["time"] = time_limit
        if depth_limit is not None:
            limit_kwargs["depth"] = depth_limit

        limit = chess.engine.Limit(**limit_kwargs)

        try:
            if multipv > 1:
                analyses = self.engine.analyse(board, limit, multipv=multipv)
            else:
                analyses = [self.engine.analyse(board, limit)]
        except Exception:
            self._start_engine()
            if multipv > 1:
                analyses = self.engine.analyse(board, limit, multipv=multipv)
            else:
                analyses = [self.engine.analyse(board, limit)]

        pv_lines = []
        for info in analyses:
            score = info.get("score")
            pov_score = score.relative if score else None
            score_cp = pov_score.score(mate_score=10000) if pov_score else 0
            mate_score = pov_score.mate() if pov_score and pov_score.is_mate() else None
            pv = info.get("pv", [])
            bm = pv[0].uci() if pv else ""
            pv_lines.append({
                "best_move": bm,
                "score_cp": score_cp,
                "mate_score": mate_score,
                "pv": " ".join([m.uci() for m in pv]),
                "depth": info.get("depth", 0),
                "nodes": info.get("nodes", 0)
            })

        primary = pv_lines[0] if pv_lines else {
            "best_move": "", "score_cp": 0, "mate_score": None, "pv": "", "depth": 0, "nodes": 0
        }

        # Save to SQLite cache if available
        if self.db_conn:
            try:
                import json
                self.db_conn.execute("""
                    INSERT OR REPLACE INTO engine_analyses (
                        fen, depth, score_cp, mate_score, best_move, pv, nodes, nps, time_ms, multipv_data
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    cache_key,
                    primary["depth"],
                    primary["score_cp"],
                    primary["mate_score"],
                    primary["best_move"],
                    primary["pv"],
                    primary["nodes"],
                    0,
                    int(time_limit * 1000) if time_limit else 0,
                    json.dumps(pv_lines)
                ))
                self.db_conn.commit()
            except (sqlite3.Error, ValueError) as exc:
                self.cache_write_errors = getattr(self, "cache_write_errors", 0) + 1
                logger.warning("Cache write failed key=%s: %s", cache_key[:12], exc)

        return {
            "fen": fen,
            "best_move": primary["best_move"],
            "score_cp": primary["score_cp"],
            "mate_score": primary["mate_score"],
            "depth": primary["depth"],
            "nodes": primary["nodes"],
            "pv": primary["pv"],
            "multipv_lines": pv_lines
        }

    def evaluate_specific_move(self, fen: str, move_uci: str, time_limit: float = 1.0, depth_limit: Optional[int] = None) -> Dict[str, Any]:
        """
        Evaluate the position resulting after applying move_uci.
        Returns score from the perspective of the player who played move_uci.
        """
        board = chess.Board(fen)
        move = chess.Move.from_uci(move_uci)
        board.push(move)

        res = self.evaluate_position(board.fen(), time_limit=time_limit, depth_limit=depth_limit)

        player_cp = -res["score_cp"] if res["score_cp"] is not None else 0
        player_mate = -res["mate_score"] if res["mate_score"] is not None else None

        return {
            "fen_after": board.fen(),
            "opp_best_move": res["best_move"],
            "player_score_cp": player_cp,
            "player_mate_score": player_mate,
            "depth": res["depth"],
            "nodes": res["nodes"],
            "pv": res["pv"]
        }
