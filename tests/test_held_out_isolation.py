import json
import unittest
from pathlib import Path

PREV = Path("validation_suite/previously_used_game_ids.json")
HELD = Path("validation_suite/held_out_dataset.json")


class TestHeldOutIsolation(unittest.TestCase):
    def test_no_overlap_with_any_previous_dataset(self):
        prev = {str(g) for g in json.loads(PREV.read_text())}
        held = {str(c["game_id"]) for c in json.loads(HELD.read_text())}
        self.assertGreater(len(prev), 200)
        self.assertEqual(held & prev, set())

    def test_previous_ids_include_v1_style_ids(self):
        # V1 stored the game id only inside the record id (neg_<cat>_<n>_<gameid>)
        prev = {str(g) for g in json.loads(PREV.read_text())}
        v1 = json.loads(Path("validation_suite/validation_dataset.json").read_text())
        v1_ids = {it["id"].rsplit("_", 1)[1] for it in v1 if it["id"].startswith("neg_")}
        self.assertTrue(v1_ids <= prev)

    def test_candidates_start_unreviewed(self):
        for c in json.loads(HELD.read_text()):
            self.assertEqual(c["manual_review_status"], "unreviewed")


if __name__ == "__main__":
    unittest.main()
