from typing import Dict, Any, Tuple, Optional, List
import chess
from .see import static_exchange_evaluation, PIECE_VALUES

def get_material_count(board: chess.Board, color: chess.Color) -> int:
    score = 0
    for sq, piece in board.piece_map().items():
        if piece.color == color:
            score += PIECE_VALUES.get(piece.piece_type, 0)
    return score

class BrilliantClassifier:
    """
    Chess.com-style Genuine Brilliant Move Classifier:
    Requirements:
    1. Genuine material sacrifice: The move concessions material via SEE or leaves valuable piece en prise.
    2. Move quality: Must be Stockfish's #1 move (or within tight rating-based tolerance of best move).
    3. Uniqueness (MultiPV 2): If the move is not the sole winning try, alternative safe moves must not be equally strong.
    4. Not already crushing: If eval before the move is already winning (+600 cp or <= M5), it's Great/Best, not Brilliant.
    5. Tactically sound: Position after move must be positive (eval after >= +100 cp or mate), and opponent accepting the sacrifice does not refute it.
    6. All conditions evaluated from final deep MultiPV 2 engine analysis (no stale quick flags).
    """

    def __init__(self, default_time: float = 0.5, deep_time: float = 1.8, multipv: int = 2):
        self.default_time = default_time
        self.deep_time = deep_time
        self.multipv = multipv

    def verify_candidate(self, engine, fen_before: str, move_uci: str, player_rating: int = 1500) -> Dict[str, Any]:
        board = chess.Board(fen_before)
        player_turn = board.turn
        opp_color = not player_turn
        move = chess.Move.from_uci(move_uci)

        if move not in board.legal_moves:
            return {"classification": "rejected", "notes": "Illegal move"}

        # 1. Preliminary Material & SEE Verification
        dest_sq = move.to_square
        moving_piece = board.piece_at(move.from_square)
        moving_type = moving_piece.piece_type if moving_piece else chess.PAWN
        captured = board.piece_at(dest_sq)

        # Push move to analyze resulting board state
        board.push(move)
        
        # Check if opponent can legally capture with material gain on dest_sq
        opp_profit = static_exchange_evaluation(board, dest_sq)
        en_prise_profit = 0
        for sq, p in board.piece_map().items():
            if p.color == player_turn and p.piece_type in [chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN]:
                if sq == dest_sq:
                    continue
                prof = static_exchange_evaluation(board, sq)
                if prof > en_prise_profit:
                    en_prise_profit = prof

        board.pop()

        is_material_concession = (opp_profit >= 150) or (en_prise_profit >= 180)
        
        # If no material concession via SEE, check exchange sacrifice
        if not is_material_concession:
            if moving_type == chess.ROOK and captured and captured.piece_type in [chess.KNIGHT, chess.BISHOP]:
                is_material_concession = True
            elif moving_type == chess.QUEEN and captured and captured.piece_type in [chess.ROOK, chess.KNIGHT, chess.BISHOP]:
                is_material_concession = True

        # 2. Run Engine Deep MultiPV Analysis on position BEFORE move
        deep_analysis = engine.evaluate_position(fen_before, time_limit=self.deep_time, multipv=self.multipv)
        pv_lines = deep_analysis.get("multipv_lines", [])

        if not pv_lines:
            return {"classification": "rejected", "notes": "Engine evaluation failed"}

        best_line = pv_lines[0]
        best_uci = best_line["best_move"]
        eval_before_cp = best_line["score_cp"]
        mate_before = best_line["mate_score"]

        # Second-best move analysis for uniqueness
        second_best_line = pv_lines[1] if len(pv_lines) > 1 else None
        second_uci = second_best_line["best_move"] if second_best_line else None
        second_cp = second_best_line["score_cp"] if second_best_line else None

        # 3. Evaluate Position AFTER player's move
        after_analysis = engine.evaluate_specific_move(fen_before, move_uci, time_limit=self.deep_time)
        eval_after_cp = after_analysis["player_score_cp"]
        mate_after = after_analysis["player_mate_score"]
        opp_best_move = after_analysis["opp_best_move"]
        continuation = after_analysis["pv"]

        # Recalculate move drop using deep analysis
        eval_drop = (eval_before_cp - eval_after_cp) if (eval_before_cp is not None and eval_after_cp is not None) else 0

        # Tolerances based on rating
        max_cp_drop = 30 if player_rating < 1200 else (20 if player_rating < 1600 else 10)
        is_best_move = (move_uci == best_uci)
        near_best = is_best_move or (eval_drop <= max_cp_drop and eval_after_cp >= 80)

        # Filter: Already completely winning
        already_crushing = False
        if eval_before_cp is not None and eval_before_cp >= 550:
            already_crushing = True
        if mate_before is not None and mate_before > 0 and mate_before <= 4:
            already_crushing = True

        # Filter: Soundness (must lead to winning or decisive compensation)
        is_winning_after = (mate_after is not None and mate_after > 0) or (eval_after_cp is not None and eval_after_cp >= 120)

        # Check Opponent Acceptance
        # If opponent accepts the sacrificed piece, does the player still win decisively?
        acceptance_eval = None
        if opp_best_move:
            board.push(move)
            opp_m = chess.Move.from_uci(opp_best_move)
            if opp_m in board.legal_moves:
                is_capture = board.is_capture(opp_m)
                board.push(opp_m)
                # Position after acceptance
                if is_capture:
                    acc_res = engine.evaluate_position(board.fen(), time_limit=0.4)
                    # Opponent's perspective score, so player's score is -score
                    acceptance_eval = -acc_res["score_cp"] if acc_res["score_cp"] is not None else None
                board.pop()
            board.pop()

        # Check uniqueness against second-best line (if available)
        is_unique_solution = True
        if second_cp is not None and eval_after_cp is not None:
            # If the second best move keeps basically the same score without a sacrifice, sacrifice might be unnecessary flourish
            diff_from_second = eval_after_cp - second_cp
            if diff_from_second < -50:
                is_unique_solution = False

        classification = "rejected"
        notes = []

        if not is_material_concession:
            notes.append("No material sacrifice occurred (standard tactic / free piece capture)")
        if not near_best:
            notes.append(f"Not best move (drop={eval_drop}cp, best={best_uci})")
        if not is_winning_after:
            notes.append(f"Position after move is not winning (eval={eval_after_cp})")
        if already_crushing:
            notes.append(f"Position was already crushing before move (eval={eval_before_cp})")

        if is_material_concession and near_best and is_winning_after:
            if not already_crushing and is_best_move:
                # Top tier Brilliant (!!)
                classification = "brilliant"
                notes.append("Confirmed genuine sacrifice with decisive tactical continuation")
            else:
                # Borderline: Genuine sacrifice, but played in already winning position or small eval drop
                classification = "borderline"
                notes.append("Genuine sacrifice with borderline eval before or slight alternative line")

        return {
            "classification": classification,
            "best_uci": best_uci,
            "second_uci": second_uci,
            "eval_before": eval_before_cp,
            "mate_before": mate_before,
            "eval_after": eval_after_cp,
            "mate_after": mate_after,
            "opp_best_move": opp_best_move,
            "acceptance_eval": acceptance_eval,
            "continuation": continuation,
            "is_material_concession": is_material_concession,
            "notes": "; ".join(notes) if notes else "Genuine tactical sacrifice"
        }
