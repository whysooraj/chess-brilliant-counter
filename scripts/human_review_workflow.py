"""Human-review workflow, strict PGN reconstruction, and terminology sanitization."""
import io
import json
import sqlite3
from pathlib import Path
import chess
import chess.pgn

VALID_VERDICTS = ("brilliant", "not brilliant", "uncertain", "unreviewed")


def sanitize_classifier_note(note: str, is_reviewed: bool = False) -> str:
    """Replace 'Confirmed genuine sacrifice...' with unreviewed phrasing when not human-reviewed."""
    if is_reviewed or not note:
        return note
    return note.replace(
        "Confirmed genuine sacrifice with sound continuation",
        "Engine-supported sacrifice candidate; awaiting human review.",
    ).replace(
        "Confirmed genuine sacrifice",
        "Engine-supported sacrifice candidate; awaiting human review",
    )


def _extract_ply(move_id: str, game_id: str) -> int:
    prefix = f"{game_id}_"
    if not move_id.startswith(prefix):
        raise ValueError(f"Malformed move id {move_id!r} for game {game_id}")
    rest = move_id[len(prefix):]
    ply_str = rest.split("_", 1)[0]
    if not ply_str.isdigit():
        raise ValueError(f"Non-integer ply in move id {move_id!r}")
    return int(ply_str)


def _sort_and_validate_plies(raw_moves, game_id: str):
    keyed = []
    seen = set()
    for m in raw_moves:
        ply = _extract_ply(m["id"], game_id)
        if ply in seen:
            raise ValueError(f"Duplicate ply {ply} in game {game_id}")
        seen.add(ply)
        keyed.append((ply, m))
    keyed.sort(key=lambda x: x[0])
    expected = list(range(len(keyed)))
    actual = [p for p, _ in keyed]
    if actual != expected:
        raise ValueError(f"Missing/non-contiguous plies in game {game_id}: expected 0..{len(keyed)-1}, got {actual[:5]}...")
    return [m for _, m in keyed]


def build_pgn_for_game(db_path: str, game_id: str) -> str:
    """Rebuild complete PGN from stored game data. Raises ValueError on missing game or illegal move."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        g = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
        if not g:
            raise ValueError(f"Missing game in database: {game_id}")
        raw_moves = conn.execute(
            "SELECT id, move_number, uci, san FROM moves WHERE game_id = ?",
            (game_id,),
        ).fetchall()
        if not raw_moves:
            raise ValueError(f"No moves stored for game: {game_id}")
        moves = _sort_and_validate_plies(raw_moves, game_id)
    finally:
        conn.close()

    game = chess.pgn.Game()
    game.headers["Event"] = "Chess.com"
    game.headers["Date"] = g["date"] or "?"
    game.headers["White"] = g["white_username"]
    game.headers["Black"] = g["black_username"]
    node = game
    board = chess.Board()
    for idx, m in enumerate(moves, 1):
        try:
            mv = chess.Move.from_uci(m["uci"])
        except Exception as exc:
            raise ValueError(f"Invalid UCI {m['uci']!r} at ply {idx} in game {game_id}") from exc
        if mv not in board.legal_moves:
            raise ValueError(
                f"Illegal move {m['uci']} ({m['san']}) at ply {idx} in game {game_id}"
            )
        node = node.add_variation(mv)
        board.push(mv)
    return str(game)


def verify_pgn_against_candidate(
    pgn_text: str,
    expected_fen: str,
    expected_uci: str,
    expected_san: str,
    expected_move_number: int,
    expected_turn: str,
) -> dict:
    """Replay PGN and verify board FEN, UCI, and SAN at the expected ply."""
    try:
        chess.Board(expected_fen)
    except Exception as exc:
        raise ValueError(f"Invalid expected FEN {expected_fen!r}: {exc}") from exc

    game = chess.pgn.read_game(io.StringIO(pgn_text))
    if game is None:
        raise ValueError("Failed to parse PGN text")

    target_color = chess.WHITE if expected_turn == "white" else chess.BLACK
    board = game.board()
    for mv in game.mainline_moves():
        if board.fullmove_number == expected_move_number and board.turn == target_color:
            actual_fen = board.fen()
            actual_uci = mv.uci()
            actual_san = board.san(mv)
            if actual_fen != expected_fen:
                raise ValueError(f"FEN mismatch: {actual_fen} != {expected_fen}")
            if actual_uci != expected_uci:
                raise ValueError(f"UCI mismatch: {actual_uci} != {expected_uci}")
            if actual_san != expected_san:
                raise ValueError(f"SAN mismatch: {actual_san} != {expected_san}")
            return {"verified": True, "fen": actual_fen, "uci": actual_uci, "san": actual_san}
        board.push(mv)

    raise ValueError(
        f"Candidate move {expected_move_number} ({expected_turn}) not found in PGN"
    )


def set_human_verdict(item: dict, verdict: str, reviewer_notes: str = "") -> dict:
    if verdict not in VALID_VERDICTS:
        raise ValueError(f"Invalid verdict {verdict!r}; must be one of {VALID_VERDICTS}")
    item["human_verdict"] = verdict
    item["reviewer_notes"] = reviewer_notes
    return item


def build_human_review_queue(
    report_v4_path: str = "validation_suite/held_out_report_v4.json",
    db_path: str = "data/chess_brilliants.db",
    output_path: str = "validation_suite/human_review_v5.json",
):
    rep = json.loads(Path(report_v4_path).read_text())
    candidates = [
        r for r in rep["results_run1"] if r["prediction"] in ("brilliant", "borderline")
    ]

    analysis_meta = {
        "heldout4_013_173067152800": {
            "best_continuation": "46. Bc3 Ke6 47. Bxe5 Rb4 48. b8=Q Rxb8 49. Bxb8",
            "opponent_strongest_response": "46... Rb4 (eval -10 cp)",
            "material_sacrificed": "Bishop on c3 (SEE = -330 cp if captured with 46... Bxc3)",
            "compensation": "Deflection/pin: 46... Bxc3 allows 47. b8=Q or 47. Kxf4; unique move holding 0.00 draw.",
        },
        "heldout4_046_185245413798": {
            "best_continuation": "18... Bxa2+ 19. Kxa2 Rxe4 20. Nh3 Qd5+ 21. Ka1 Qf5",
            "opponent_strongest_response": "19. Kxa2 (eval -670 cp for White)",
            "material_sacrificed": "Bishop on a2 (SEE = -230 cp)",
            "compensation": "King deflection winning the undefended queen on e4 in an already winning (+6.56) position.",
        },
        "heldout4_055_167543451010": {
            "best_continuation": "35. Kg2 Rh2+ 36. Kg3 Rh3+ 37. Kg2 (perpetual check)",
            "opponent_strongest_response": "35... Rh2+ (eval 0 cp)",
            "material_sacrificed": "Rook on d1 left en prise (gain = 500 cp)",
            "compensation": "Only legal move out of check; 35... Rxd1 allows 36. b8=Q.",
        },
    }

    queue = []
    for c in candidates:
        cid = c["candidate_id"]
        meta = analysis_meta.get(cid, {})
        turn = "white" if chess.Board(c["fen"]).turn == chess.WHITE else "black"
        try:
            pgn = build_pgn_for_game(db_path, c["game_id"])
            verify_pgn_against_candidate(
                pgn, c["fen"], c["move_uci"], c["move_san"], c["move_number"], turn
            )
            review_valid = True
            invalid_reason = ""
        except Exception as exc:
            pgn = ""
            review_valid = False
            invalid_reason = str(exc)

        queue.append({
            "candidate_id": cid,
            "game_id": c["game_id"],
            "move_number": c["move_number"],
            "turn": turn,
            "fen": c["fen"],
            "pgn": pgn,
            "review_valid": review_valid,
            "invalid_reason": invalid_reason,
            "move_san": c["move_san"],
            "move_uci": c["move_uci"],
            "eval_before": c["eval_before"],
            "eval_after": c["eval_after"],
            "best_continuation": meta.get("best_continuation", ""),
            "opponent_strongest_response": meta.get("opponent_strongest_response", ""),
            "material_sacrificed": meta.get("material_sacrificed", c.get("candidate_reason", "")),
            "compensation": meta.get("compensation", ""),
            "original_engine_prediction": c["prediction"],
            "engine_notes": sanitize_classifier_note(c.get("notes", ""), is_reviewed=False),
            "human_verdict": "unreviewed",
            "reviewer_notes": "",
        })

    Path(output_path).write_text(json.dumps(queue, indent=2))
    return queue


if __name__ == "__main__":
    q = build_human_review_queue()
    valid_cnt = sum(1 for x in q if x["review_valid"])
    print(f"Wrote {len(q)} candidates ({valid_cnt} review_valid) to validation_suite/human_review_v5.json")
