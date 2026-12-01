import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from scripts.human_review_workflow import (
    sanitize_classifier_note,
    build_pgn_for_game,
    verify_pgn_against_candidate,
    set_human_verdict,
    VALID_VERDICTS,
)


class TestHumanReviewV5(unittest.TestCase):
    def test_sanitize_removes_confirmed_from_unreviewed(self):
        raw = "Confirmed genuine sacrifice with sound continuation"
        cleaned = sanitize_classifier_note(raw, is_reviewed=False)
        self.assertNotIn("Confirmed", cleaned)
        self.assertIn("awaiting human review", cleaned)

    def test_human_review_schema_and_pgn_replay(self):
        p = Path("validation_suite/human_review_v5.json")
        self.assertTrue(p.exists(), "human_review_v5.json must exist")
        data = json.loads(p.read_text())
        self.assertEqual(len(data), 3)
        required = {
            "candidate_id", "game_id", "move_number", "turn", "fen", "pgn",
            "review_valid", "invalid_reason", "move_san", "move_uci",
            "eval_before", "eval_after", "best_continuation",
            "opponent_strongest_response", "material_sacrificed", "compensation",
            "original_engine_prediction", "engine_notes", "human_verdict", "reviewer_notes",
        }
        for item in data:
            self.assertTrue(required <= set(item.keys()))
            self.assertIn(item["human_verdict"], VALID_VERDICTS)
            self.assertIn(item["human_verdict"], VALID_VERDICTS)
            self.assertNotIn("Confirmed", item["engine_notes"])
            if item["review_valid"]:
                res = verify_pgn_against_candidate(
                    item["pgn"],
                    item["fen"],
                    item["move_uci"],
                    item["move_san"],
                    item["move_number"],
                    item["turn"],
                )
                self.assertTrue(res["verified"])
            else:
                self.assertEqual(item["pgn"], "")
                self.assertTrue(len(item["invalid_reason"]) > 0)

    def test_all_four_verdicts_and_invalid_rejected(self):
        item = {"human_verdict": "unreviewed", "reviewer_notes": ""}
        for v in VALID_VERDICTS:
            set_human_verdict(item, v, f"note for {v}")
            self.assertEqual(item["human_verdict"], v)
        with self.assertRaises(ValueError):
            set_human_verdict(item, "invalid_verdict")

    def test_missing_incomplete_illegal_and_invalid_fen(self):
        with tempfile.TemporaryDirectory() as td:
            db = str(Path(td) / "test.db")
            conn = sqlite3.connect(db)
            conn.execute("CREATE TABLE games (id TEXT, white_username TEXT, black_username TEXT, date TEXT)")
            conn.execute("CREATE TABLE moves (id TEXT, game_id TEXT, move_number INTEGER, uci TEXT, san TEXT)")
            conn.execute("INSERT INTO games VALUES ('empty_game', 'a', 'b', '2026.01.01')")
            conn.execute("INSERT INTO games VALUES ('bad_move_game', 'a', 'b', '2026.01.01')")
            conn.execute("INSERT INTO moves VALUES ('bad_move_game_0_e2e5', 'bad_move_game', 1, 'e2e5', 'e5')")
            conn.commit()
            conn.close()

            with self.assertRaisesRegex(ValueError, "Missing game"):
                build_pgn_for_game(db, "nonexistent")
            with self.assertRaisesRegex(ValueError, "No moves"):
                build_pgn_for_game(db, "empty_game")
            with self.assertRaisesRegex(ValueError, "Illegal move"):
                build_pgn_for_game(db, "bad_move_game")

        with self.assertRaisesRegex(ValueError, "Invalid expected FEN"):
            verify_pgn_against_candidate("1. e4 e5 *", "not-a-fen", "e2e4", "e4", 1, "white")

    def test_missing_duplicated_and_out_of_order_plies(self):
        with tempfile.TemporaryDirectory() as td:
            db = str(Path(td) / "test.db")
            conn = sqlite3.connect(db)
            conn.execute("CREATE TABLE games (id TEXT, white_username TEXT, black_username TEXT, date TEXT)")
            conn.execute("CREATE TABLE moves (id TEXT, game_id TEXT, move_number INTEGER, uci TEXT, san TEXT)")

            # Out-of-order insertion (ply 1 before ply 0) must still reconstruct cleanly
            conn.execute("INSERT INTO games VALUES ('ooo', 'w', 'b', '2026.01.01')")
            conn.execute("INSERT INTO moves VALUES ('ooo_1_e7e5', 'ooo', 1, 'e7e5', 'e5')")
            conn.execute("INSERT INTO moves VALUES ('ooo_0_e2e4', 'ooo', 1, 'e2e4', 'e4')")

            # Missing ply (0, 2)
            conn.execute("INSERT INTO games VALUES ('miss', 'w', 'b', '2026.01.01')")
            conn.execute("INSERT INTO moves VALUES ('miss_0_e2e4', 'miss', 1, 'e2e4', 'e4')")
            conn.execute("INSERT INTO moves VALUES ('miss_2_g1f3', 'miss', 2, 'g1f3', 'Nf3')")

            # Duplicate ply (0, 0)
            conn.execute("INSERT INTO games VALUES ('dup', 'w', 'b', '2026.01.01')")
            conn.execute("INSERT INTO moves VALUES ('dup_0_e2e4', 'dup', 1, 'e2e4', 'e4')")
            conn.execute("INSERT INTO moves VALUES ('dup_0_d2d4', 'dup', 1, 'd2d4', 'd4')")
            conn.commit()
            conn.close()

            pgn = build_pgn_for_game(db, "ooo")
            self.assertIn("1. e4 e5", pgn)
            with self.assertRaisesRegex(ValueError, "Missing/non-contiguous plies"):
                build_pgn_for_game(db, "miss")
            with self.assertRaisesRegex(ValueError, "Duplicate ply"):
                build_pgn_for_game(db, "dup")


    def test_recorded_human_verdict_for_bc3_only(self):
        data = json.loads(Path("validation_suite/human_review_v5.json").read_text())
        by_id = {c["candidate_id"]: c for c in data}
        bc3 = by_id["heldout4_013_173067152800"]
        self.assertEqual(bc3["human_verdict"], "brilliant")
        self.assertEqual(
            bc3["reviewer_notes"],
            "The bishop offer deflects Black's bishop. Capturing it allows b8=Q.",
        )
        for cid in ("heldout4_046_185245413798", "heldout4_055_167543451010"):
            self.assertEqual(by_id[cid]["human_verdict"], "unreviewed")
            self.assertEqual(by_id[cid]["reviewer_notes"], "")


if __name__ == "__main__":
    unittest.main()
