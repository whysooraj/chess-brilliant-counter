"""Validation runner v3: engine loop only. Metrics and report text come from
scripts/validation_metrics.py so tests can check them without an engine."""
import json
import time
from pathlib import Path

from rich.console import Console

from src.db import Database
from src.engine import StockfishEngine
from src.classifier import BrilliantClassifier
from scripts.verify_dataset_integrity import check_dataset_integrity
from scripts.validation_metrics import (
    compute_summary, render_markdown, check_global_negative_separation)

console = Console()


def run_validation_v3(dataset_path="validation_suite/validation_dataset_v3.json",
                      report_json_path="validation_suite/validation_report_v3.json",
                      report_md_path="validation_suite/validation_report_v3.md"):
    integrity = check_dataset_integrity(dataset_path)
    if not integrity["is_valid"]:
        raise ValueError(f"Dataset integrity failure: {integrity}")
    dataset = json.loads(Path(dataset_path).read_text())
    check_global_negative_separation(dataset)
    build_meta = json.loads(Path(dataset_path).with_suffix(".meta.json").read_text())
    assert build_meta["dataset_sha256"] == integrity["dataset_sha256"], "dataset changed since build"

    db = Database("data/chess_brilliants.db")
    engine = StockfishEngine(threads=4, hash_mb=1024, db_conn=db.get_connection())
    classifier = BrilliantClassifier(default_time=0.3, deep_time=1.0, multipv=2)
    console.print(f"Classifying {len(dataset)} positions with {engine.engine_version}")

    predictions, details = {}, {}
    t0 = time.time()
    for item in dataset:
        res = classifier.verify_candidate(engine, item["fen"], item["move_uci"], player_rating=1500)
        predictions[item["id"]] = res["classification"]
        details[item["id"]] = {"notes": res.get("notes", ""),
                               "eval_before": res.get("eval_before"),
                               "eval_after": res.get("eval_after"),
                               "acceptance_eval": res.get("acceptance_eval")}
    runtime = round(time.time() - t0, 2)
    engine.close()

    summary = compute_summary(dataset, predictions, details)
    positives = [d for d in dataset if d["expected_classification"] == "brilliant"]
    meta = {
        "version": "Version 3",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "dataset_path": dataset_path,
        "dataset_sha256": integrity["dataset_sha256"],
        "seed": build_meta["seed"],
        "source_db_content_sha256": build_meta["source_db_content_sha256"],
        "engine_version": engine.engine_version,
        "threads": engine.threads, "hash_mb": engine.hash_mb,
        "deep_time": classifier.deep_time, "multipv": classifier.multipv,
        "duplicates": integrity["duplicate_count"],
        "replay_verified": sum(1 for d in positives if d.get("replay_verified")),
        "external_verified": sum(1 for d in positives if d.get("external_source_verified")),
        "human_reviewed": sum(1 for d in positives if d.get("human_label_review") not in (None, "not_performed")),
        "positive_games": len({d["source_game_id"] for d in positives}),
        "runtime_seconds": runtime,
    }
    Path(report_json_path).write_text(json.dumps({"meta": meta, "summary": summary}, indent=2))
    Path(report_md_path).write_text(render_markdown(summary, meta))
    console.print(f"Wrote {report_json_path} and {report_md_path}")
    return meta, summary


if __name__ == "__main__":
    run_validation_v3()
