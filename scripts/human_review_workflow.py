"""Human-review workflow and terminology sanitization for V5.

Builds `validation_suite/human_review_v5.json` from V4 held-out predictions
without modifying `src/classifier.py` or its thresholds.
"""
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


def build_pgn_for_game(db_path: str, game_id: str) -> str:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    g = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
    moves = conn.execute(
        "SELECT uci FROM moves WHERE game_id = ? ORDER BY id", (game_id,)
    ).fetchall()
    conn.close()

    game = chess.pgn.Game()
    game.headers["Event"] = "Chess.com"
    game.headers["Date"] = (g["date"] if g and g["date"] else "?")
    game.headers["White"] = (g["white_username"] if g else "?")
    game.headers["Black"] = (g["black_username"] if g else "?")
    node = game
    board = chess.Board()
    for m in moves:
        mv = chess.Move.from_uci(m["uci"])
        if mv in board.legal_moves:
            node = node.add_variation(mv)
            board.push(mv)
    return str(game)


def build_human_review_queue(
    report_v4_path: str = "validation_suite/held_out_report_v4.json",
    db_path: str = "data/chess_brilliants.db",
    output_path: str = "validation_suite/human_review_v5.json",
):
    rep = json.loads(Path(report_v4_path).read_text())
    candidates = [
        r for r in rep["results_run1"] if r["prediction"] in ("brilliant", "borderline")
    ]

    # Static tactical metadata from V5 engine/board inspection (not human verdicts)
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
        queue.append({
            "candidate_id": cid,
            "game_id": c["game_id"],
            "fen": c["fen"],
            "pgn": build_pgn_for_game(db_path, c["game_id"]),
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
    print(f"Wrote {len(q)} candidates to validation_suite/human_review_v5.json")
