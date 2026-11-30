import os
import subprocess
import time
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
import chess
import chess.engine

class StockfishEngine:
    def __init__(self, binary_path: str = None,
                 threads: int = 4, hash_mb: int = 1024):
        if binary_path is None:
            project_root = Path(__file__).resolve().parent.parent
            binary_path = str(project_root / "bin" / "stockfish" / "stockfish-ubuntu-x86-64-avx2")
        self.binary_path = os.path.abspath(binary_path)
        if not os.path.exists(self.binary_path):
            raise FileNotFoundError(f"Stockfish binary not found at {self.binary_path}")

        self.threads = threads
        self.hash_mb = hash_mb
        self.engine: Optional[chess.engine.SimpleEngine] = None
        self._start_engine()

    def _start_engine(self):
        if self.engine:
            try:
                self.engine.quit()
            except Exception:
                pass
        self.engine = chess.engine.SimpleEngine.popen_uci(self.binary_path)
        self.engine.configure({
            "Threads": self.threads,
            "Hash": self.hash_mb
        })

    def close(self):
        if self.engine:
            try:
                self.engine.quit()
            except Exception:
                pass
            self.engine = None

    def restart_if_needed(self):
        try:
            if not self.engine or self.engine.transport.is_closing():
                self._start_engine()
        except Exception:
            self._start_engine()

    def evaluate_position(self, fen: str, time_limit: float = 1.0, depth_limit: Optional[int] = None, multipv: int = 1) -> Dict[str, Any]:
        """
        Evaluate a position with Stockfish. Supports multipv for checking move uniqueness.
        """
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
