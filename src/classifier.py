from typing import Dict, Any, Tuple, Optional
import chess
from .parser import is_candidate_sacrifice, PIECE_VALUES

def get_material_balance(board: chess.Board, player_color: chess.Color) -> int:
    score = 0
    for sq, piece in board.piece_map().items():
        val = PIECE_VALUES.get(piece.piece_type, 0)
        if piece.color == player_color:
            score += val
        else:
            score -= val
    return score

class BrilliantClassifier:
    """
    Chess.com-style approximation of Brilliant Moves:
    - Piece sacrifice or exchange sacrifice.
    - Move played must be the best move or virtually equal to best move (< 15-25 cp loss depending on rating).
    - Player was NOT completely winning before the move (eval before < +600 cp or <= mate in 10).
    - Player remains in a winning or at least completely sound/advantageous position (eval after >= 0 cp, usually positive).
    - If opponent accepts the sacrifice, player obtains decisive tactical compensation, material recovery, or mate.
    """

    def __init__(self, default_time: float = 0.4, deep_time: float = 1.5):
        self.default_time = default_time
        self.deep_time = deep_time

    def verify_candidate(self, engine, fen_before: str, move_uci: str, player_rating: int = 1500) -> Dict[str, Any]:
        board = chess.Board(fen_before)
        player_turn = board.turn
        move = chess.Move.from_uci(move_uci)

        # 1. Quick preliminary evaluation before move
        analysis_before = engine.evaluate_position(fen_before, time_limit=self.default_time)
        best_uci = analysis_before["best_move"]
        eval_before_cp = analysis_before["score_cp"]
        mate_before = analysis_before["mate_score"]

        # If completely winning already (+600 cp or fast mate), chess.com doesn't give brilliant (it's "Great" or "Best")
        already_crushing = False
        if eval_before_cp is not None and eval_before_cp > 600:
            already_crushing = True
        if mate_before is not None and mate_before > 0 and mate_before <= 5:
            already_crushing = True

        # Quick rejection: if player's move is clearly NOT the best move and not even close
        is_best_move = (move_uci == best_uci)

        # 2. Analyze position after player's move
        eval_after_res = engine.evaluate_specific_move(fen_before, move_uci, time_limit=self.default_time)
        eval_after_cp = eval_after_res["player_score_cp"]
        mate_after = eval_after_res["player_mate_score"]
        opp_best_move = eval_after_res["opp_best_move"]

        eval_drop = 0
        if eval_before_cp is not None and eval_after_cp is not None:
            eval_drop = eval_before_cp - eval_after_cp

        # Adjust tolerance based on rating
        max_cp_drop = 25 if player_rating < 1400 else (15 if player_rating < 1800 else 10)
        near_best = is_best_move or (eval_drop <= max_cp_drop and eval_after_cp is not None and eval_after_cp >= -20)

        # 3. Deep check ONLY if promising / near best
        if near_best and not already_crushing:
            analysis_deep = engine.evaluate_position(fen_before, time_limit=self.deep_time)
            best_uci = analysis_deep["best_move"]
            eval_before_cp = analysis_deep["score_cp"]
            mate_before = analysis_deep["mate_score"]

            eval_after_deep = engine.evaluate_specific_move(fen_before, move_uci, time_limit=self.deep_time)
            eval_after_cp = eval_after_deep["player_score_cp"]
            mate_after = eval_after_deep["player_mate_score"]
            opp_best_move = eval_after_deep["opp_best_move"]

            is_best_move = (move_uci == best_uci)
            if eval_before_cp is not None and eval_after_cp is not None:
                eval_drop = eval_before_cp - eval_after_cp
            near_best = is_best_move or (eval_drop <= max_cp_drop and eval_after_cp is not None and eval_after_cp >= -20)

        # 4. Check soundess
        board_after = chess.Board(fen_before)
        board_after.push(move)

        acceptance_eval = None
        if opp_best_move:
            opp_m = chess.Move.from_uci(opp_best_move)
            if board_after.is_capture(opp_m) or opp_m.to_square == move.to_square:
                acceptance_eval = eval_after_cp

        is_sound = (mate_after is not None and mate_after > 0) or (eval_after_cp is not None and eval_after_cp >= 20)

        classification = "rejected"
        notes = []

        if not near_best:
            notes.append(f"Not best move (best was {best_uci}, drop={eval_drop}cp)")
        if already_crushing:
            notes.append(f"Position already winning before move (eval={eval_before_cp})")
        if not is_sound:
            notes.append(f"Position after move is not winning (eval={eval_after_cp})")

        if near_best and is_sound:
            if not already_crushing:
                if is_best_move and (eval_after_cp is not None and eval_after_cp >= 100 or mate_after is not None and mate_after > 0):
                    classification = "brilliant"
                    notes.append("Confirmed genuine sacrifice with decisive continuation")
                else:
                    classification = "borderline"
                    notes.append("Close candidate, marginally non-best or smaller advantage")
            else:
                classification = "borderline"
                notes.append("Sacrifice played in already strongly winning position")

        return {
            "classification": classification,
            "best_uci": best_uci,
            "eval_before": eval_before_cp,
            "mate_before": mate_before,
            "eval_after": eval_after_cp,
            "mate_after": mate_after,
            "opp_best_move": opp_best_move,
            "acceptance_eval": acceptance_eval,
            "continuation": eval_after_res.get("pv", ""),
            "notes": "; ".join(notes)
        }
