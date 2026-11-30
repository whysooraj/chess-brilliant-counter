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
    Standard Static Exchange Evaluation (SEE) using iterative minimax backpropagation.
    Determines net material balance resulting from an exchange sequence initiated by `move`.
    Accurately accounts for:
    - Normal captures
    - En passant captures (captured pawn is not on the destination square)
    - Specific promotions and underpromotions on initial move and subsequent recaptures
    - Absolute pins and king safety checks on recaptures
    Returns centipawns from the perspective of the side making `move`:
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

    # 1. Identify captured piece (handling En Passant)
    is_ep = board.is_en_passant(move)
    if is_ep:
        captured_val = PIECE_VALUES[chess.PAWN]
    else:
        captured = board.piece_at(to_sq)
        captured_val = PIECE_VALUES.get(captured.piece_type, 0) if captured else 0

    gain: List[int] = [captured_val]

    sim = board.copy(stack=False)
    sim.push(move)

    # 2. Attacking piece value and promotion bonus handling
    if move.promotion:
        promoted_val = PIECE_VALUES.get(move.promotion, PIECE_VALUES[chess.QUEEN])
        gain[0] += (promoted_val - PIECE_VALUES[chess.PAWN])
        attacker_val = promoted_val
    else:
        attacker_val = PIECE_VALUES.get(piece.piece_type, 0)

    while True:
        attackers = sim.attackers(sim.turn, to_sq)
        best_sq = None
        min_v = 999999
        best_cand = None

        for sq in attackers:
            p = sim.piece_at(sq)
            if not p:
                continue
            p_val = PIECE_VALUES.get(p.piece_type, 0)
            if p_val < min_v:
                if p.piece_type == chess.PAWN and chess.square_rank(to_sq) in (0, 7):
                    # In an exchange on the promotion rank, the recapturing side chooses Queen
                    # to maximize recapture value unless underpromotion avoids stalemate (rare in tactical exchanges)
                    cand = chess.Move(sq, to_sq, promotion=chess.QUEEN)
                else:
                    cand = chess.Move(sq, to_sq)

                if cand in sim.legal_moves:
                    min_v = p_val
                    best_sq = sq
                    best_cand = cand

        if best_sq is None or best_cand is None:
            break

        gain.append(attacker_val)
        p = sim.piece_at(best_sq)
        if p.piece_type == chess.PAWN and chess.square_rank(to_sq) in (0, 7):
            # Recapturing pawn promoted
            prom_piece = best_cand.promotion or chess.QUEEN
            prom_val = PIECE_VALUES.get(prom_piece, PIECE_VALUES[chess.QUEEN])
            attacker_val = prom_val
            # Account for the net material value of the promoted piece
            gain[-1] += (prom_val - PIECE_VALUES[chess.PAWN])
        else:
            attacker_val = PIECE_VALUES.get(p.piece_type, 0)

        sim.push(best_cand)

    # Standard SEE minimax backpropagation:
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
