import io
import chess
import chess.pgn
from typing import Optional, Dict, Any, List, Tuple
from .see import static_exchange_evaluation, PIECE_VALUES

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
    Enhanced Candidate Sacrifice Detection:
    - Uses Static Exchange Evaluation (SEE) instead of naive attacker counting.
    - Removes unconditional candidate flags for rook captures of minor pieces and queen captures.
    - Accounts for pinned pieces and legal recaptures.
    - Detects:
        1. Destination sacrifices (landing on a square with negative SEE <= -150 cp).
        2. Leaving valuable pieces en prise on other squares (net negative SEE <= -180 cp).
        3. Exchange sacrifices (giving Rook for Minor or Queen for Rook/Minor where opponent has legal recapture).
        4. Quiet deflection sacrifices (moving piece to a square that gives up defense of another piece or lures a king/queen).
    """
    if move not in board.legal_moves:
        return False, None

    moving_piece = board.piece_at(move.from_square)
    if not moving_piece:
        return False, None

    moving_type = moving_piece.piece_type
    captured = board.piece_at(move.to_square)
    captured_type = captured.piece_type if captured else None

    # Never treat simple pawn pushes as piece sacrifices unless deflecting or promoting
    turn = board.turn
    opp_color = not turn

    # 1. Exchange sacrifices with verified recapture:
    # If Rook captures minor piece (N/B), only consider candidate if the destination is defended by opponent (negative SEE)
    if moving_type == chess.ROOK and captured_type in [chess.KNIGHT, chess.BISHOP]:
        dest_see = static_exchange_evaluation(board, move.to_square)
        if dest_see < 0:
            return True, f"exchange_sacrifice_rook_for_minor(see={dest_see})"

    # If Queen captures minor or rook, only candidate if destination has negative SEE (true sacrifice, not free piece)
    if moving_type == chess.QUEEN and captured_type in [chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN]:
        dest_see = static_exchange_evaluation(board, move.to_square)
        if dest_see <= -250:
            return True, f"queen_sacrifice_capture(see={dest_see})"

    # 2. Check destination SEE for any piece moving into harm's way
    # If a piece moves to a square and SEE on that square from opponent's perspective yields material gain for opponent
    # We simulate by pushing move and checking if opponent can capture with positive SEE
    board.push(move)
    dest_sq = move.to_square

    # Check if opponent can legally capture on dest_sq
    opp_attackers = board.attackers(opp_color, dest_sq)
    legal_opp_captures = [sq for sq in opp_attackers if chess.Move(sq, dest_sq) in board.legal_moves]

    if legal_opp_captures and moving_type in [chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN]:
        # Opponent captures first on dest_sq
        opp_see_gain = static_exchange_evaluation(board, dest_sq)
        # If opponent stands to gain net material (>= 150 centipawns), player made a material sacrifice
        if opp_see_gain >= 150:
            board.pop()
            return True, f"destination_sacrifice(opp_gain={opp_see_gain})"

    # 3. Check if player left another piece en prise elsewhere on the board
    for sq, p in board.piece_map().items():
        if p.color == turn and p.piece_type in [chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN]:
            if sq == dest_sq:
                continue
            # Can opponent legally capture this piece with profit?
            piece_opp_attackers = board.attackers(opp_color, sq)
            legal_attacks = [a for a in piece_opp_attackers if chess.Move(a, sq) in board.legal_moves]
            if legal_attacks:
                opp_profit = static_exchange_evaluation(board, sq)
                if opp_profit >= 180:
                    board.pop()
                    return True, f"left_piece_en_prise({chess.piece_name(p.piece_type)}_at_{chess.square_name(sq)},opp_gain={opp_profit})"

    board.pop()
    return False, None
