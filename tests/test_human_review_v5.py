import json
import unittest
from pathlib import Path
from scripts.human_review_workflow import sanitize_classifier_note, VALID_VERDICTS


class TestHumanReviewV5(unittest.TestCase):
    def test_sanitize_removes_confirmed_from_unreviewed(self):
        raw = "Confirmed genuine sacrifice with sound continuation"
        cleaned = sanitize_classifier_note(raw, is_reviewed=False)
        self.assertNotIn("Confirmed", cleaned)
        self.assertIn("awaiting human review", cleaned)

    def test_human_review_schema_and_unreviewed_state(self):
        p = Path("validation_suite/human_review_v5.json")
        self.assertTrue(p.exists(), "human_review_v5.json must exist")
        data = json.loads(p.read_text())
        self.assertEqual(len(data), 3)
        required = {
            "candidate_id", "game_id", "fen", "pgn", "move_san", "move_uci",
            "eval_before", "eval_after", "best_continuation",
            "opponent_strongest_response", "material_sacrificed", "compensation",
            "original_engine_prediction", "engine_notes", "human_verdict", "reviewer_notes",
        }
        for item in data:
            self.assertTrue(required <= set(item.keys()))
            self.assertIn(item["human_verdict"], VALID_VERDICTS)
            self.assertEqual(item["human_verdict"], "unreviewed")
            self.assertNotIn("Confirmed", item["engine_notes"])
            self.assertIn("[White ", item["pgn"])


if __name__ == "__main__":
    unittest.main()
