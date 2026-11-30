import chess
from typing import Dict, List, Optional

PIECE_VALUES: Dict[int, int] = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 20000,
}

def static_exchange_evaluation(board: chess.Board, to_square: chess.Square, target_piece_type: Optional[int] = None) -> int:
    """
    Standard Static Exchange Evaluation (SEE) using recursive/iterative minimax.
    Determines the net material gain or loss resulting from a series of captures on `to_square`.
    Returns value in centipawns (positive = side to move gains material, negative = loses material).
    """
    if target_piece_type is None:
        target_piece = board.piece_at(to_square)
        if not target_piece:
            return 0
        target_piece_type = target_piece.piece_type

    gain: List[int] = [PIECE_VALUES.get(target_piece_type, 0)]
    d = 0

    # Clone board state for simulation
    sim_board = board.copy(stack=False)
    current_side = sim_board.turn

    while True:
        # Find least valuable legal attacker for current_side on to_square
        attackers = sim_board.attackers(current_side, to_square)
        if not attackers:
            break

        best_attacker_sq = None
        min_val = 999999
        for sq in attackers:
            p = sim_board.piece_at(sq)
            if p and PIECE_VALUES[p.piece_type] < min_val:
                # Check if capture is legal (pin verification)
                candidate_move = chess.Move(sq, to_square)
                if candidate_move in sim_board.legal_moves:
                    min_val = PIECE_VALUES[p.piece_type]
                    best_attacker_sq = sq

        if best_attacker_sq is None:
            break

        attacker_piece = sim_board.piece_at(best_attacker_sq)
        attacker_type = attacker_piece.piece_type

        # Make capture
        sim_board.push(chess.Move(best_attacker_sq, to_square))
        d += 1
        gain.append(PIECE_VALUES.get(attacker_type, 0) - gain[d - 1])
        current_side = sim_board.turn

    # Minimax backpropagation
    while d > 1:
        d -= 1
        gain[d - 1] = max(gain[d - 1], -gain[d])

    return gain[0] if gain else 0
