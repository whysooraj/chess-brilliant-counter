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

def see_move(board: chess.Board, move: chess.Move) -> int:
    """
    Standard Static Exchange Evaluation (SEE) using iterative minimax.
    Determines net material balance resulting from an exchange sequence initiated by `move`.
    Returns value in centipawns from the perspective of the side making `move`:
    - Positive = material won
    - Negative = material sacrificed / lost
    - Zero = equal exchange
    """
    if move not in board.legal_moves:
        return 0

    from_sq = move.from_square
    to_sq = move.to_square

    piece = board.piece_at(from_sq)
    if not piece:
        return 0

    captured = board.piece_at(to_sq)
    captured_val = PIECE_VALUES.get(captured.piece_type, 0) if captured else 0

    gain: List[int] = [captured_val]

    sim = board.copy(stack=False)
    sim.push(move)
    attacker_val = PIECE_VALUES.get(piece.piece_type, 0)

    # Pawn promotion handling for the initial move
    if piece.piece_type == chess.PAWN and chess.square_rank(to_sq) in (0, 7):
        # Promotion to Queen adds queen value minus pawn
        gain[0] += (PIECE_VALUES[chess.QUEEN] - PIECE_VALUES[chess.PAWN])
        attacker_val = PIECE_VALUES[chess.QUEEN]

    while True:
        attackers = sim.attackers(sim.turn, to_sq)
        best_sq = None
        min_v = 999999
        for sq in attackers:
            p = sim.piece_at(sq)
            if p and PIECE_VALUES.get(p.piece_type, 0) < min_v:
                # Promotion legal move check
                if p.piece_type == chess.PAWN and chess.square_rank(to_sq) in (0, 7):
                    cand = chess.Move(sq, to_sq, promotion=chess.QUEEN)
                else:
                    cand = chess.Move(sq, to_sq)

                if cand in sim.legal_moves:
                    min_v = PIECE_VALUES.get(p.piece_type, 0)
                    best_sq = sq

        if best_sq is None:
            break

        gain.append(attacker_val)
        p = sim.piece_at(best_sq)
        if p.piece_type == chess.PAWN and chess.square_rank(to_sq) in (0, 7):
            attacker_val = PIECE_VALUES[chess.QUEEN]
            sim.push(chess.Move(best_sq, to_sq, promotion=chess.QUEEN))
        else:
            attacker_val = PIECE_VALUES.get(p.piece_type, 0)
            sim.push(chess.Move(best_sq, to_sq))

    # Minimax backpropagation (exact Stockfish):
    # A side will only recapture if it improves their score (score >= 0).
    score = 0
    for val in reversed(gain[1:]):
        score = max(0, val - score)
    return gain[0] - score

def see_square(board: chess.Board, sq: chess.Square) -> int:
    """
    Evaluates net profit if side to move captures on `sq` with their least valuable legal attacker.
    Returns 0 if no legal captures exist or if all captures lose material.
    """
    attackers = board.attackers(board.turn, sq)
    best_move = None
    min_v = 999999
    for a in attackers:
        p = board.piece_at(a)
        if p and PIECE_VALUES.get(p.piece_type, 0) < min_v:
            if p.piece_type == chess.PAWN and chess.square_rank(sq) in (0, 7):
                m = chess.Move(a, sq, promotion=chess.QUEEN)
            else:
                m = chess.Move(a, sq)
            if m in board.legal_moves:
                min_v = PIECE_VALUES.get(p.piece_type, 0)
                best_move = m

    if not best_move:
        return 0
    return max(0, see_move(board, best_move))
