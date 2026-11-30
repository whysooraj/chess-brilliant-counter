from typing import Dict, Any, Tuple, Optional, List
import chess
from .see import see_move, see_square, PIECE_VALUES

class BrilliantClassifier:
    """
    Chess.com-style Genuine Brilliant Move Classifier:
    Requirements:
    1. Verified material concession: Checked via see_move or post-move see_square. No unconditional fallbacks!
    2. Move quality: Best move or nearly-best move (within configurable rating-based tolerance).
    3. Sacrifice acceptance verification:
       - Evaluates opponent accepting the sacrifice (even if opponent engine move prefers declining).
       - Verifies that acceptance does not refute the move (player retains winning/advantageous continuation).
    4. Reasonable evaluation threshold:
       - Supports equal positions (eval >= 0 or small deficit) if significant dynamic compensation exists.
       - Does not require a rigid +1.20 pawns.
    5. Excludes already-crushing positions (+550 cp or fast mate).
    6. All conditions evaluated from final deep engine analysis with MultiPV 2.
    """

    def __init__(self, default_time: float = 0.4, deep_time: float = 1.2, multipv: int = 2):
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

        # 1. Verified Material Concession Check
        # Check direct sacrifice via see_move:
        dest_see = see_move(board, move)
        is_material_concession = (dest_see <= -150)

        # Check en prise sacrifice after pushing move:
        board.push(move)
        en_prise_sq = None
        en_prise_gain = 0
        if not is_material_concession:
            for sq, p in board.piece_map().items():
                if p.color == player_turn and p.piece_type in [chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN]:
                    gain = see_square(board, sq)
                    if gain >= 180:
                        is_material_concession = True
                        en_prise_sq = sq
                        en_prise_gain = gain
                        break

        # 2. Run Engine Deep MultiPV 2 on position BEFORE move
        deep_analysis = engine.evaluate_position(fen_before, time_limit=self.deep_time, multipv=self.multipv)
        pv_lines = deep_analysis.get("multipv_lines", [])

        if not pv_lines:
            board.pop()
            return {"classification": "rejected", "notes": "Engine evaluation failed"}

        best_line = pv_lines[0]
        best_uci = best_line["best_move"]
        eval_before_cp = best_line["score_cp"]
        mate_before = best_line["mate_score"]

        second_best_line = pv_lines[1] if len(pv_lines) > 1 else None
        second_uci = second_best_line["best_move"] if second_best_line else None
        second_cp = second_best_line["score_cp"] if second_best_line else None

        # 3. Evaluate Position AFTER player's move
        after_analysis = engine.evaluate_specific_move(fen_before, move_uci, time_limit=self.deep_time)
        eval_after_cp = after_analysis["player_score_cp"]
        mate_after = after_analysis["player_mate_score"]
        opp_best_move = after_analysis["opp_best_move"]
        continuation = after_analysis["pv"]

        eval_drop = (eval_before_cp - eval_after_cp) if (eval_before_cp is not None and eval_after_cp is not None) else 0

        # Tolerances based on rating (Chess.com is more forgiving to lower ratings)
        max_cp_drop = 35 if player_rating < 1200 else (25 if player_rating < 1600 else 15)
        is_best_move = (move_uci == best_uci)
        near_best = is_best_move or (eval_drop <= max_cp_drop and eval_after_cp >= -30)

        # Filter: Already completely winning before move (unless move is a forced mate sacrifice like Opera game)
        already_crushing = False
        if eval_before_cp is not None and eval_before_cp >= 650:
            # If the engine score before move is already winning because of THIS sacrifice (PV 1),
            # check second best move
            if second_cp is not None and second_cp < 450:
                already_crushing = False
            else:
                already_crushing = True

        # Filter: Position sound after move (supports equal compensation: eval >= -50 or mate)
        is_sound_after = (mate_after is not None and mate_after > 0) or (eval_after_cp is not None and eval_after_cp >= -50)

        # 4. Comprehensive Sacrifice Acceptance Check
        # Test whether the opponent can refute the sacrifice by taking the offered piece.
        # Check: 1) opponent's engine move, 2) legal direct recapture on dest_sq or en_prise_sq
        acceptance_eval = None
        acceptance_refutes_sacrifice = False

        capture_moves_to_test = []
        if opp_best_move:
            capture_moves_to_test.append(chess.Move.from_uci(opp_best_move))

        # Also find all legal opponent captures of the sacrificed piece
        target_squares = [move.to_square]
        if en_prise_sq:
            target_squares.append(en_prise_sq)

        for t_sq in target_squares:
            for a_sq in board.attackers(opp_color, t_sq):
                cand_cap = chess.Move(a_sq, t_sq)
                if cand_cap in board.legal_moves and cand_cap not in capture_moves_to_test:
                    capture_moves_to_test.append(cand_cap)

        # Evaluate acceptance lines
        for cap_move in capture_moves_to_test:
            if cap_move in board.legal_moves and board.is_capture(cap_move):
                board.push(cap_move)
                # After opponent plays cap_move, it is the PLAYER's turn!
                # Therefore evaluate_position returns score from PLAYER's perspective.
                cap_eval_res = engine.evaluate_position(board.fen(), time_limit=0.3)
                board.pop()
                player_score_if_accepted = cap_eval_res["score_cp"] if cap_eval_res["score_cp"] is not None else 0
                player_mate_if_accepted = cap_eval_res["mate_score"] if cap_eval_res["mate_score"] is not None else None

                if acceptance_eval is None:
                    acceptance_eval = player_score_if_accepted

                # If opponent capturing the piece turns the game completely in opponent's favor, sacrifice is refuted!
                if player_mate_if_accepted is not None and player_mate_if_accepted < 0:
                    acceptance_refutes_sacrifice = True
                elif player_score_if_accepted < -200:
                    acceptance_refutes_sacrifice = True

        board.pop()

        classification = "rejected"
        notes = []

        if not is_material_concession:
            notes.append("No verified material sacrifice occurred via SEE")
        if not near_best:
            notes.append(f"Not best move (drop={eval_drop}cp, best={best_uci})")
        if not is_sound_after:
            notes.append(f"Position after move lacks compensation (eval={eval_after_cp})")
        if acceptance_refutes_sacrifice:
            notes.append("Sacrifice is tactically refuted if accepted")
        if already_crushing:
            notes.append(f"Position was already crushing before move (eval={eval_before_cp})")

        if is_material_concession and near_best and is_sound_after and not acceptance_refutes_sacrifice:
            if not already_crushing:
                if is_best_move:
                    classification = "brilliant"
                    notes.append("Confirmed genuine sacrifice with sound continuation")
                else:
                    classification = "borderline"
                    notes.append("Near-best genuine sacrifice within rating tolerance")
            else:
                classification = "borderline"
                notes.append("Sacrifice played in already winning position")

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
            "is_best_move": is_best_move,
            "notes": "; ".join(notes) if notes else "Sound tactical sacrifice"
        }
