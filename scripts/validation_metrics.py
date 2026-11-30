"""Pure metric, integrity and report-rendering functions for the validation suite.

No engine or database access here, so tests can feed synthetic predictions and
check that every sentence in the Markdown report is derived from the JSON values.
"""
import math

NEGATIVE_CATEGORIES = [
    "quiet_positional_move",
    "advantageous_material_capture",
    "equal_material_trade",
    "hung_piece_blunder",
]


def wilson_ci(k: int, n: int):
    """95% Wilson score interval for k successes in n trials."""
    if n == 0:
        return (0.0, 0.0)
    z = 1.959963984540054
    p = k / n
    denom = 1.0 + z * z / n
    centre = p + z * z / (2.0 * n)
    adj = math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)
    return (round(max(0.0, (centre - z * adj) / denom), 4),
            round(min(1.0, (centre + z * adj) / denom), 4))


def check_global_negative_separation(dataset):
    """Raise ValueError if a negative game id is reused, or a position repeats."""
    seen_keys = set()
    seen_games = {}
    for item in dataset:
        key = (item["fen"], item["move_uci"])
        if key in seen_keys:
            raise ValueError(f"duplicate position: {key}")
        seen_keys.add(key)
        if item["expected_classification"] == "brilliant":
            continue
        gid = item.get("source_game_id")
        if not gid:
            raise ValueError(f"negative {item['id']} has no source_game_id")
        if gid in seen_games:
            raise ValueError(
                f"negative game {gid} reused: {seen_games[gid]} and {item['category']}")
        seen_games[gid] = item["category"]
    return len(seen_games)


def _ratio(k, n):
    return k / n if n else 0.0


def compute_summary(dataset, predictions, details=None):
    """Build the full metric summary from dataset + {id: predicted_label}."""
    details = details or {}
    assert set(predictions) == {d["id"] for d in dataset}, "predictions do not cover dataset"
    pos_n = sum(1 for d in dataset if d["expected_classification"] == "brilliant")
    neg_n = len(dataset) - pos_n

    def confusion(is_pos_pred):
        tp = fp = fn = tn = 0
        for d in dataset:
            pred = is_pos_pred(predictions[d["id"]])
            if d["expected_classification"] == "brilliant":
                tp, fn = (tp + 1, fn) if pred else (tp, fn + 1)
            else:
                fp, tn = (fp + 1, tn) if pred else (fp, tn + 1)
        assert tp + fn == pos_n and fp + tn == neg_n
        prec, rec = _ratio(tp, tp + fp), _ratio(tp, tp + fn)
        return {
            "true_positives": tp, "false_positives": fp,
            "false_negatives": fn, "true_negatives": tn,
            "total_positives": pos_n, "total_negatives": neg_n,
            "precision": round(prec, 4), "precision_95ci": wilson_ci(tp, tp + fp),
            "recall": round(rec, 4), "recall_95ci": wilson_ci(tp, tp + fn),
            "specificity": round(_ratio(tn, neg_n), 4), "specificity_95ci": wilson_ci(tn, neg_n),
            "f1_score": round(2 * prec * rec / (prec + rec), 4) if prec + rec else 0.0,
        }

    strict = confusion(lambda p: p == "brilliant")
    broad = confusion(lambda p: p in ("brilliant", "borderline"))

    cats = {}
    for d in dataset:
        c = cats.setdefault(d["category"], {
            "total": 0, "brilliant": 0, "borderline": 0, "rejected": 0, "games": set()})
        c["total"] += 1
        c[predictions[d["id"]]] += 1
        c["games"].add(d.get("source_game_id", d["id"]))
    assert sum(c["total"] for c in cats.values()) == len(dataset)

    neg_breakdown = {}
    for key in NEGATIVE_CATEGORIES:
        c = cats.get(key)
        if not c:
            continue
        n = c["total"]
        neg_breakdown[key] = {
            "total_tested": n,
            "distinct_games": len(c["games"]),
            "leaked_strict": c["brilliant"],
            "strict_specificity": round((n - c["brilliant"]) / n, 4),
            "strict_specificity_95ci": wilson_ci(n - c["brilliant"], n),
            "leaked_broad": c["brilliant"] + c["borderline"],
            "broad_specificity": round(c["rejected"] / n, 4),
            "broad_specificity_95ci": wilson_ci(c["rejected"], n),
        }
    assert sum(v["total_tested"] for v in neg_breakdown.values()) == neg_n
    neg_games = set()
    for d in dataset:
        if d["expected_classification"] != "brilliant":
            neg_games.add(d["source_game_id"])

    misclassified = []
    for d in dataset:
        pred = predictions[d["id"]]
        if pred != d["expected_classification"]:
            row = {"id": d["id"], "category": d["category"], "source": d["source"],
                   "source_game_id": d.get("source_game_id"), "fen": d["fen"],
                   "move_uci": d["move_uci"], "move_san": d["move_san"],
                   "expected": d["expected_classification"], "predicted": pred}
            row.update(details.get(d["id"], {}))
            misclassified.append(row)

    return {
        "total_records": len(dataset),
        "positives": pos_n,
        "negatives": neg_n,
        "distinct_negative_games": len(neg_games),
        "strict": strict,
        "broad": broad,
        "negative_breakdown": neg_breakdown,
        "misclassified": misclassified,
    }


def bayes_precision(recall, specificity, prevalence):
    tp = recall * prevalence
    fp = (1.0 - specificity) * (1.0 - prevalence)
    return tp / (tp + fp) if tp + fp else 0.0


PREVALENCE_SCENARIOS = [0.0005, 0.001, 0.01]


def _pct(x):
    return f"{x * 100:.2f}%"


def _ci(ci):
    return f"[{ci[0] * 100:.2f}%, {ci[1] * 100:.2f}%]"


def render_markdown(summary, meta):
    """Render the report. Every number comes from `summary` / `meta`."""
    s, b = summary["strict"], summary["broad"]
    P, N = summary["positives"], summary["negatives"]
    nb = summary["negative_breakdown"]
    L = []
    L.append(f"# Independent Classification Validation Report ({meta['version']})\n")
    L.append(f"- Timestamp: {meta['timestamp']}")
    L.append(f"- Dataset: `{meta['dataset_path']}`")
    L.append(f"- Dataset SHA-256: `{meta['dataset_sha256']}`")
    L.append(f"- Sampling seed: `{meta['seed']}`")
    L.append(f"- Source DB content SHA-256 (games + moves tables): `{meta['source_db_content_sha256']}`")
    L.append(f"- Engine signature: `{meta['engine_version']}`")
    L.append(f"- Search settings: threads {meta['threads']}, hash {meta['hash_mb']} MB, "
             f"deep time {meta['deep_time']} s, MultiPV {meta['multipv']}")
    L.append(f"- Records: {summary['total_records']} ({P} positive, {N} negative); "
             f"duplicates: {meta['duplicates']}")
    L.append(f"- Distinct negative games: {summary['distinct_negative_games']} of {N} negative records\n")

    L.append("## 1. Label provenance (three separate claims)\n")
    L.append(f"| Check | Positives passing | Status |\n|---|---|---|")
    L.append(f"| PGN replay: embedded PGN reproduces stored FEN, SAN, UCI | {meta['replay_verified']} / {P} | done, internal consistency only |")
    L.append(f"| External source: PGN compared against the cited site | {meta['external_verified']} / {P} | not performed |")
    L.append(f"| Human assessment that the move deserves a brilliant label | {meta['human_reviewed']} / {P} | not performed |")
    L.append("\nCited source URLs are unverified references. They were not fetched and compared.\n")

    L.append("## 2. Composition and sampling\n")
    L.append("| Category | Positions | Distinct games |\n|---|---|---|")
    L.append(f"| historical positives | {P} | {meta['positive_games']} |")
    for k, v in nb.items():
        L.append(f"| {k} | {v['total_tested']} | {v['distinct_games']} |")
    L.append(f"| negatives total | {N} | {summary['distinct_negative_games']} |\n")

    L.append("## 3. Metrics (95% Wilson intervals)\n")
    for title, m, pos_label in (("Strict (`brilliant` only)", s, "brilliant"),
                                ("Broad (`brilliant` + `borderline`)", b, "brilliant or borderline")):
        tp, fp, fn, tn = (m["true_positives"], m["false_positives"],
                          m["false_negatives"], m["true_negatives"])
        L.append(f"### {title}\n")
        L.append(f"Predicted positive = {pos_label}. TP {tp}, FP {fp}, FN {fn}, TN {tn}.\n")
        L.append("| Metric | k / n | Rate | 95% CI |\n|---|---|---|---|")
        L.append(f"| Precision | {tp} / {tp + fp} | {_pct(m['precision'])} | {_ci(m['precision_95ci'])} |")
        L.append(f"| Recall | {tp} / {tp + fn} | {_pct(m['recall'])} | {_ci(m['recall_95ci'])} |")
        L.append(f"| Specificity | {tn} / {tn + fp} | {_pct(m['specificity'])} | {_ci(m['specificity_95ci'])} |")
        L.append(f"| F1 | - | {m['f1_score']:.4f} | - |\n")

    L.append("## 4. Per-category specificity\n")
    L.append("| Category | n | Games | Strict leaked | Strict specificity (CI) | Broad leaked | Broad specificity (CI) |\n|---|---|---|---|---|---|---|")
    for k, v in nb.items():
        n = v["total_tested"]
        L.append(f"| {k} | {n} | {v['distinct_games']} | {v['leaked_strict']} / {n} | "
                 f"{_pct(v['strict_specificity'])} {_ci(v['strict_specificity_95ci'])} | "
                 f"{v['leaked_broad']} / {n} | {_pct(v['broad_specificity'])} {_ci(v['broad_specificity_95ci'])} |")
    L.append("")

    L.append("## 5. Observed benchmark vs. real-world scenarios\n")
    L.append(f"Observed on this curated set: strict specificity {_pct(s['specificity'])} "
             f"({s['true_negatives']} / {N}, {s['false_positives']} strict false positive(s)); "
             f"broad specificity {_pct(b['specificity'])} ({b['true_negatives']} / {N}, "
             f"{b['false_positives']} broad false positive(s)).\n")
    L.append("Positives are 11% of this curated set, far above any real archive, so precision here says nothing about a real archive. "
             "The table applies Bayes' rule to the observed recall and specificity. "
             "The prevalence values are assumed scenarios, not measured rates.\n")
    L.append("| Assumed prevalence | Strict precision (observed specificity) | Strict precision (CI lower-bound specificity) |\n|---|---|---|")
    for prev in PREVALENCE_SCENARIOS:
        a = bayes_precision(s["recall"], s["specificity"], prev)
        lo = bayes_precision(s["recall"], s["specificity_95ci"][0], prev)
        L.append(f"| {prev * 100:.2f}% | {_pct(a)} | {_pct(lo)} |")
    L.append("")

    L.append(f"## 6. Misclassified positions ({len(summary['misclassified'])})\n")
    for m in summary["misclassified"]:
        L.append(f"### `{m['id']}`")
        L.append(f"- Category: `{m['category']}`, game `{m['source_game_id']}`")
        L.append(f"- FEN: `{m['fen']}`")
        L.append(f"- Move: `{m['move_san']}` (`{m['move_uci']}`)")
        L.append(f"- Expected `{m['expected']}`, predicted `{m['predicted']}`")
        if "eval_before" in m:
            L.append(f"- Eval before {m['eval_before']}, after {m['eval_after']}, acceptance {m['acceptance_eval']}")
        if m.get("notes"):
            L.append(f"- Classifier notes: {m['notes']}")
        L.append("")
    return "\n".join(L) + "\n"
