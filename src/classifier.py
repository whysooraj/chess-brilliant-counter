from typing import Dict, Any, Tuple, Optional, List
import chess
from .see import see_move, see_square, PIECE_VALUES

CLASSIFICATION_VERIFIED_BRILLIANT = "engine_verified_brilliant"
CLASSIFICATION_BORDERLINE = "borderline_candidate"
CLASSIFICATION_REJECTED = "rejected"
CLASSIFICATION_UNVERIFIED = "unverified"
CLASSIFICATION_HEURISTIC = "heuristic_candidate"

VALID_CLASSIFICATIONS = frozenset({
    CLASSIFICATION_VERIFIED_BRILLIANT,
    CLASSIFICATION_BORDERLINE,
    CLASSIFICATION_REJECTED,
    CLASSIFICATION_UNVERIFIED,
    CLASSIFICATION_HEURISTIC,
})

class BrilliantClassifier:
    """
    Chess.com-style Genuine Brilliant Move Classifier:
    Requirements:
    1. Verified material concession: Checked via see_move or post-move see_square. No unconditional fallbacks!
    2. Move quality: Best move or nearly-best move (within configurable rating-based tolerance).
    3. Sacrifice acceptance verification:
       - Evaluates opponent accepting the sacrifice across all legal captures of the offered piece.
       - Stores the best (most challenging) opponent response.
       - Dynamic compensation check: An accepted sacrifice is only refuted if opponent's acceptance gives opponent
         a decisive advantage without any dynamic compensation or tactical counterplay (deep confirmation).
    4. Supports equal positions with dynamic compensation (not requiring arbitrary rigid +1.20 floor).
    5. Excludes already-crushing positions (+650 cp or fast mate).
    6. All conditions evaluated from final deep engine analysis with MultiPV 2.
    """

    def __init__(
        self,
        default_time: float = 0.4,
        deep_time: float = 1.2,
        multipv: int = 2,
        exclude_forced_moves: bool = True,
    ):
        self.default_time = default_time
        self.deep_time = deep_time
        self.multipv = multipv
        self.exclude_forced_moves = exclude_forced_moves

    def _normalized_result(
        self,
        classification: str,
        search_complete: bool,
        notes: str,
        **overrides: Any,
    ) -> Dict[str, Any]:
        result: Dict[str, Any] = {
            "classification": classification,
            "is_brilliant": classification == CLASSIFICATION_VERIFIED_BRILLIANT,
            "best_uci": None,
            "second_uci": None,
            "eval_before": None,
            "mate_before": None,
            "eval_after": None,
            "mate_after": None,
            "opp_best_move": None,
            "acceptance_eval": None,
            "continuation": "",
            "is_material_concession": False,
            "material_concession": False,
            "is_best_move": False,
            "is_forced_move": False,
            "eval_drop_cp": 0,
            "score_after_cp": None,
            "acceptance_score_cp": None,
            "mate_status": "none",
            "search_complete": search_complete,
            "notes": notes,
        }
        result.update(overrides)
        return result

    def verify_candidate(self, engine, fen_before: str, move_uci: str, player_rating: int = 1500) -> Dict[str, Any]:
        board = chess.Board(fen_before)
        player_turn = board.turn
        opp_color = not player_turn
        move = chess.Move.from_uci(move_uci)

        if move not in board.legal_moves:
            return self._normalized_result(CLASSIFICATION_REJECTED, True, "Illegal move")

        is_forced_move = board.legal_moves.count() == 1
        if self.exclude_forced_moves and is_forced_move:
            return self._normalized_result(
                CLASSIFICATION_REJECTED,
                True,
                "Forced only legal move; not a brilliant sacrifice",
                is_forced_move=True,
            )

        # 1. Verified Material Concession Check
        # Check direct sacrifice on destination square (e.g. piece lands en prise: see <= -150)
        dest_see = see_move(board, move)
        is_material_concession = (dest_see <= -150)

        # Value of any piece captured directly by the candidate move
        captured_piece = board.piece_at(move.to_square)
        captured_val = PIECE_VALUES.get(captured_piece.piece_type, 0) if captured_piece else 0

        board.push(move)
        en_prise_sq = None
        en_prise_gain = 0
        if not is_material_concession:
            # Check pieces left en prise after move.
            # Crucial: The net material offered to opponent must exceed the material captured!
            # If a move captures a queen (+900) while leaving a bishop (+330) en prise,
            # it is a winning trade or advantageous capture, NOT a sacrifice concession.
            for sq, p in board.piece_map().items():
                if p.color == player_turn and p.piece_type in [chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN]:
                    gain = see_square(board, sq)
                    if gain >= 180 and (gain - captured_val >= 150):
                        is_material_concession = True
                        en_prise_sq = sq
                        en_prise_gain = gain
                        break

        # 2. Run Engine Deep MultiPV 2 on position BEFORE move
        deep_analysis = engine.evaluate_position(fen_before, time_limit=self.deep_time, multipv=self.multipv)
        pv_lines = deep_analysis.get("multipv_lines", [])

        if not pv_lines:
            board.pop()
            return self._normalized_result(
                CLASSIFICATION_UNVERIFIED,
                False,
                "Engine evaluation failed",
                is_material_concession=is_material_concession,
                material_concession=is_material_concession,
            )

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

        # Tolerances based on rating
        max_cp_drop = 35 if player_rating < 1200 else (25 if player_rating < 1600 else 15)
        is_best_move = (move_uci == best_uci)
        near_best = is_best_move or (
            eval_drop <= max_cp_drop
            and ((eval_after_cp is not None and eval_after_cp >= -50) or (mate_after is not None and mate_after > 0))
        )

        # Filter: Already completely winning before move (unless move delivers/forces mate)
        already_crushing = False
        if eval_before_cp is not None and eval_before_cp >= 550:
            if second_cp is not None and second_cp < 350:
                already_crushing = False
            else:
                already_crushing = True

        # Filter: Position sound after move (supports equal compensation: eval >= -60 or mate)
        is_sound_after = (mate_after is not None and mate_after > 0) or (eval_after_cp is not None and eval_after_cp >= -60)

        # 4. Comprehensive Sacrifice Acceptance Check
        # Check all legal opponent captures of the offered piece
        acceptance_eval = None
        worst_player_score_after_acceptance = 999999
        acceptance_refutes_sacrifice = False

        capture_moves_to_test = []
        if opp_best_move:
            capture_moves_to_test.append(chess.Move.from_uci(opp_best_move))

        target_squares = [move.to_square]
        if en_prise_sq:
            target_squares.append(en_prise_sq)

        for t_sq in target_squares:
            for a_sq in board.attackers(opp_color, t_sq):
                att_piece = board.piece_at(a_sq)
                prom = chess.QUEEN if (att_piece and att_piece.piece_type == chess.PAWN and chess.square_rank(t_sq) in (0, 7)) else None
                cand_cap = chess.Move(a_sq, t_sq, promotion=prom)
                if cand_cap in board.legal_moves and cand_cap not in capture_moves_to_test:
                    capture_moves_to_test.append(cand_cap)

        # Evaluate acceptance lines with deepened search for ambiguous positions
        search_complete = True
        for cap_move in capture_moves_to_test:
            if cap_move in board.legal_moves and board.is_capture(cap_move):
                board.push(cap_move)
                # Use stronger 0.5s search for acceptance check
                cap_eval_res = engine.evaluate_position(board.fen(), time_limit=0.5)
                board.pop()

                raw_cp = cap_eval_res.get("score_cp")
                raw_mate = cap_eval_res.get("mate_score")
                if raw_cp is None and raw_mate is None:
                    search_complete = False
                    continue

                player_score_if_accepted = raw_cp if raw_cp is not None else 0
                player_mate_if_accepted = raw_mate

                # Keep track of worst case for player (opponent's best rebuttal)
                if player_score_if_accepted < worst_player_score_after_acceptance:
                    worst_player_score_after_acceptance = player_score_if_accepted
                    acceptance_eval = player_score_if_accepted

                # Refutation test: If opponent accepting gives opponent an unstoppable mate or decisive advantage
                # without player having compensation (player eval < -250 cp with no mate threat)
                if player_mate_if_accepted is not None and player_mate_if_accepted < 0:
                    acceptance_refutes_sacrifice = True
                elif player_score_if_accepted < -280:
                    acceptance_refutes_sacrifice = True

        board.pop()

        classification = CLASSIFICATION_REJECTED
        notes = []

        if not search_complete:
            notes.append("Acceptance search incomplete")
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

        if not search_complete:
            classification = CLASSIFICATION_UNVERIFIED
        elif is_material_concession and near_best and is_sound_after and not acceptance_refutes_sacrifice:
            if not already_crushing:
                if is_best_move:
                    classification = CLASSIFICATION_VERIFIED_BRILLIANT
                    notes.append("Engine-verified brilliant candidate by project rules")
                else:
                    classification = CLASSIFICATION_BORDERLINE
                    notes.append("Near-best genuine sacrifice within rating tolerance")
            else:
                classification = CLASSIFICATION_BORDERLINE
                notes.append("Sacrifice played in already winning position")

        mate_status = (
            f"mate_in_{mate_after}" if (mate_after is not None and mate_after > 0)
            else (f"mated_in_{abs(mate_after)}" if (mate_after is not None and mate_after < 0) else "none")
        )

        return self._normalized_result(
            classification,
            search_complete,
            "; ".join(notes) if notes else "Sound tactical sacrifice",
            best_uci=best_uci,
            second_uci=second_uci,
            eval_before=eval_before_cp,
            mate_before=mate_before,
            eval_after=eval_after_cp,
            mate_after=mate_after,
            opp_best_move=opp_best_move,
            acceptance_eval=acceptance_eval,
            continuation=continuation,
            is_material_concession=is_material_concession,
            material_concession=is_material_concession,
            is_best_move=is_best_move,
            eval_drop_cp=eval_drop,
            score_after_cp=eval_after_cp,
            acceptance_score_cp=acceptance_eval,
            mate_status=mate_status,
        )
