"""DEPRECATED: scans both players' moves (see run_held_out_v4.py). Kept for history.

Held-out archive evaluation builder and runner.

Selects 50 random games with zero overlap with V1, V2, V3, or classifier development.
Scans all 3,494 moves using the production candidate sacrifice detector.
Runs Stockfish 18 evaluation and classification on all candidate sacrifices.
Produces structured JSON and Markdown audit reports with manual review fields.
"""
import json
import time
import hashlib
import random
import sqlite3
from pathlib import Path
import chess

from src.db import Database
from src.engine import StockfishEngine
from src.classifier import BrilliantClassifier
from src.parser import is_candidate_sacrifice

def get_previously_used_game_ids():
    """Frozen list built from all git revisions of V1/V2/V3 (see collect_used_game_ids.py)."""
    return {str(g) for g in json.loads(Path("validation_suite/previously_used_game_ids.json").read_text())}


def run_held_out_evaluation(
    db_path: str = "data/chess_brilliants.db",
    num_games: int = 50,
    seed: int = 20261201,
    output_dataset_path: str = "validation_suite/held_out_dataset.json",
    output_report_json: str = "validation_suite/held_out_report.json",
    output_report_md: str = "validation_suite/held_out_report.md"
):
    previously_used = get_previously_used_game_ids()
    print(f"Loaded {len(previously_used)} previously used game IDs to enforce strict isolation.")

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    # Select all eligible games ordered deterministically
    cur = conn.cursor()
    cur.execute("SELECT id, white_username, black_username, date FROM games ORDER BY id")
    all_games = cur.fetchall()

    eligible_games = [g for g in all_games if str(g["id"]) not in previously_used]
    assert len(eligible_games) >= num_games, f"Not enough eligible games: {len(eligible_games)} < {num_games}"

    # Deterministic sampling
    rng = random.Random(seed)
    rng.shuffle(eligible_games)
    selected_games = eligible_games[:num_games]
    selected_game_ids = [str(g["id"]) for g in selected_games]

    # Verify 0 overlap
    overlap = set(selected_game_ids).intersection(previously_used)
    assert len(overlap) == 0, f"Critical error: Game overlap detected: {overlap}"
    print(f"Sampled {len(selected_games)} virgin games. Overlap with previous datasets: 0 games.")

    # Extract all moves and detect candidate sacrifices
    total_moves_processed = 0
    candidate_records = []
    game_metadata_map = {}

    for g in selected_games:
        gid = str(g["id"])
        game_metadata_map[gid] = {
            "white": g["white_username"],
            "black": g["black_username"],
            "date": g["date"]
        }
        moves = conn.execute(
            "SELECT id, move_number, fen_before, uci, san FROM moves WHERE game_id = ? ORDER BY id",
            (gid,)
        ).fetchall()
        total_moves_processed += len(moves)

        for m in moves:
            fen = m["fen_before"]
            uci = m["uci"]
            san = m["san"]
            try:
                b = chess.Board(fen)
                mv = chess.Move.from_uci(uci)
                if mv in b.legal_moves:
                    is_cand, reason = is_candidate_sacrifice(b, mv)
                    if is_cand:
                        candidate_records.append({
                            "candidate_id": f"heldout_{len(candidate_records)+1:03d}_{gid}",
                            "game_id": gid,
                            "white": g["white_username"],
                            "black": g["black_username"],
                            "date": g["date"],
                            "move_number": m["move_number"],
                            "turn": "white" if b.turn == chess.WHITE else "black",
                            "fen": fen,
                            "move_uci": uci,
                            "move_san": san,
                            "candidate_reason": reason,
                            "manual_review_status": "unreviewed"
                        })
            except Exception:
                continue

    print(f"Processed {len(selected_games)} games, {total_moves_processed} total moves.")
    print(f"Detected {len(candidate_records)} candidate sacrifices ({len(candidate_records)/total_moves_processed*100:.2f}% of moves).")

    # Save held-out candidate dataset
    dataset_payload = json.dumps(candidate_records, indent=2).encode("utf-8")
    dataset_sha256 = hashlib.sha256(dataset_payload).hexdigest()
    out_ds = Path(output_dataset_path)
    out_ds.parent.mkdir(parents=True, exist_ok=True)
    out_ds.write_bytes(dataset_payload)
    print(f"Saved held-out dataset to {output_dataset_path} (SHA-256: {dataset_sha256})")

    # Evaluate all candidate moves with Stockfish
    db = Database(db_path)
    engine = StockfishEngine(threads=4, hash_mb=1024, db_conn=db.get_connection())
    classifier = BrilliantClassifier(default_time=0.3, deep_time=1.0, multipv=2)

    cache_hits_before = engine.cache_hits
    cache_misses_before = engine.cache_misses
    start_eval_time = time.time()

    brilliant_candidates = []
    borderline_candidates = []
    rejected_candidates = []

    eval_results = []

    for c in candidate_records:
        engine.clear_hash()  # fresh transposition table per candidate (see Phase 1 findings)
        res = classifier.verify_candidate(engine, c["fen"], c["move_uci"], player_rating=1500)
        classification = res["classification"]
        eval_item = {
            **c,
            "prediction": classification,
            "best_uci": res.get("best_uci"),
            "eval_before": res.get("eval_before"),
            "eval_after": res.get("eval_after"),
            "acceptance_eval": res.get("acceptance_eval"),
            "is_material_concession": res.get("is_material_concession"),
            "is_best_move": res.get("is_best_move"),
            "notes": res.get("notes"),
            "manual_review": {
                "status": "unreviewed",
                "human_confirmed_brilliant": None,
                "tactical_rationale": "Pending manual review by human analyst."
            }
        }
        eval_results.append(eval_item)

        if classification == "brilliant":
            brilliant_candidates.append(eval_item)
        elif classification == "borderline":
            borderline_candidates.append(eval_item)
        else:
            rejected_candidates.append(eval_item)

    total_eval_duration = round(time.time() - start_eval_time, 2)
    cache_hits_delta = engine.cache_hits - cache_hits_before
    cache_misses_delta = engine.cache_misses - cache_misses_before

    engine.close()

    # Build report
    report = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "sampling_metadata": {
            "random_seed": seed,
            "games_sampled_count": len(selected_games),
            "sampled_game_ids": selected_game_ids,
            "dataset_sha256": dataset_sha256,
            "dataset_path": output_dataset_path,
            "total_moves_scanned": total_moves_processed,
            "candidate_sacrifices_found": len(candidate_records),
            "candidate_rate_pct": round(len(candidate_records) / total_moves_processed * 100, 2),
            "overlap_with_previous_datasets": 0
        },
        "engine_metadata": {
            "engine_version": engine.engine_version,
            "threads": engine.threads,
            "hash_mb": engine.hash_mb,
            "deep_time": classifier.deep_time,
            "multipv": classifier.multipv,
            "runtime_seconds": total_eval_duration,
            "cache_hits": cache_hits_delta,
            "cache_misses": cache_misses_delta
        },
        "classification_summary": {
            "brilliant_count": len(brilliant_candidates),
            "brilliant_pct_of_candidates": round(len(brilliant_candidates) / len(candidate_records) * 100, 2),
            "brilliant_pct_of_moves": round(len(brilliant_candidates) / total_moves_processed * 100, 3),
            "borderline_count": len(borderline_candidates),
            "borderline_pct_of_candidates": round(len(borderline_candidates) / len(candidate_records) * 100, 2),
            "rejected_count": len(rejected_candidates),
            "rejected_pct_of_candidates": round(len(rejected_candidates) / len(candidate_records) * 100, 2)
        },
        "brilliant_candidates": brilliant_candidates,
        "borderline_candidates": borderline_candidates,
        "all_evaluations": eval_results
    }

    Path(output_report_json).write_text(json.dumps(report, indent=2))
    print(f"Saved held-out JSON report to {output_report_json}")

    # Build Markdown report
    sep_status = "PASSED" if not overlap else "FAILED"
    md = f"""# Held-Out Archive Evaluation Report

- **Evaluation Timestamp**: {report['timestamp']}
- **Held-Out Games Processed**: {len(selected_games)} games
- **Total Archive Moves Scanned**: {total_moves_processed:,} moves
- **Held-Out Dataset Path**: `{output_dataset_path}`
- **Held-Out Dataset SHA-256**: `{dataset_sha256}`
- **Random Sampling Seed**: `{seed}`
- **Dataset Separation**: {sep_status} ({len(previously_used)} historical game ids checked, {len(overlap)} overlapping)
- **Engine Signature**: `{engine.engine_version}`
- **Search Parameters**: Threads: {engine.threads}, Hash: {engine.hash_mb}MB, Deep Time: {classifier.deep_time}s, MultiPV: {classifier.multipv}
- **Runtime**: {total_eval_duration}s (Cache Hits: {cache_hits_delta}, Cache Misses: {cache_misses_delta})

---

## 1. Candidate Screening & Classification Summary

> [!NOTE]
> In random game archives, moves are unlabelled. This evaluation measures real-world candidate frequency, candidate yield, and provides an empirical inspection of predicted brilliancies and borderline moves. **All candidates are marked unreviewed pending human master confirmation.**

| Stage | Move Count | % of Total Moves | % of Screened Candidates |
|---|---|---|---|
| **Total Archive Moves Scanned** | **{total_moves_processed:,}** | 100.00% | - |
| **Candidate Sacrifices Detected** | **{len(candidate_records)}** | **{len(candidate_records)/total_moves_processed*100:.2f}%** | 100.00% |
| ├── **Confirmed Brilliant (`!!`)** | **{len(brilliant_candidates)}** | **{len(brilliant_candidates)/total_moves_processed*100:.3f}%** (~1 in {round(total_moves_processed/max(1, len(brilliant_candidates))):,}) | **{len(brilliant_candidates)/len(candidate_records)*100:.2f}%** |
| ├── **Borderline Candidates** | **{len(borderline_candidates)}** | **{len(borderline_candidates)/total_moves_processed*100:.3f}%** | **{len(borderline_candidates)/len(candidate_records)*100:.2f}%** |
| └── **Tactically Refuted / Rejected** | **{len(rejected_candidates)}** | **{len(rejected_candidates)/total_moves_processed*100:.2f}%** | **{len(rejected_candidates)/len(candidate_records)*100:.2f}%** |

---

## 2. Predicted Brilliant Moves (`!!`) ({len(brilliant_candidates)})

"""
    if not brilliant_candidates:
        md += "_No moves met the strict confirmed brilliant criteria in this 50-game sample._\n\n"
    else:
        for b in brilliant_candidates:
            md += f"""### `{b['candidate_id']}` — {b['move_san']} ({b['move_uci']})
- **Game ID**: `{b['game_id']}` | **Date**: {b['date']} | **Players**: {b['white']} vs {b['black']}
- **Move Number**: {b['move_number']} ({b['turn'].capitalize()})
- **FEN**: `{b['fen']}`
- **Engine Eval**: Before: `{b['eval_before']}`, After: `{b['eval_after']}`, Opponent Best Reply: `{b['acceptance_eval']}`
- **Classifier Notes**: {b['notes']}
- **Detection Trigger**: {b['candidate_reason']}
- **Manual Review Status**: `[ ] Unreviewed` (Human-confirmed: `Pending`)

---
"""

    md += f"""## 3. Predicted Borderline Moves ({len(borderline_candidates)})

"""
    for b in borderline_candidates:
        md += f"""### `{b['candidate_id']}` — {b['move_san']} ({b['move_uci']})
- **Game ID**: `{b['game_id']}` | **Date**: {b['date']} | **Players**: {b['white']} vs {b['black']}
- **Move Number**: {b['move_number']} ({b['turn'].capitalize()})
- **FEN**: `{b['fen']}`
- **Engine Eval**: Before: `{b['eval_before']}`, After: `{b['eval_after']}`
- **Classifier Notes**: {b['notes']}
- **Manual Review Status**: `[ ] Unreviewed`

---
"""

    md += f"""## 4. Distinct Game List (50 Games Sampled)

| Index | Game ID | White | Black | Date |
|---|---|---|---|---|
"""
    for idx, gid in enumerate(selected_game_ids, 1):
        ginfo = game_metadata_map[gid]
        md += f"| {idx} | `{gid}` | {ginfo['white']} | {ginfo['black']} | {ginfo['date']} |\n"

    Path(output_report_md).write_text(md)
    print(f"Saved held-out Markdown report to {output_report_md}")

    return report

if __name__ == "__main__":
    run_held_out_evaluation()
