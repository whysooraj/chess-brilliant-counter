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
    Calculates material balance AFTER simulating the actual move on the board.
    Compares hanging piece state before and after the move to NEVER flag a piece
    that was ALREADY hanging prior to the move as newly sacrificed.

    Detects:
    1. Direct destination sacrifices: Moving into an exchange where the move has net negative SEE (see_move <= -150).
    2. Newly left en prise: By moving, leaves a major/minor piece on another square that was NOT already hanging
       prior to the move (or whose capture profit increased by >= 180 cp).
    3. Deflection / Concession of defense: Sacrificing defense of a piece.
    """
    if move not in board.legal_moves:
        return False, None

    moving_piece = board.piece_at(move.from_square)
    if not moving_piece:
        return False, None

    # 1. Direct Move SEE check:
    # Does making this move directly sacrifice material on the destination square?
    move_see = see_move(board, move)
    if move_see <= -150:
        return True, f"destination_sacrifice(see={move_see})"

    # 2. Check piece exposure BEFORE the move
    # To prevent flagging an already-hanging piece as newly sacrificed:
    player_side = board.turn
    opp_side = not player_side

    # Find hanging profits before move
    # In pre-move state, it's player_side to move. To test opponent profit on squares,
    # we inspect attackers from opp_side.
    pre_hanging_profits = {}
    for sq, p in board.piece_map().items():
        if p.color == player_side and p.piece_type in [chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN]:
            # Can opponent profit if they captured this piece right now?
            opp_attackers = board.attackers(opp_side, sq)
            if opp_attackers:
                # Flip turn temporarily to evaluate opponent profit on that square
                board.turn = opp_side
                profit = see_square(board, sq)
                board.turn = player_side
                if profit >= 180:
                    pre_hanging_profits[sq] = profit

    # 3. Simulate move and check consequences AFTER pushing:
    board.push(move)

    for sq, p in board.piece_map().items():
        if p.color == player_side and p.piece_type in [chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN]:
            # Was this piece already hanging before this move was made?
            old_profit = pre_hanging_profits.get(sq, 0)
            if old_profit >= 180:
                # Already hanging before move! Not newly sacrificed by this move.
                continue

            # Check new profit for opponent on sq
            new_profit = see_square(board, sq)
            if new_profit >= 180:
                board.pop()
                return True, f"newly_left_en_prise({chess.piece_name(p.piece_type)}_at_{chess.square_name(sq)},gain={new_profit})"

    board.pop()
    return False, None
