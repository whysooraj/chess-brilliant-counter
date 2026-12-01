import json
import subprocess
import unittest
from pathlib import Path

import chess

from scripts.v8_final_audit import compare_pgns


class TestV8AuditIntegrity(unittest.TestCase):
    def test_v8_audit_report_candidates_have_best_move_and_unreviewed(self):
        rep = json.loads(Path("validation_suite/v8_audit_report.json").read_text())
        candidates = rep["candidates"]
        self.assertEqual(len(candidates), 3)
        for c in candidates:
            self.assertTrue(c["engine_best_move_uci"], f"Missing best UCI for {c['candidate_id']}")
            self.assertTrue(c["engine_best_move_san"], f"Missing best SAN for {c['candidate_id']}")
            board = chess.Board(c["fen"])
            mv = chess.Move.from_uci(c["engine_best_move_uci"])
            self.assertIn(mv, board.legal_moves)
            self.assertEqual(board.san(mv), c["engine_best_move_san"])
            self.assertEqual(c["human_verdict"], "unreviewed")
            self.assertIn("exact_move_match", c["pgn_provenance"])
            self.assertIn("metadata_match", c["pgn_provenance"])

    def test_reproducibility_metadata_complete_and_not_stale(self):
        rep = json.loads(Path("validation_suite/v8_audit_report.json").read_text())
        repro = rep["reproducibility"]
        self.assertIn(repro["reproducibility_status"], ("complete", "partial_nnue_embedded"))
        if repro["reproducibility_status"] == "complete":
            self.assertEqual(repro["nnue_verification_status"], "external_nnue_hashed")
        else:
            self.assertEqual(repro["nnue_verification_status"], "embedded_in_binary_not_separately_hashed")
        self.assertTrue(repro["engine_binary_sha256"])
        self.assertTrue(repro["nnue_identity"])
        self.assertTrue(repro["dataset_sha256"])
        recorded_sha = repro["git_commit"]
        self.assertTrue(recorded_sha)
        latest_code_sha = subprocess.check_output(
            ["git", "log", "-n", "1", "--format=%H", "--", "src/classifier.py", "scripts/v8_final_audit.py"],
            text=True,
        ).strip()
        self.assertEqual(recorded_sha, latest_code_sha, f"Stale git_commit {recorded_sha} != {latest_code_sha}")

    def test_compare_pgns_separates_move_and_metadata_equality(self):
        orig = '[Event "Live"]\n[White "A"]\n[Black "B"]\n[Result "1-0"]\n\n1. e4 e5 1-0\n'
        recon = '[Event "Chess.com"]\n[White "A"]\n[Black "B"]\n[Result "*"]\n\n1. e4 e5 *\n'
        cmp_res = compare_pgns(orig, recon)
        self.assertTrue(cmp_res["exact_move_match"])
        self.assertFalse(cmp_res["metadata_match"])
        self.assertIn("Result", cmp_res["header_diffs"])


if __name__ == "__main__":
    unittest.main()
