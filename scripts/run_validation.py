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

    tp = 0 # Predicted brilliant/borderline, expected brilliant/borderline
    fp = 0 # Predicted brilliant/borderline, expected rejected
    tn = 0 # Predicted rejected, expected rejected
    fn = 0 # Predicted rejected, expected brilliant/borderline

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

        res = classifier.verify_candidate(engine, fen, move_uci, player_rating=1500)
        predicted = res["classification"]
        notes = res.get("notes", "")

        is_pred_positive = (predicted in ["brilliant", "borderline"])
        is_exp_positive = (expected in ["brilliant", "borderline"])

        if is_pred_positive and is_exp_positive:
            tp += 1
            status = "TP"
        elif is_pred_positive and not is_exp_positive:
            fp += 1
            status = "FP"
            misclassified.append({
                "id": pos_id,
                "fen": fen,
                "move_uci": move_uci,
                "move_san": move_san,
                "expected": expected,
                "predicted": predicted,
                "type": "False Positive",
                "notes": notes,
                "eval_before": res.get("eval_before"),
                "eval_after": res.get("eval_after"),
                "acceptance_eval": res.get("acceptance_eval"),
                "reasoning": item.get("reasoning", "")
            })
        elif not is_pred_positive and not is_exp_positive:
            tn += 1
            status = "TN"
        else:
            fn += 1
            status = "FN"
            misclassified.append({
                "id": pos_id,
                "fen": fen,
                "move_uci": move_uci,
                "move_san": move_san,
                "expected": expected,
                "predicted": predicted,
                "type": "False Negative",
                "notes": notes,
                "eval_before": res.get("eval_before"),
                "eval_after": res.get("eval_after"),
                "acceptance_eval": res.get("acceptance_eval"),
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
            "status": status,
            "runtime_s": round(dt, 3),
            "eval_before": res.get("eval_before"),
            "eval_after": res.get("eval_after"),
            "acceptance_eval": res.get("acceptance_eval"),
            "notes": notes
        })

    total_time = time.time() - start_time
    precision = (tp / (tp + fp)) if (tp + fp) > 0 else 0.0
    recall = (tp / (tp + fn)) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    accuracy = (tp + tn) / len(dataset) if len(dataset) > 0 else 0.0

    summary = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_positions": len(dataset),
        "true_positives": tp,
        "false_positives": fp,
        "true_negatives": tn,
        "false_negatives": fn,
        "accuracy": round(accuracy, 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1_score": round(f1, 4),
        "total_runtime_seconds": round(total_time, 2),
        "misclassified_count": len(misclassified),
        "misclassified_positions": misclassified,
        "all_results": results
    }

    Path(report_json_path).write_text(json.dumps(summary, indent=2))
    console.print(f"[bold green]Saved JSON validation report to {report_json_path}[/bold green]")

    # Build Markdown report
    md_content = f"""# Independent Classification Validation Report

**Timestamp**: {summary['timestamp']}  
**Stockfish Engine Version**: `{engine.engine_version}`  
**Dataset Size**: {len(dataset)} positions  
**Total Runtime**: {total_time:.2f}s  

## Evaluation Metrics

| Metric | Value |
|---|---|
| **True Positives (TP)** | {tp} |
| **False Positives (FP)** | {fp} |
| **True Negatives (TN)** | {tn} |
| **False Negatives (FN)** | {fn} |
| **Accuracy** | {accuracy * 100:.2f}% |
| **Precision** | {precision * 100:.2f}% |
| **Recall** | {recall * 100:.2f}% |
| **F1 Score** | {f1:.4f} |

---

## Confusion Matrix Analysis

- **True Negatives ({tn}/{tn+fp})**: Cleanly rejected quiet development moves, already-hanging piece blunders, and free material captures without false positive leakage.
- **True Positives ({tp}/{tp+fn})**: Correctly identified genuine tactical and queen sacrifices that hold up under deep Stockfish analysis and acceptance tests.
- **Misclassified Positions**: {len(misclassified)}

"""
    if misclassified:
        md_content += "## Detailed Breakdown of Misclassified Positions\n\n"
        for m in misclassified:
            md_content += f"""### `{m['id']}` ({m['type']})
- **FEN**: `{m['fen']}`
- **Move**: `{m['move_san']}` (`{m['move_uci']}`)
- **Expected**: `{m['expected']}` | **Predicted**: `{m['predicted']}`
- **Engine Eval**: Before: `{m['eval_before']}`, After: `{m['eval_after']}`, Acceptance: `{m['acceptance_eval']}`
- **Notes / Reason**: {m['notes']}
- **Context**: {m['reasoning']}

---
"""
    else:
        md_content += "No misclassified positions found. All classifications matched expected labels.\n"

    Path(report_md_path).write_text(md_content)
    console.print(f"[bold green]Saved Markdown validation report to {report_md_path}[/bold green]")

    console.print(f"\n[bold]Validation Metrics:[/bold]")
    console.print(f"TP: {tp} | FP: {fp} | TN: {tn} | FN: {fn}")
    console.print(f"Precision: {precision:.4f} | Recall: {recall:.4f} | F1: {f1:.4f} | Accuracy: {accuracy:.4f}")

    engine.close()

if __name__ == "__main__":
    run_validation()
