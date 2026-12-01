"""Held-out evaluation V4: only the account owner's own moves, single-thread engine,
verified hash clear before every candidate, cache disabled, repeated runs compared.

Classifier and thresholds are untouched. Predictions are unreviewed model outputs.
"""
import hashlib
import json
import random
import sqlite3
import time
from pathlib import Path

import chess

from src.engine import StockfishEngine
from src.classifier import BrilliantClassifier
from src.parser import is_candidate_sacrifice
from scripts.held_out_lib import USERNAME, split_moves, compare_runs

PREV_IDS = Path("validation_suite/previously_used_game_ids.json")
OUT = Path("validation_suite")


def build_candidates(db_path, num_games, seed):
    prev = {str(g) for g in json.loads(PREV_IDS.read_text())}
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    games = [g for g in conn.execute(
        "SELECT id, white_username, black_username, date FROM games ORDER BY id")
        if str(g["id"]) not in prev]
    random.Random(seed).shuffle(games)
    games = games[:num_games]
    ids = [str(g["id"]) for g in games]
    overlap = set(ids) & prev
    assert not overlap, overlap

    own_total = opp_total = 0
    cands = []
    per_game = []
    for g in games:
        rows = conn.execute(
            "SELECT move_number, fen_before, uci, san FROM moves WHERE game_id = ? ORDER BY id",
            (g["id"],)).fetchall()
        own, opp = split_moves(rows, g["white_username"], g["black_username"])
        own_total += len(own)
        opp_total += opp
        color = "white" if (g["white_username"] or "").lower() == USERNAME else "black"
        per_game.append({"game_id": str(g["id"]), "own_color": color, "date": g["date"],
                         "white": g["white_username"], "black": g["black_username"],
                         "own_moves": len(own), "opponent_moves_skipped": opp})
        for m in own:
            b = chess.Board(m["fen_before"])
            try:
                mv = chess.Move.from_uci(m["uci"])
                if mv not in b.legal_moves:
                    continue
                ok, reason = is_candidate_sacrifice(b, mv)
            except Exception:
                continue
            if ok:
                cands.append({
                    "candidate_id": f"heldout4_{len(cands) + 1:03d}_{g['id']}",
                    "game_id": str(g["id"]), "own_color": color, "date": g["date"],
                    "white": g["white_username"], "black": g["black_username"],
                    "move_number": m["move_number"], "fen": m["fen_before"],
                    "move_uci": m["uci"], "move_san": m["san"],
                    "candidate_reason": reason, "manual_review_status": "unreviewed"})
    stats = {"games": len(games), "own_moves": own_total, "opponent_moves_skipped": opp_total,
             "total_moves": own_total + opp_total, "overlap": 0,
             "previous_ids_checked": len(prev)}
    return ids, per_game, cands, stats


def run_once(cands, threads=1, hash_mb=256):
    """Fresh engine process, no result cache, verified hash clear before each candidate."""
    engine = StockfishEngine(threads=threads, hash_mb=hash_mb, db_conn=None)
    clf = BrilliantClassifier(default_time=0.3, deep_time=1.0, multipv=2)
    t0 = time.time()
    out = {}
    for c in cands:
        engine.clear_hash()  # raises EngineStateError on failure
        r = clf.verify_candidate(engine, c["fen"], c["move_uci"], player_rating=1500)
        out[c["candidate_id"]] = {
            "prediction": r["classification"], "best_uci": r.get("best_uci"),
            "eval_before": r.get("eval_before"), "eval_after": r.get("eval_after"),
            "acceptance_eval": r.get("acceptance_eval"), "notes": r.get("notes"),
            "is_material_concession": r.get("is_material_concession"),
            "is_best_move": r.get("is_best_move")}
    settings = {"engine_version": engine.engine_version, "threads": engine.threads,
                "hash_mb": engine.hash_mb, "default_time": clf.default_time,
                "deep_time": clf.deep_time, "multipv": clf.multipv, "result_cache": "disabled",
                "hash_clear": "verified before every candidate" if threads == 1
                              else "command checked only (threads > 1)",
                "player_rating_used": 1500}
    runtime = round(time.time() - t0, 2)
    engine.close()
    return out, settings, runtime


def md_candidate(c, r):
    return (f"### `{c['candidate_id']}` {c['move_san']} (`{c['move_uci']}`)\n"
            f"- Game `{c['game_id']}`, {c['date']}, {c['white']} vs {c['black']}, "
            f"move {c['move_number']} (you played {c['own_color']})\n"
            f"- FEN: `{c['fen']}`\n"
            f"- Detector: {c['candidate_reason']}\n"
            f"- Engine: best `{r['best_uci']}`, eval before {r['eval_before']}, after {r['eval_after']}, "
            f"after best reply {r['acceptance_eval']}\n"
            f"- Classifier reasoning: {r['notes']}\n"
            f"- Review status: unreviewed prediction (human-confirmed: no)\n")


def main(db_path="data/chess_brilliants.db", num_games=50, seed=20261201, runs=5):
    ids, per_game, cands, st = build_candidates(db_path, num_games, seed)
    payload = json.dumps(cands, indent=2).encode()
    ds_sha = hashlib.sha256(payload).hexdigest()
    (OUT / "held_out_dataset_v4.json").write_bytes(payload)
    print(f"{st['games']} games, own moves {st['own_moves']}, opponent skipped "
          f"{st['opponent_moves_skipped']}, candidates {len(cands)}, sha {ds_sha}")

    all_runs, settings, runtimes = [], None, []
    for i in range(runs):
        res, settings, rt = run_once(cands)
        all_runs.append(res)
        runtimes.append(rt)
        print(f"run {i + 1}/{runs} done in {rt}s", flush=True)
    repro = compare_runs(all_runs)
    first = all_runs[0]
    counts = {k: sum(1 for r in first.values() if r["prediction"] == k)
              for k in ("brilliant", "borderline", "rejected")}

    report = {"timestamp": time.strftime("%Y-%m-%d %H:%M:%S"), "username": USERNAME,
              "seed": seed, "dataset_sha256": ds_sha, "sampled_game_ids": ids,
              "scan": st, "per_game": per_game, "candidates": len(cands),
              "counts_run1": counts, "settings": settings, "runtimes_s": runtimes,
              "reproducibility": repro,
              "results_run1": [{**c, **first[c["candidate_id"]]} for c in cands]}
    (OUT / "held_out_report_v4.json").write_text(json.dumps(report, indent=2))

    by = lambda k: [(c, first[c["candidate_id"]]) for c in cands if first[c["candidate_id"]]["prediction"] == k]
    L = ["# Held-Out Evaluation V4 (own moves only)\n",
         f"- Account: `{USERNAME}`; moves by the opponent are skipped before candidate detection",
         f"- Timestamp: {report['timestamp']}",
         f"- Dataset: `validation_suite/held_out_dataset_v4.json`, SHA-256 `{ds_sha}`",
         f"- Sampling: seed `{seed}`, {st['games']} games, overlap with {st['previous_ids_checked']} historical game ids: {st['overlap']}",
         f"- Engine: `{settings['engine_version']}`, threads {settings['threads']}, hash {settings['hash_mb']} MB, "
         f"default time {settings['default_time']} s, deep time {settings['deep_time']} s, MultiPV {settings['multipv']}, "
         f"assumed rating {settings['player_rating_used']}",
         f"- Hash clear: {settings['hash_clear']}; result cache: {settings['result_cache']}",
         f"- Runtime per run: {runtimes} s\n",
         "## 1. Scan\n",
         "| Item | Count |\n|---|---|",
         f"| Games sampled | {st['games']} |",
         f"| Total moves in those games | {st['total_moves']} |",
         f"| Your moves scanned | {st['own_moves']} |",
         f"| Opponent moves skipped | {st['opponent_moves_skipped']} |",
         f"| Candidate sacrifices (your moves only) | {len(cands)} |",
         f"| Predicted brilliant | {counts['brilliant']} |",
         f"| Predicted borderline | {counts['borderline']} |",
         f"| Rejected | {counts['rejected']} |\n",
         f"Predicted brilliant per your moves: {counts['brilliant']} / {st['own_moves']} "
         f"({counts['brilliant'] / max(1, st['own_moves']) * 100:.3f}%). These are unreviewed classifier outputs, "
         "not confirmed brilliancies.\n",
         "## 2. Reproducibility (same dataset, fresh engine process each run)\n",
         f"- Runs: {repro['runs']}; candidates: {repro['candidates']}",
         f"- Predictions identical in every run: {'yes' if not repro['prediction_varies'] else 'NO'}",
         f"- All recorded scores and notes identical in every run: {'yes' if repro['all_fields_identical'] else 'NO'}"]
    if repro["varying_by_field"]:
        for f, v in repro["varying_by_field"].items():
            L.append(f"- Varying `{f}`: {len(v)} candidate(s): {', '.join(v[:10])}")
    L.append("")
    L.append(f"## 3. Predicted brilliant ({counts['brilliant']}), unreviewed\n")
    L += [md_candidate(c, r) for c, r in by("brilliant")] or ["None.\n"]
    L.append(f"## 4. Predicted borderline ({counts['borderline']}), unreviewed\n")
    L += [md_candidate(c, r) for c, r in by("borderline")] or ["None.\n"]
    L.append("## 5. Games\n")
    L.append("| Game | You | Date | Your moves | Opponent moves skipped |\n|---|---|---|---|---|")
    for g in per_game:
        L.append(f"| `{g['game_id']}` | {g['own_color']} | {g['date']} | {g['own_moves']} | {g['opponent_moves_skipped']} |")
    (OUT / "held_out_report_v4.md").write_text("\n".join(L) + "\n")
    print("reports written")
    return report


if __name__ == "__main__":
    main()
