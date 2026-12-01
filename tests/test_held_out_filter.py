import unittest

import chess

from scripts.held_out_lib import own_color, split_moves, compare_runs

START = chess.STARTING_FEN
AFTER_E4 = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"


def rows():
    # alternating: white to move, black to move, white to move, black to move
    return [{"fen_before": START}, {"fen_before": AFTER_E4}] * 2


class TestPlayerFilter(unittest.TestCase):
    def test_user_as_white_keeps_only_white_moves(self):
        own, opp = split_moves(rows(), "whysooraj", "rival")
        self.assertEqual((len(own), opp), (2, 2))
        self.assertTrue(all(chess.Board(r["fen_before"]).turn == chess.WHITE for r in own))

    def test_user_as_black_keeps_only_black_moves(self):
        own, opp = split_moves(rows(), "rival", "WhySooraj")  # case-insensitive
        self.assertEqual((len(own), opp), (2, 2))
        self.assertTrue(all(chess.Board(r["fen_before"]).turn == chess.BLACK for r in own))

    def test_no_opponent_move_in_output(self):
        for w, b in (("whysooraj", "x"), ("x", "whysooraj")):
            own, _ = split_moves(rows(), w, b)
            color = own_color(w, b)
            self.assertTrue(all(chess.Board(r["fen_before"]).turn == color for r in own))

    def test_user_not_a_player_raises(self):
        with self.assertRaises(ValueError):
            own_color("a", "b")

    def test_user_playing_both_sides_raises(self):
        with self.assertRaises(ValueError):
            own_color("whysooraj", "whysooraj")


class TestCompareRuns(unittest.TestCase):
    def test_identical(self):
        r = {"a": {"prediction": "rejected", "eval_before": 1}}
        out = compare_runs([r, dict(r), dict(r)])
        self.assertTrue(out["all_fields_identical"])

    def test_detects_score_and_prediction_variation(self):
        r1 = {"a": {"prediction": "brilliant", "eval_before": 1}, "b": {"prediction": "rejected", "eval_before": 5}}
        r2 = {"a": {"prediction": "borderline", "eval_before": 1}, "b": {"prediction": "rejected", "eval_before": 6}}
        out = compare_runs([r1, r2])
        self.assertFalse(out["all_fields_identical"])
        self.assertEqual(out["prediction_varies"], ["a"])
        self.assertEqual(out["varying_by_field"]["eval_before"], ["b"])


if __name__ == "__main__":
    unittest.main()
