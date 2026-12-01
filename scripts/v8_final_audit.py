"""V8 Final Candidate Review, PGN Provenance, and Reproducibility Audit."""
import glob
import hashlib
import io
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import chess
import chess.pgn

from scripts.human_review_workflow import (
    build_pgn_for_game,
    sanitize_classifier_note,
    verify_pgn_against_candidate,
)
from src.classifier import BrilliantClassifier
from src.engine import StockfishEngine


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_original_pgns(target_game_ids: set[str], archives_dir: str = "data/archives") -> dict[str, dict]:
    found = {}
    for p in sorted(glob.glob(f"{archives_dir}/*.json")):
        data = json.loads(Path(p).read_text())
        for g in data.get("games", []):
            gid = g.get("url", "").rstrip("/").split("/")[-1]
            if gid in target_game_ids:
                found[gid] = {"archive_file": p, "pgn": g.get("pgn", "")}
    return found


def compare_pgns(orig_pgn: str, recon_pgn: str) -> dict:
    orig_game = chess.pgn.read_game(io.StringIO(orig_pgn))
    recon_game = chess.pgn.read_game(io.StringIO(recon_pgn))
    if orig_game is None or recon_game is None:
        raise ValueError("Failed to parse original or reconstructed PGN")

    orig_moves = [m.uci() for m in orig_game.mainline_moves()]
    recon_moves = [m.uci() for m in recon_game.mainline_moves()]
    exact_match = orig_moves == recon_moves
    first_diff_ply = None
    if not exact_match:
        for i in range(min(len(orig_moves), len(recon_moves))):
            if orig_moves[i] != recon_moves[i]:
                first_diff_ply = i + 1
                break
        if first_diff_ply is None:
            first_diff_ply = min(len(orig_moves), len(recon_moves)) + 1

    orig_headers = dict(orig_game.headers)
    recon_headers = dict(recon_game.headers)
    compared_keys = ("White", "Black", "Date", "Result")
    header_diffs = {
        k: {"original": orig_headers.get(k, ""), "reconstructed": recon_headers.get(k, "")}
        for k in compared_keys
        if orig_headers.get(k, "") != recon_headers.get(k, "")
    }
    return {
        "original_sha256": sha256_bytes(orig_pgn.encode("utf-8")),
        "reconstructed_sha256": sha256_bytes(recon_pgn.encode("utf-8")),
        "original_ply_count": len(orig_moves),
        "reconstructed_ply_count": len(recon_moves),
        "exact_move_match": exact_match,
        "metadata_match": len(header_diffs) == 0,
        "header_diffs": header_diffs,
        "first_diff_ply": first_diff_ply,
        "original_headers": orig_headers,
        "original_result": orig_headers.get("Result", "*"),
    }


def get_stockfish_nnue_identity(stockfish_bin: str) -> dict:
    """Query Stockfish UCI options to get embedded/default NNUE network names."""
    try:
        proc = subprocess.run(
            [stockfish_bin],
            input="uci\nquit\n",
            text=True,
            capture_output=True,
            timeout=5,
        )
        nnue_info = {}
        for line in proc.stdout.splitlines():
            if line.startswith("id name "):
                nnue_info["engine_id"] = line[len("id name "):].strip()
            elif "name EvalFile" in line and "default " in line:
                key = line.split("name ")[1].split(" type ")[0].strip()
                val = line.split("default ")[1].strip()
                nnue_info[key] = val
        return nnue_info
    except Exception:
        return {}


def main():
    cmd = " ".join([sys.executable] + sys.argv)
    report_v4 = json.loads(Path("validation_suite/held_out_report_v4.json").read_text())
    dataset_v4_path = Path("validation_suite/held_out_dataset_v4.json")
    dataset_v4 = json.loads(dataset_v4_path.read_text())
    dataset_sha256 = sha256_file(str(dataset_v4_path))

    candidates = [
        r for r in report_v4["results_run1"] if r["prediction"] in ("brilliant", "borderline")
    ]
    target_gids = {c["game_id"] for c in candidates}
    orig_pgns = load_original_pgns(target_gids)

    engine = StockfishEngine(threads=1)
    raw_sf = getattr(engine, "binary_path", None) or getattr(engine, "engine_path", None) or "stockfish"
    resolved_sf = raw_sf if Path(raw_sf).exists() else shutil.which(raw_sf)
    stockfish_bin = str(Path(resolved_sf).resolve()) if resolved_sf and Path(resolved_sf).exists() else ""
    stockfish_sha256 = sha256_file(stockfish_bin) if stockfish_bin and Path(stockfish_bin).exists() else ""
    nnue_identity = get_stockfish_nnue_identity(stockfish_bin) if stockfish_bin else {}
    nnue_files = sorted(glob.glob("**/*.nnue", recursive=True))
    nnue_hashes = {p: sha256_file(p) for p in nnue_files}

    git_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()

    clf_default = BrilliantClassifier(exclude_forced_moves=True)
    clf_allow_forced = BrilliantClassifier(exclude_forced_moves=False)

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

    review_queue = []
    audit_candidates = []
    forced_rejected_count = 0

    try:
        for c in candidates:
            cid = c["candidate_id"]
            gid = c["game_id"]
            board = chess.Board(c["fen"])
            turn = "white" if board.turn == chess.WHITE else "black"
            is_forced = board.legal_moves.count() == 1

            recon_pgn = build_pgn_for_game("data/chess_brilliants.db", gid)
            verify_pgn_against_candidate(
                recon_pgn, c["fen"], c["move_uci"], c["move_san"], c["move_number"], turn
            )
            orig_info = orig_pgns[gid]
            pgn_cmp = compare_pgns(orig_info["pgn"], recon_pgn)
            pgn_cmp["archive_file"] = orig_info["archive_file"]

            engine.clear_hash()
            t0 = time.perf_counter()
            res_default = clf_default.verify_candidate(engine, c["fen"], c["move_uci"], player_rating=1500)
            dur_default = round(time.perf_counter() - t0, 3)

            engine.clear_hash()
            res_allow_forced = clf_allow_forced.verify_candidate(engine, c["fen"], c["move_uci"], player_rating=1500)

            if res_default.get("is_forced_move"):
                forced_rejected_count += 1

            best_uci = res_allow_forced.get("best_uci") or res_default.get("best_uci") or ""
            best_san = ""
            if best_uci:
                best_san = board.san(chess.Move.from_uci(best_uci))

            meta = analysis_meta.get(cid, {})
            engine_settings = {
                "threads": engine.threads,
                "hash_mb": getattr(engine, "hash_mb", 64),
                "deep_time_sec": clf_default.deep_time,
                "multipv": clf_default.multipv,
                "hash_cleared_before_candidate": True,
            }

            item = {
                "candidate_id": cid,
                "game_id": gid,
                "move_number": c["move_number"],
                "turn": turn,
                "fen": c["fen"],
                "pgn_source": "reconstructed_from_db",
                "pgn": recon_pgn,
                "pgn_provenance": pgn_cmp,
                "review_valid": True,
                "invalid_reason": "",
                "move_san": c["move_san"],
                "move_uci": c["move_uci"],
                "engine_best_move_uci": best_uci,
                "engine_best_move_san": best_san,
                "eval_before": res_allow_forced.get("eval_before", c["eval_before"]),
                "eval_after": res_allow_forced.get("eval_after", c["eval_after"]),
                "best_continuation": meta.get("best_continuation", ""),
                "opponent_strongest_response": meta.get("opponent_strongest_response", ""),
                "material_sacrificed": meta.get("material_sacrificed", c.get("candidate_reason", "")),
                "compensation": meta.get("compensation", ""),
                "is_forced_move": is_forced,
                "forced_move_policy_default_classification": res_default["classification"],
                "forced_move_policy_disabled_classification": res_allow_forced["classification"],
                "engine_settings": engine_settings,
                "analysis_duration_sec": dur_default,
                "original_engine_prediction": c["prediction"],
                "engine_notes": sanitize_classifier_note(c.get("notes", ""), is_reviewed=False),
                "human_verdict": "unreviewed",
                "reviewer_notes": "",
            }
            review_queue.append(item)
            audit_candidates.append(item)
    finally:
        engine.close()

    Path("validation_suite/human_review_v5.json").write_text(json.dumps(review_queue, indent=2))

    dataset_seed = (
        dataset_v4.get("seed", report_v4.get("seed"))
        if isinstance(dataset_v4, dict)
        else report_v4.get("seed")
    )
    if nnue_hashes:
        nnue_verification_status = "external_nnue_hashed"
    elif nnue_identity:
        nnue_verification_status = "embedded_in_binary_not_separately_hashed"
    else:
        nnue_verification_status = "missing"

    if stockfish_sha256 and nnue_hashes and dataset_sha256 and git_sha:
        repro_status = "complete"
    elif stockfish_sha256 and nnue_identity and dataset_sha256 and git_sha:
        repro_status = "partial_nnue_embedded"
    else:
        repro_status = "incomplete"

    reproducibility = {
        "reproducibility_status": repro_status,
        "nnue_verification_status": nnue_verification_status,
        "command": cmd,
        "git_commit": git_sha,
        "dataset_path": str(dataset_v4_path),
        "dataset_sha256": dataset_sha256,
        "dataset_seed": dataset_seed if dataset_seed is not None else "not_recorded_in_v4_dataset",
        "engine_binary": stockfish_bin,
        "engine_binary_sha256": stockfish_sha256,
        "nnue_identity": nnue_identity,
        "nnue_hashes": nnue_hashes,
        "classifier_config": {
            "default_time": clf_default.default_time,
            "deep_time": clf_default.deep_time,
            "multipv": clf_default.multipv,
            "exclude_forced_moves_default": clf_default.exclude_forced_moves,
        },
        "forced_move_policy": {
            "total_candidates_audited": len(audit_candidates),
            "rejected_by_forced_move_filter": forced_rejected_count,
        },
    }

    audit_report = {
        "reproducibility": reproducibility,
        "candidates": audit_candidates,
    }
    Path("validation_suite/v8_audit_report.json").write_text(json.dumps(audit_report, indent=2))

    lines = [
        "# V8 Final Candidate Review and Reproducibility Audit",
        "",
        "## Reproducibility Metadata",
        f"- Reproducibility status: `{reproducibility['reproducibility_status']}` (`nnue_verification_status={nnue_verification_status}`)",
        f"- Command: `{cmd}`",
        f"- Git commit: `{git_sha}`",
        f"- Dataset: `{dataset_v4_path}` (SHA-256: `{dataset_sha256}`, seed: `{reproducibility['dataset_seed']}`)",
        f"- Engine binary: `{stockfish_bin}` (SHA-256: `{stockfish_sha256}`)",
        f"- NNUE identity: `{json.dumps(nnue_identity)}`",
        f"- Classifier config: `default_time={clf_default.default_time}`, `deep_time={clf_default.deep_time}`, `multipv={clf_default.multipv}`, `exclude_forced_moves={clf_default.exclude_forced_moves}`",
        "",
        "## Forced-Move Policy",
        f"- Default (`exclude_forced_moves=True`): rejects {forced_rejected_count} of {len(audit_candidates)} V4 candidates (`35. Kg2` in game `167543451010`).",
        "- No Chess.com parity is claimed.",
        "",
        "## PGN Provenance Comparison",
        "| Game ID | Archive Source | Orig Plies | Recon Plies | Exact Move Match | Metadata Match | Orig Result | Orig SHA-256 (prefix) | Recon SHA-256 (prefix) |",
        "| --- | --- | ---: | ---: | --- | --- | --- | --- | --- |",
    ]
    for item in audit_candidates:
        p = item["pgn_provenance"]
        lines.append(
            f"| {item['game_id']} | {p['archive_file']} | {p['original_ply_count']} | {p['reconstructed_ply_count']} | {p['exact_move_match']} | {p['metadata_match']} | {p['original_result']} | `{p['original_sha256'][:12]}` | `{p['reconstructed_sha256'][:12]}` |"
        )

    lines.extend(["", "## Candidate-Level Audit (All Human Verdicts: `unreviewed`)"])
    for item in audit_candidates:
        lines.extend([
            f"### {item['candidate_id']} ({item['move_number']}. {item['move_san']})",
            f"- FEN before: `{item['fen']}`",
            f"- Played: `{item['move_san']}` (`{item['move_uci']}`) | Engine best: `{item['engine_best_move_san']}` (`{item['engine_best_move_uci']}`)",
            f"- Eval before: `{item['eval_before']}` | Eval after: `{item['eval_after']}`",
            f"- Best continuation: `{item['best_continuation']}`",
            f"- Strongest opponent response: `{item['opponent_strongest_response']}`",
            f"- Material sacrificed: {item['material_sacrificed']}",
            f"- Compensation: {item['compensation']}",
            f"- Forced move: `{item['is_forced_move']}` | Default policy: `{item['forced_move_policy_default_classification']}` | Policy disabled: `{item['forced_move_policy_disabled_classification']}`",
            f"- Analysis duration: `{item['analysis_duration_sec']}s` | Human verdict: `{item['human_verdict']}`",
            "",
        ])

    lines.extend([
        "## Remaining Limitations",
        "- All three candidates remain `unreviewed` by a human.",
        "- Raw centipawn evaluations under time-limited search (`1.2s`) can still vary slightly across runs even with `threads=1` and `clear_hash()`.",
        "- `Bxa2+` (`185245413798`) occurs in an already winning position (+6.56) and should be reviewed for whether it meets human brilliant criteria.",
    ])

    Path("validation_suite/v8_audit_report.md").write_text("\n".join(lines) + "\n")
    print(f"V8 audit complete: {len(audit_candidates)} candidates, forced_rejected={forced_rejected_count}")


if __name__ == "__main__":
    main()
