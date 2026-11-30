import json
import os
import re
import tempfile
import unittest
from pathlib import Path

from scripts.validation_metrics import (
    check_global_negative_separation, compute_summary, render_markdown, wilson_ci,
    NEGATIVE_CATEGORIES)

DB = "data/chess_brilliants.db"


def _pos(i):
    return {"id": f"p{i}", "fen": f"fen{i}", "move_uci": "e2e4", "move_san": "e4",
            "source": "s", "source_game_id": f"pg{i}", "category": "sac",
            "expected_classification": "brilliant"}


def _neg(i, cat, game):
    return {"id": f"n{i}", "fen": f"nfen{i}", "move_uci": "e2e4", "move_san": "e4",
            "source": "s", "source_game_id": game, "category": cat,
            "expected_classification": "rejected"}


def _dataset(n_pos=4, per_cat=3):
    ds = [_pos(i) for i in range(n_pos)]
    k = 0
    for cat in NEGATIVE_CATEGORIES:
        for _ in range(per_cat):
            ds.append(_neg(k, cat, f"g{k}"))
            k += 1
    return ds


def _meta():
    return {"version": "t", "timestamp": "t", "dataset_path": "d", "dataset_sha256": "x",
            "seed": 1, "source_db_content_sha256": "y", "engine_version": "e", "threads": 1,
            "hash_mb": 1, "deep_time": 1, "multipv": 2, "duplicates": 0,
            "replay_verified": 4, "external_verified": 0, "human_reviewed": 0,
            "positive_games": 4}


def _predict(ds, strict_fp_ids=(), missed_ids=()):
    out = {}
    for d in ds:
        if d["expected_classification"] == "brilliant":
            out[d["id"]] = "rejected" if d["id"] in missed_ids else "brilliant"
        else:
            out[d["id"]] = "brilliant" if d["id"] in strict_fp_ids else "rejected"
    return out


class TestSeparationGuards(unittest.TestCase):
    def test_clean_dataset_passes(self):
        self.assertEqual(check_global_negative_separation(_dataset()), 12)

    def test_game_reused_across_categories_rejected(self):
        ds = _dataset()
        ds[-1]["source_game_id"] = ds[4]["source_game_id"]  # different category
        with self.assertRaisesRegex(ValueError, "reused"):
            check_global_negative_separation(ds)

    def test_duplicate_negative_game_in_same_category_rejected(self):
        ds = _dataset()
        ds[5]["source_game_id"] = ds[4]["source_game_id"]
        with self.assertRaises(ValueError):
            check_global_negative_separation(ds)

    def test_duplicate_position_rejected(self):
        ds = _dataset()
        ds[6]["fen"], ds[6]["move_uci"] = ds[4]["fen"], ds[4]["move_uci"]
        with self.assertRaisesRegex(ValueError, "duplicate position"):
            check_global_negative_separation(ds)


class TestMetrics(unittest.TestCase):
    def test_confusion_matrix_from_real_function(self):
        ds = _dataset()
        s = compute_summary(ds, _predict(ds, strict_fp_ids={"n0"}, missed_ids={"p0"}))
        st = s["strict"]
        self.assertEqual((st["true_positives"], st["false_negatives"]), (3, 1))
        self.assertEqual((st["false_positives"], st["true_negatives"]), (1, 11))
        self.assertEqual(st["true_positives"] + st["false_negatives"], s["positives"])
        self.assertEqual(st["false_positives"] + st["true_negatives"], s["negatives"])

    def test_hung_piece_specificity_reflects_leak(self):
        ds = _dataset()
        hung = [d["id"] for d in ds if d["category"] == "hung_piece_blunder"][0]
        preds = _predict(ds)
        preds[hung] = "borderline"
        nb = compute_summary(ds, preds)["negative_breakdown"]["hung_piece_blunder"]
        self.assertEqual(nb["leaked_broad"], 1)
        self.assertLess(nb["broad_specificity"], 1.0)
        self.assertEqual(nb["strict_specificity"], 1.0)

    def test_predictions_must_cover_dataset(self):
        ds = _dataset()
        preds = _predict(ds)
        preds.pop("p0")
        with self.assertRaises(AssertionError):
            compute_summary(ds, preds)

    def test_wilson_bounds(self):
        lo, hi = wilson_ci(0, 50)
        self.assertEqual(lo, 0.0)
        self.assertGreater(hi, 0.0)
        self.assertEqual(wilson_ci(0, 0), (0.0, 0.0))


class TestReportConsistency(unittest.TestCase):
    def _render(self, **kw):
        ds = _dataset()
        s = compute_summary(ds, _predict(ds, **kw))
        return s, render_markdown(s, _meta())

    def test_markdown_matches_json_counts(self):
        s, md = self._render(strict_fp_ids={"n0"}, missed_ids={"p0"})
        st = s["strict"]
        tp, fp, fn, tn = (st["true_positives"], st["false_positives"],
                          st["false_negatives"], st["true_negatives"])
        self.assertIn(f"TP {tp}, FP {fp}, FN {fn}, TN {tn}", md)
        self.assertIn(f"| Specificity | {tn} / {tn + fp} |", md)
        self.assertIn(f"{s['distinct_negative_games']} of {s['negatives']} negative records", md)
        for cat, v in s["negative_breakdown"].items():
            self.assertRegex(md, rf"\| {cat} \| {v['total_tested']} \| {v['distinct_games']} \|")

    def test_report_states_false_positive_when_present(self):
        _, md = self._render(strict_fp_ids={"n0"})
        self.assertIn("1 strict false positive(s)", md)
        self.assertNotIn("0 strict false positive", md)

    def test_bayes_uses_observed_specificity(self):
        s, md = self._render(strict_fp_ids={"n0"})
        from scripts.validation_metrics import bayes_precision
        expect = bayes_precision(s["strict"]["recall"], s["strict"]["specificity"], 0.001)
        self.assertIn(f"| 0.10% | {expect * 100:.2f}% |", md)

    def test_provenance_not_overclaimed(self):
        _, md = self._render()
        self.assertIn("| 0 / 4 | not performed |", md)


@unittest.skipUnless(os.path.exists(DB), "source database not present")
class TestDeterministicBuild(unittest.TestCase):
    def test_same_seed_same_hash_and_global_separation(self):
        from scripts.build_verified_dataset_v3 import build_dataset_v3
        with tempfile.TemporaryDirectory() as d:
            a = build_dataset_v3(DB, str(Path(d) / "a.json"), seed=42)
            b = build_dataset_v3(DB, str(Path(d) / "b.json"), seed=42)
            c = build_dataset_v3(DB, str(Path(d) / "c.json"), seed=7)
            self.assertEqual(a["dataset_sha256"], b["dataset_sha256"])
            self.assertNotEqual(a["dataset_sha256"], c["dataset_sha256"])
            data = json.loads((Path(d) / "a.json").read_text())
            negs = [x for x in data if x["expected_classification"] != "brilliant"]
            self.assertEqual(len(negs), 200)
            self.assertEqual(len({x["source_game_id"] for x in negs}), 200)
            self.assertEqual(len({(x["fen"], x["move_uci"]) for x in data}), 225)


if __name__ == "__main__":
    unittest.main()
