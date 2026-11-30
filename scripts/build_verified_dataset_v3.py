"""Dataset builder v3.

- One global set of negative game ids: a game is used at most once across ALL
  negative categories. Fails loudly if a category cannot be filled.
- Every SQL query has an explicit ORDER BY, so a fixed seed gives identical
  samples regardless of the row order the database happens to return.
- Records the seed and a content hash of the source games + moves tables.
  (The database file itself is not hashed: the engine cache writes to it.)
"""
import argparse
import hashlib
import json
import random
import sqlite3
from collections import defaultdict
from pathlib import Path

import chess

from src.see import see_move
from scripts.verify_historical_pgns import HISTORICAL_GAMES, verify_all_historical_positives
from scripts.validation_metrics import check_global_negative_separation

PER_CATEGORY = 50

_BASE = """
    SELECT m.id AS move_id, m.game_id, m.move_number, m.fen_before, m.uci, m.san,
           g.white_username, g.black_username, g.date
    FROM moves m JOIN games g ON m.game_id = g.id
    WHERE {where}
    ORDER BY m.game_id, m.id
"""

NEGATIVE_SPECS = [
    {"key": "quiet_positional_move", "prefix": "neg_quiet",
     "where": "m.move_number BETWEEN 5 AND 25 AND m.san NOT LIKE '%x%' AND m.san NOT LIKE '%+%' AND m.san NOT LIKE '%=O%'",
     "filter": lambda b, m: see_move(b, m) == 0,
     "reasoning": "Quiet move, no capture or check, SEE == 0."},
    {"key": "advantageous_material_capture", "prefix": "neg_capture",
     "where": "m.san LIKE '%x%' AND m.san NOT LIKE '%+%'",
     "filter": lambda b, m: see_move(b, m) >= 100,
     "reasoning": "Capture winning material, SEE >= +100 cp."},
    {"key": "equal_material_trade", "prefix": "neg_trade",
     "where": "m.san LIKE '%x%' AND m.san NOT LIKE '%+%'",
     "filter": lambda b, m: see_move(b, m) == 0,
     "reasoning": "Even exchange, SEE == 0."},
    {"key": "hung_piece_blunder", "prefix": "neg_blunder",
     "where": "m.move_number BETWEEN 8 AND 35",
     "filter": lambda b, m: see_move(b, m) <= -250,
     "reasoning": "Move loses material outright, SEE <= -250 cp."},
]


def source_db_content_sha256(conn) -> str:
    h = hashlib.sha256()
    for sql in ("SELECT id, white_username, black_username, date FROM games ORDER BY id",
                "SELECT id, game_id, move_number, fen_before, uci, san FROM moves ORDER BY id"):
        for row in conn.execute(sql):
            h.update(repr(tuple(row)).encode())
    return h.hexdigest()


def _positives():
    verify_all_historical_positives()
    out = []
    for g in HISTORICAL_GAMES:
        out.append({
            "id": g["id"], "fen": g["target_fen"], "move_uci": g["target_uci"],
            "move_san": g["target_san"],
            "source": f"{g['white']} vs {g['black']} ({g['date']})",
            "source_game_id": g["id"], "event": g["event"], "site": g["site"],
            "date": g["date"], "round": g["round"], "move_number": g["target_move_number"],
            "turn": "white" if g["target_color"] == chess.WHITE else "black",
            "source_url": g["source_url"], "category": g["category"],
            "expected_classification": "brilliant",
            "is_tactical_sacrifice": g["is_tactical_sacrifice"],
            "reasoning": g["tactical_rationale"],
            "replay_verified": True,
            "external_source_verified": False,
            "human_label_review": "not_performed",
        })
    return out


def build_dataset_v3(db_path="data/chess_brilliants.db",
                     output_path="validation_suite/validation_dataset_v3.json",
                     seed=42):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    rng = random.Random(seed)

    positions = _positives()
    seen_keys = {(p["fen"], p["move_uci"]) for p in positions}
    used_games = set()  # global across all negative categories

    for spec in NEGATIVE_SPECS:
        by_game = defaultdict(list)
        for r in conn.execute(_BASE.format(where=spec["where"])):
            by_game[str(r["game_id"])].append(r)
        game_ids = sorted(by_game)
        rng.shuffle(game_ids)

        picked = 0
        for gid in game_ids:
            if picked == PER_CATEGORY:
                break
            if gid in used_games:
                continue
            rows = list(by_game[gid])  # already ordered by move id
            rng.shuffle(rows)
            for r in rows:
                key = (r["fen_before"], r["uci"])
                if key in seen_keys:
                    continue
                try:
                    b = chess.Board(r["fen_before"])
                    m = chess.Move.from_uci(r["uci"])
                    ok = m in b.legal_moves and b.san(m) == r["san"] and spec["filter"](b, m)
                except Exception:
                    ok = False
                if not ok:
                    continue
                seen_keys.add(key)
                used_games.add(gid)
                picked += 1
                positions.append({
                    "id": f"{spec['prefix']}_{picked:03d}_{gid}",
                    "fen": r["fen_before"], "move_uci": r["uci"], "move_san": r["san"],
                    "source": f"{r['white_username']} vs {r['black_username']} ({r['date']})",
                    "source_game_id": gid, "move_number": r["move_number"],
                    "turn": "white" if b.turn == chess.WHITE else "black",
                    "category": spec["key"], "expected_classification": "rejected",
                    "is_tactical_sacrifice": False, "reasoning": spec["reasoning"],
                })
                break
        if picked < PER_CATEGORY:
            raise RuntimeError(
                f"{spec['key']}: only {picked} of {PER_CATEGORY} eligible unused games")

    check_global_negative_separation(positions)

    payload = json.dumps(positions, indent=2).encode()
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(payload)
    db_hash = source_db_content_sha256(conn)
    conn.close()
    meta = {
        "seed": seed,
        "dataset_sha256": hashlib.sha256(payload).hexdigest(),
        "source_db_content_sha256": db_hash,
        "per_category": PER_CATEGORY,
        "records": len(positions),
    }
    out.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2))
    return meta


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--db", default="data/chess_brilliants.db")
    ap.add_argument("--out", default="validation_suite/validation_dataset_v3.json")
    a = ap.parse_args()
    print(json.dumps(build_dataset_v3(a.db, a.out, a.seed), indent=2))
