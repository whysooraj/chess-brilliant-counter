import json
import time
from pathlib import Path
from rich.console import Console
from rich.table import Table

from src.db import Database
from src.engine import StockfishEngine
from src.classifier import BrilliantClassifier
import chess

console = Console()

def run_validation(dataset_path: str = "validation_suite/validation_dataset.json",
                   report_json_path: str = "validation_suite/validation_report.json",
                   report_md_path: str = "validation_suite/validation_report.md"):
    data_p = Path(dataset_path)
    if not data_p.exists():
        raise FileNotFoundError(f"Validation dataset not found at {dataset_path}")

    dataset = json.loads(data_p.read_text())
    console.print(f"[bold cyan]Running Independent Classification Validation on {len(dataset)} positions...[/bold cyan]")

    db = Database("data/chess_brilliants.db")
    conn = db.get_connection()
    engine = StockfishEngine(threads=4, hash_mb=1024, db_conn=conn)
    classifier = BrilliantClassifier(default_time=0.3, deep_time=1.0, multipv=2)

    # Metric Bucket 1: Strict Confirmed Brilliant (!! only)
    tp_strict = 0  # Predicted 'brilliant', Expected 'brilliant'
    fp_strict = 0  # Predicted 'brilliant', Expected 'rejected'
    fn_strict = 0  # Predicted not 'brilliant', Expected 'brilliant'
    tn_strict = 0  # Predicted 'rejected'/'borderline', Expected 'rejected'

    # Metric Bucket 2: Broad Candidates (Brilliant + Borderline)
    tp_broad = 0   # Predicted in ['brilliant', 'borderline'], Expected 'brilliant'
    fp_broad = 0   # Predicted in ['brilliant', 'borderline'], Expected 'rejected'
    fn_broad = 0   # Predicted 'rejected', Expected 'brilliant'
    tn_broad = 0   # Predicted 'rejected', Expected 'rejected'

    # Metric Bucket 3: Rejected-Move False-Positive Leakage Rate
    total_expected_rejected = 0
    fp_rejected_leaked = 0

    results = []
    misclassified = []
    start_time = time.time()

    for idx, item in enumerate(dataset):
        t0 = time.time()
        pos_id = item["id"]
        fen = item["fen"]
        move_uci = item["move_uci"]
        move_san = item["move_san"]
        expected = item["expected_classification"]
        category = item["category"]

        # Run classifier strictly blind to expected label
        res = classifier.verify_candidate(engine, fen, move_uci, player_rating=1500)
        predicted = res["classification"]
        notes = res.get("notes", "")

        # Bucket 1: Strict Brilliant
        if expected == "brilliant":
            if predicted == "brilliant":
                tp_strict += 1
            else:
                fn_strict += 1
        else:
            if predicted == "brilliant":
                fp_strict += 1
            else:
                tn_strict += 1

        # Bucket 2: Broad (Brilliant + Borderline)
        pred_is_positive = predicted in ["brilliant", "borderline"]
        if expected == "brilliant":
            if pred_is_positive:
                tp_broad += 1
            else:
                fn_broad += 1
        else:
            if pred_is_positive:
                fp_broad += 1
            else:
                tn_broad += 1

        # Bucket 3: Rejected leakage
        if expected == "rejected":
            total_expected_rejected += 1
            if pred_is_positive:
                fp_rejected_leaked += 1

        # Record misclassifications
        is_mismatch = (predicted != expected)
        if is_mismatch:
            misclassified.append({
                "id": pos_id,
                "fen": fen,
                "move_uci": move_uci,
                "move_san": move_san,
                "expected": expected,
                "predicted": predicted,
                "notes": notes,
                "eval_before": res.get("eval_before"),
                "eval_after": res.get("eval_after"),
                "acceptance_eval": res.get("acceptance_eval"),
                "source": item.get("source", ""),
                "reasoning": item.get("reasoning", "")
            })

        dt = time.time() - t0
        results.append({
            "id": pos_id,
            "category": category,
            "fen": fen,
            "move_uci": move_uci,
            "move_san": move_san,
            "expected": expected,
            "predicted": predicted,
            "runtime_s": round(dt, 3),
            "eval_before": res.get("eval_before"),
            "eval_after": res.get("eval_after"),
            "acceptance_eval": res.get("acceptance_eval"),
            "notes": notes
        })

    total_time = time.time() - start_time

    # Calculate Metrics
    # Strict
    prec_strict = tp_strict / (tp_strict + fp_strict) if (tp_strict + fp_strict) > 0 else 0.0
    rec_strict = tp_strict / (tp_strict + fn_strict) if (tp_strict + fn_strict) > 0 else 0.0
    f1_strict = (2 * prec_strict * rec_strict / (prec_strict + rec_strict)) if (prec_strict + rec_strict) > 0 else 0.0

    # Broad
    prec_broad = tp_broad / (tp_broad + fp_broad) if (tp_broad + fp_broad) > 0 else 0.0
    rec_broad = tp_broad / (tp_broad + fn_broad) if (tp_broad + fn_broad) > 0 else 0.0
    f1_broad = (2 * prec_broad * rec_broad / (prec_broad + rec_broad)) if (prec_broad + rec_broad) > 0 else 0.0

    # Rejected-move false-positive leakage rate
    leakage_rate = (fp_rejected_leaked / total_expected_rejected) if total_expected_rejected > 0 else 0.0
    overall_accuracy = (tp_strict + tn_strict) / len(dataset) if len(dataset) > 0 else 0.0

    summary = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_positions": len(dataset),
        "total_runtime_seconds": round(total_time, 2),
        "metrics_confirmed_brilliant_strict": {
            "true_positives": tp_strict,
            "false_positives": fp_strict,
            "true_negatives": tn_strict,
            "false_negatives": fn_strict,
            "precision": round(prec_strict, 4),
            "recall": round(rec_strict, 4),
            "f1_score": round(f1_strict, 4)
        },
        "metrics_candidate_broad_brilliant_plus_borderline": {
            "true_positives": tp_broad,
            "false_positives": fp_broad,
            "true_negatives": tn_broad,
            "false_negatives": fn_broad,
            "precision": round(prec_broad, 4),
            "recall": round(rec_broad, 4),
            "f1_score": round(f1_broad, 4)
        },
        "rejected_move_false_positive_leakage": {
            "total_rejected_expected": total_expected_rejected,
            "false_positives_leaked": fp_rejected_leaked,
            "leakage_rate_percentage": round(leakage_rate * 100, 2)
        },
        "overall_accuracy": round(overall_accuracy, 4),
        "misclassified_count": len(misclassified),
        "misclassified_positions": misclassified,
        "all_results": results
    }

    Path(report_json_path).write_text(json.dumps(summary, indent=2))
    console.print(f"[bold green]Saved JSON validation report to {report_json_path}[/bold green]")

    # Format Markdown Report
    md = f"""# Independent Classification Validation Report

**Timestamp**: {summary['timestamp']}  
**Stockfish Engine Version**: `{engine.engine_version}`  
**Dataset Size**: {len(dataset)} positions (50 Expected Brilliant, 200 Expected Non-Brilliant)  
**Total Runtime**: {total_time:.2f}s  

---

## 1. Confirmed Brilliant Metrics (Strict `!!` Classification)

Measures ability to identify authentic, sound brilliancies without noise:

| Metric | Value | Meaning |
|---|---|---|
| **True Positives (TP)** | {tp_strict} | Confirmed brilliant correctly classified as `brilliant` |
| **False Positives (FP)** | {fp_strict} | Non-brilliant move mistakenly marked `brilliant` |
| **False Negatives (FN)** | {fn_strict} | Confirmed brilliant move missed or classified borderline/rejected |
| **True Negatives (TN)** | {tn_strict} | Non-brilliant correctly rejected or marked borderline |
| **Strict Precision** | **{prec_strict * 100:.2f}%** | Percentage of `brilliant` calls that are truly brilliant |
| **Strict Recall** | **{rec_strict * 100:.2f}%** | Percentage of true brilliancies detected |
| **Strict F1 Score** | **{f1_strict:.4f}** | Harmonic mean of strict precision and recall |

---

## 2. Broad Candidate Metrics (`brilliant` + `borderline`)

Measures candidate screening coverage including near-best sacrifices and already-winning sacrifices:

| Metric | Value |
|---|---|
| **True Positives (TP)** | {tp_broad} |
| **False Positives (FP)** | {fp_broad} |
| **False Negatives (FN)** | {fn_broad} |
| **True Negatives (TN)** | {tn_broad} |
| **Broad Precision** | **{prec_broad * 100:.2f}%** |
| **Broad Recall** | **{rec_broad * 100:.2f}%** |
| **Broad F1 Score** | **{f1_broad:.4f}** |

---

## 3. Rejected-Move False-Positive Leakage Rate

Measures defense against non-sacrificial moves, free captures, already-hanging blunders, and equal trades:

| Metric | Value |
|---|---|
| **Total Non-Brilliant Moves Tested** | {total_expected_rejected} |
| **False Positives Leaked (Marked Brilliant/Borderline)** | {fp_rejected_leaked} |
| **False-Positive Leakage Rate** | **{leakage_rate * 100:.2f}%** |
| **Rejection Specificity** | **{(1.0 - leakage_rate) * 100:.2f}%** |

---

## 4. Breakdown of Misclassified Positions ({len(misclassified)})

"""
    if misclassified:
        for m in misclassified:
            md += f"""### `{m['id']}`
- **Source**: {m['source']}
- **FEN**: `{m['fen']}`
- **Move**: `{m['move_san']}` (`{m['move_uci']}`)
- **Expected**: `{m['expected']}` | **Predicted**: `{m['predicted']}`
- **Engine Eval**: Before: `{m['eval_before']}`, After: `{m['eval_after']}`, Acceptance: `{m['acceptance_eval']}`
- **Notes**: {m['notes']}
- **Reasoning**: {m['reasoning']}

---
"""
    else:
        md += "No misclassifications observed. All moves matched expected labels.\n"

    Path(report_md_path).write_text(md)
    console.print(f"[bold green]Saved Markdown validation report to {report_md_path}[/bold green]")

    console.print("\n[bold green]Validation Summary:[/bold green]")
    console.print(f"Strict Precision: {prec_strict:.4f} | Strict Recall: {rec_strict:.4f} | Strict F1: {f1_strict:.4f}")
    console.print(f"Broad Precision: {prec_broad:.4f} | Broad Recall: {rec_broad:.4f} | Broad F1: {f1_broad:.4f}")
    console.print(f"False Positive Leakage Rate on Negatives: {leakage_rate * 100:.2f}% ({fp_rejected_leaked}/{total_expected_rejected})")

    engine.close()

if __name__ == "__main__":
    run_validation()
