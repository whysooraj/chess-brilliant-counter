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

    def evaluate_position(self, fen: str, time_limit: float = 1.0, depth_limit: Optional[int] = None) -> Dict[str, Any]:
        """
        Evaluate a position with Stockfish.
        Returns:
            best_move: chess.Move or uci string
            score_cp: centipawns from point of view of the side to move (positive = side to move is winning)
            mate_score: mate in N if applicable
            pv: principal variation moves list as uci
            depth: depth reached
            nodes: nodes searched
            nps: nodes per second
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
            info = self.engine.analyse(board, limit)
        except Exception:
            self._start_engine()
            info = self.engine.analyse(board, limit)

        score = info.get("score")
        pov_score = score.relative if score else None

        score_cp = pov_score.score() if pov_score and not pov_score.is_mate() else None
        mate_score = pov_score.mate() if pov_score and pov_score.is_mate() else None

        pv = info.get("pv", [])
        best_move = pv[0].uci() if pv else (info.get("bestmove").uci() if "bestmove" in info else "")

        return {
            "fen": fen,
            "best_move": best_move,
            "score_cp": score_cp,
            "mate_score": mate_score,
            "depth": info.get("depth", 0),
            "nodes": info.get("nodes", 0),
            "nps": info.get("nps", 0),
            "pv": " ".join([m.uci() for m in pv])
        }

    def evaluate_specific_move(self, fen: str, move_uci: str, time_limit: float = 1.0) -> Dict[str, Any]:
        """
        Evaluate the position resulting after applying move_uci.
        Returns score from the perspective of the player who played move_uci.
        """
        board = chess.Board(fen)
        move = chess.Move.from_uci(move_uci)
        board.push(move)

        # After push, it's opponent's turn.
        res = self.evaluate_position(board.fen(), time_limit=time_limit)

        # Opponent's score is pov from opponent. So player's score is -score.
        player_cp = -res["score_cp"] if res["score_cp"] is not None else None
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
