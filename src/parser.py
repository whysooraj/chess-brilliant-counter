import io
import chess
import chess.pgn
from typing import Optional, Dict, Any, List, Tuple

PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 300,
    chess.BISHOP: 320,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 20000,
}

def parse_game(game_dict: Dict[str, Any], target_username: str = "whysooraj") -> Optional[Tuple[Dict[str, Any], List[Dict[str, Any]]]]:
    pgn_str = game_dict.get("pgn")
    if not pgn_str:
        return None

    # Check rules - must be chess
    rules = game_dict.get("rules", "chess")
    if rules != "chess":
        return None

    pgn_io = io.StringIO(pgn_str)
    try:
        chess_game = chess.pgn.read_game(pgn_io)
    except Exception:
        return None

    if not chess_game:
        return None

    headers = chess_game.headers
    white = headers.get("White", "").lower()
    black = headers.get("Black", "").lower()
    target = target_username.lower()

    if white == target:
        player_color = "white"
        player_color_bool = chess.WHITE
        player_rating = int(headers.get("WhiteElo", 0) or 0)
        opp_rating = int(headers.get("BlackElo", 0) or 0)
        opp_user = headers.get("Black", "")
    elif black == target:
        player_color = "black"
        player_color_bool = chess.BLACK
        player_rating = int(headers.get("BlackElo", 0) or 0)
        opp_rating = int(headers.get("WhiteElo", 0) or 0)
        opp_user = headers.get("White", "")
    else:
        return None

    # Fallback to game_dict ratings if headers had 0
    if player_rating == 0:
        if player_color == "white":
            player_rating = game_dict.get("white", {}).get("rating", 0)
            opp_rating = game_dict.get("black", {}).get("rating", 0)
        else:
            player_rating = game_dict.get("black", {}).get("rating", 0)
            opp_rating = game_dict.get("white", {}).get("rating", 0)

    url = game_dict.get("url", "")
    game_id = url.strip("/").split("/")[-1] if url else f"{headers.get('Date', 'unknown')}_{white}_vs_{black}"
    time_control = headers.get("TimeControl", game_dict.get("time_control", ""))
    date = headers.get("Date", game_dict.get("end_time", ""))

    board = chess_game.board()
    moves_data = []
    move_count = 0

    for ply, move in enumerate(chess_game.mainline_moves()):
        fen_before = board.fen()
        is_player_move = (board.turn == player_color_bool)
        color_str = "white" if board.turn == chess.WHITE else "black"
        move_num = (ply // 2) + 1

        san = board.san(move)
        uci = move.uci()

        # Check candidate conditions if it is player move
        is_candidate = False
        candidate_reason = None
        if is_player_move:
            is_cand, reason = is_candidate_sacrifice(board, move)
            if is_cand:
                is_candidate = True
                candidate_reason = reason

        board.push(move)
        fen_after = board.fen()

        move_id = f"{game_id}_{ply}_{uci}"
        moves_data.append({
            "id": move_id,
            "game_id": game_id,
            "move_number": move_num,
            "ply": ply,
            "color": color_str,
            "uci": uci,
            "san": san,
            "fen_before": fen_before,
            "fen_after": fen_after,
            "is_player_move": is_player_move,
            "is_candidate": is_candidate,
            "candidate_reason": candidate_reason
        })
        move_count += 1

    if move_count < 10:
        return None

    game_record = {
        "id": game_id,
        "url": url,
        "archive_month": "",
        "date": str(date),
        "time_control": time_control,
        "white_username": headers.get("White", ""),
        "white_rating": int(headers.get("WhiteElo", 0) or 0),
        "black_username": headers.get("Black", ""),
        "black_rating": int(headers.get("BlackElo", 0) or 0),
        "player_color": player_color,
        "player_rating": player_rating,
        "opponent_username": opp_user,
        "opponent_rating": opp_rating,
        "result": headers.get("Result", "*"),
        "pgn": pgn_str,
        "move_count": move_count,
        "status": "parsed"
    }

    return game_record, moves_data

def is_candidate_sacrifice(board: chess.Board, move: chess.Move) -> Tuple[bool, Optional[str]]:
    """
    Pass A: Fast candidate discovery.
    Identifies potential sacrifices:
    1. Piece moving to an attacked square where capturer has lower value or square is insufficiently defended.
    2. Piece left en prise (hanging piece created elsewhere by move).
    3. Direct exchange sacrifice (e.g. Rook captures minor piece defended by pawn/minor, giving up exchange).
    4. Queen/Rook/Minor sacrifice for attack or deflection.
    """
    piece = board.piece_at(move.from_square)
    if not piece:
        return False, None

    moving_type = piece.piece_type
    captured = board.piece_at(move.to_square)
    captured_type = captured.piece_type if captured else None

    # Pawn moves alone rarely count as piece sacrifices unless deflecting/queen sacrifice
    # But let's check:
    turn = board.turn
    opp_color = not turn

    # Condition 1: Exchange sacrifice (e.g. RxN, RxB defended)
    if moving_type == chess.ROOK and captured_type in [chess.KNIGHT, chess.BISHOP]:
        # If the to_square is defended by opponent, we are giving up a rook (500) for a minor (300/320)
        # Even if not defended, could be deflection
        return True, "exchange_sacrifice_rook_for_minor"

    # Condition 2: Queen sacrifice for minor or rook
    if moving_type == chess.QUEEN and captured_type in [chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN]:
        # Giving queen for lesser piece
        return True, "queen_sacrifice"

    # Push move to test destination attacks
    board.push(move)

    # 1. Did the moved piece land on a square attacked by enemy?
    dest = move.to_square
    enemy_attackers = board.attackers(opp_color, dest)
    friendly_defenders = board.attackers(turn, dest)

    is_sacrifice = False
    reason = None

    if enemy_attackers:
        # Check lowest value attacker
        lowest_enemy_val = min(PIECE_VALUES[board.piece_at(sq).piece_type] for sq in enemy_attackers if board.piece_at(sq))
        my_val = PIECE_VALUES[moving_type]
        captured_val = PIECE_VALUES[captured_type] if captured_type else 0

        # If enemy attacker is less valuable than my moved piece (e.g., pawn attacks knight/bishop/rook/queen)
        if lowest_enemy_val < my_val:
            is_sacrifice = True
            reason = f"piece_attacked_by_lower_value({chess.piece_name(moving_type)}_by_{lowest_enemy_val})"

        # Or if square is undefended or insufficiently defended
        elif len(friendly_defenders) == 0 and my_val > 100:
            is_sacrifice = True
            reason = f"undefended_piece_hung({chess.piece_name(moving_type)})"

        elif len(enemy_attackers) > len(friendly_defenders) and (my_val - captured_val) >= 180:
            is_sacrifice = True
            reason = f"insufficiently_defended_piece({chess.piece_name(moving_type)})"

    # 2. Check if a major/minor piece was left attacked (en prise) elsewhere on the board
    if not is_sacrifice:
        for sq, p in board.piece_map().items():
            if p.color == turn and p.piece_type in [chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN]:
                if sq == dest:
                    continue
                sq_enemy_attackers = board.attackers(opp_color, sq)
                if sq_enemy_attackers:
                    sq_lowest_enemy = min(PIECE_VALUES[board.piece_at(s).piece_type] for s in sq_enemy_attackers if board.piece_at(s))
                    sq_my_val = PIECE_VALUES[p.piece_type]
                    sq_friendly_defenders = board.attackers(turn, sq)

                    if sq_lowest_enemy < sq_my_val or len(sq_friendly_defenders) == 0:
                        is_sacrifice = True
                        reason = f"left_piece_en_prise({chess.piece_name(p.piece_type)}_at_{chess.square_name(sq)})"
                        break

    board.pop()
    return is_sacrifice, reason
