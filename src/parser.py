import io
import chess
import chess.pgn
from typing import Optional, Dict, Any, List, Tuple
from .see import see_move, see_square, PIECE_VALUES

def parse_game(game_dict: Dict[str, Any], target_username: str = "whysooraj") -> Optional[Tuple[Dict[str, Any], List[Dict[str, Any]]]]:
    pgn_str = game_dict.get("pgn")
    if not pgn_str:
        return None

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
    Candidate Sacrifice Detection:
    Tracks piece identity and exposure across the move:
    1. Direct Move SEE check:
       Does making this move directly sacrifice material on the destination square?
       (e.g. piece lands on an attacked square where see_move <= -150 cp).
       HOWEVER, if the piece that moved was ALREADY hanging on its original square, moving it to another
       attacked square is often an evasion attempt or desperate move, NOT a newly initiated sacrifice.
    2. Other pieces left en prise:
       Checks all OTHER pieces belonging to the player. Did this move newly expose a piece that was
       safe before, or substantially increase its exposure (>= 180 cp)?
    """
    if move not in board.legal_moves:
        return False, None

    from_sq = move.from_square
    to_sq = move.to_square

    moving_piece = board.piece_at(from_sq)
    if not moving_piece:
        return False, None

    player_side = board.turn
    opp_side = not player_side

    # 1. Pre-move exposure analysis for ALL player pieces (tracked by square and piece identity)
    pre_hanging_profits = {}
    for sq, p in board.piece_map().items():
        if p.color == player_side and p.piece_type in [chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN]:
            opp_attackers = board.attackers(opp_side, sq)
            if opp_attackers:
                board.turn = opp_side
                profit = see_square(board, sq)
                board.turn = player_side
                if profit >= 180:
                    pre_hanging_profits[sq] = profit

    # Was the MOVING piece itself already hanging before the move?
    moving_piece_was_already_hanging = (pre_hanging_profits.get(from_sq, 0) >= 180)

    # 2. Direct Move SEE check:
    move_see = see_move(board, move)
    if move_see <= -150:
        # If the piece that moved was NOT already hanging prior to this move,
        # it is a genuine new destination sacrifice!
        if not moving_piece_was_already_hanging:
            return True, f"destination_sacrifice(see={move_see})"
        # If it was already hanging, check if moving it created a decisive exchange or if it just remained hanging
        # (An already-hanging piece moved to another attacked square is not a new sacrifice)

    # 3. Check consequences on OTHER pieces AFTER pushing the move:
    board.push(move)

    for sq, p in board.piece_map().items():
        if p.color == player_side and p.piece_type in [chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN]:
            # If this is the piece that just moved to to_sq, we already analyzed destination SEE above
            if sq == to_sq:
                continue

            # Was this piece already hanging before this move?
            old_profit = pre_hanging_profits.get(sq, 0)
            if old_profit >= 180:
                # Already hanging on this square prior to move -> not newly sacrificed
                continue

            new_profit = see_square(board, sq)
            if new_profit >= 180:
                board.pop()
                return True, f"newly_left_en_prise({chess.piece_name(p.piece_type)}_at_{chess.square_name(sq)},gain={new_profit})"

    board.pop()
    return False, None
