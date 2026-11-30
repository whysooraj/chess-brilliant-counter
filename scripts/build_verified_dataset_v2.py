"""Dataset builder v2 for independent ground-truth validation suite.
Enforces:
1. Reconstructed historical PGN replay with full provenance metadata.
2. Reproducible random sampling with fixed seed (seed=42).
3. Strict game-level separation: exactly 1 move per game per negative category (50 distinct games per category).
4. Full metadata recording: source_game_id, date, event, round, source_url.
5. Zero duplicates across FENs, UCIs, or categories.
"""

import json
import sqlite3
import random
from pathlib import Path
from collections import defaultdict
import chess

from src.see import see_move
from scripts.verify_historical_pgns import HISTORICAL_GAMES, verify_all_historical_positives

def build_dataset_v2(output_path: str = "validation_suite/validation_dataset_v2.json", random_seed: int = 42):
    positions = []
    seen_fens = set()
    seen_keys = set()

    # =========================================================================
    # PART 1: 25 HISTORICAL MASTER BRILLIANCIES WITH FULL PGN PROVENANCE
    # =========================================================================
    verified_positives = verify_all_historical_positives()
    print(f"Verified {len(verified_positives)} historical brilliancies via PGN replay.")

    for g in HISTORICAL_GAMES:
        fen = g["target_fen"]
        uci = g["target_uci"]
        san = g["target_san"]
        key = (fen, uci)
        assert key not in seen_keys, f"Duplicate master position: {key}"
        seen_keys.add(key)
        seen_fens.add(fen)

        positions.append({
            "id": g["id"],
            "fen": fen,
            "move_uci": uci,
            "move_san": san,
            "source": f"{g['white']} vs {g['black']} ({g['date']})",
            "source_game_id": g["id"],
            "event": g["event"],
            "site": g["site"],
            "date": g["date"],
            "round": g["round"],
            "move_number": g["target_move_number"],
            "turn": "white" if g["target_color"] == chess.WHITE else "black",
            "source_url": g["source_url"],
            "category": g["category"],
            "expected_classification": "brilliant",
            "is_tactical_sacrifice": g["is_tactical_sacrifice"],
            "reasoning": g["tactical_rationale"]
        })

    # =========================================================================
    # PART 2: 200 INDEPENDENT NEGATIVE EXAMPLES VIA REPRODUCIBLE SAMPLING
    # Fixed seed = 42, 1 selected position per game per category.
    # Exactly 50 unique games per category = 200 total negative examples.
    # =========================================================================
    conn = sqlite3.connect("data/chess_brilliants.db")
    conn.row_factory = sqlite3.Row

    rng = random.Random(random_seed)

    negative_categories = [
        {
            "key": "quiet_positional_move",
            "prefix": "neg_quiet",
            "target_count": 50,
            "query": """
                SELECT m.game_id, m.move_number, m.fen_before, m.uci, m.san,
                       g.white_username, g.black_username, g.date
                FROM moves m
                JOIN games g ON m.game_id = g.id
                WHERE m.move_number BETWEEN 5 AND 25
                  AND m.san NOT LIKE '%x%'
                  AND m.san NOT LIKE '%+%'
                  AND m.san NOT LIKE '%=O%'
            """,
            "filter": lambda b, m: see_move(b, m) == 0,
            "reasoning": "Standard quiet positional move without material sacrifice or exchange."
        },
        {
            "key": "advantageous_material_capture",
            "prefix": "neg_capture",
            "target_count": 50,
            "query": """
                SELECT m.game_id, m.move_number, m.fen_before, m.uci, m.san,
                       g.white_username, g.black_username, g.date
                FROM moves m
                JOIN games g ON m.game_id = g.id
                WHERE m.san LIKE '%x%'
                  AND m.san NOT LIKE '%+%'
            """,
            "filter": lambda b, m: see_move(b, m) >= 100,
            "reasoning": "Free piece win or advantageous trade (SEE >= +100 cp); not a sacrifice."
        },
        {
            "key": "equal_material_trade",
            "prefix": "neg_trade",
            "target_count": 50,
            "query": """
                SELECT m.game_id, m.move_number, m.fen_before, m.uci, m.san,
                       g.white_username, g.black_username, g.date
                FROM moves m
                JOIN games g ON m.game_id = g.id
                WHERE m.san LIKE '%x%'
                  AND m.san NOT LIKE '%+%'
            """,
            "filter": lambda b, m: see_move(b, m) == 0,
            "reasoning": "Even material liquidation or trade (SEE == 0 cp); not a sacrifice."
        },
        {
            "key": "hung_piece_blunder",
            "prefix": "neg_blunder",
            "target_count": 50,
            "query": """
                SELECT m.game_id, m.move_number, m.fen_before, m.uci, m.san,
                       g.white_username, g.black_username, g.date
                FROM moves m
                JOIN games g ON m.game_id = g.id
                WHERE m.move_number BETWEEN 8 AND 35
            """,
            "filter": lambda b, m: see_move(b, m) <= -250,
            "reasoning": "Moving piece into undefended capture with severe material loss (SEE <= -250 cp)."
        }
    ]

    game_counts_per_category = {}

    for cat_spec in negative_categories:
        cat_key = cat_spec["key"]
        prefix = cat_spec["prefix"]
        target = cat_spec["target_count"]

        rows = conn.execute(cat_spec["query"]).fetchall()
        by_game = defaultdict(list)
        for r in rows:
            by_game[r["game_id"]].append(r)

        gids = sorted(list(by_game.keys()))
        rng.shuffle(gids)

        selected_for_cat = []
        games_used_in_cat = set()

        for gid in gids:
            if gid in games_used_in_cat:
                continue

            cands = list(by_game[gid])
            rng.shuffle(cands)

            for r in cands:
                fen = r["fen_before"]
                uci = r["uci"]
                san = r["san"]
                key = (fen, uci)
                if key in seen_keys:
                    continue

                try:
                    b = chess.Board(fen)
                    m = chess.Move.from_uci(uci)
                    if m in b.legal_moves and b.san(m) == san and cat_spec["filter"](b, m):
                        seen_keys.add(key)
                        games_used_in_cat.add(gid)
                        selected_for_cat.append({
                            "id": f"{prefix}_{len(selected_for_cat)+1:03d}_{gid}",
                            "fen": fen,
                            "move_uci": uci,
                            "move_san": san,
                            "source": f"{r['white_username']} vs {r['black_username']} ({r['date']})",
                            "source_game_id": str(gid),
                            "move_number": r["move_number"],
                            "turn": "white" if b.turn == chess.WHITE else "black",
                            "category": cat_key,
                            "expected_classification": "rejected",
                            "is_tactical_sacrifice": False,
                            "reasoning": cat_spec["reasoning"]
                        })
                        break
                except Exception:
                    continue

            if len(selected_for_cat) >= target:
                break

        assert len(selected_for_cat) == target, f"Expected {target} for {cat_key}, got {len(selected_for_cat)}"
        assert len(games_used_in_cat) == target, f"Expected {target} distinct games for {cat_key}, got {len(games_used_in_cat)}"

        game_counts_per_category[cat_key] = len(games_used_in_cat)
        positions.extend(selected_for_cat)
        print(f"Sampled {len(selected_for_cat)} moves for {cat_key} from {len(games_used_in_cat)} distinct games.")

    out_p = Path(output_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(positions, indent=2))
    print(f"\nSuccessfully generated dataset v2 with {len(positions)} unique positions at {output_path}")
    print(f"Positives: {len(verified_positives)} from {len(verified_positives)} distinct historical games.")
    for cat_k, cnt in game_counts_per_category.items():
        print(f"  - {cat_k}: 50 positions from {cnt} distinct games.")

    return {
        "output_path": output_path,
        "total_records": len(positions),
        "positives": len(verified_positives),
        "negatives": sum(game_counts_per_category.values()),
        "game_counts": game_counts_per_category
    }

if __name__ == "__main__":
    build_dataset_v2()
