import unittest
import chess
from src.see import see_move, see_square
from src.parser import is_candidate_sacrifice
from src.classifier import BrilliantClassifier
from src.engine import StockfishEngine

class TestChessBrilliantV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = StockfishEngine(threads=2, hash_mb=256)
        cls.classifier = BrilliantClassifier(default_time=0.3, deep_time=1.0, multipv=2)

    @classmethod
    def tearDownClass(cls):
        cls.engine.close()

    def test_free_rook_capture_not_sacrifice(self):
        fen = "r1bqk2r/pppp1ppp/2n5/8/2B1r3/5N2/PPPP1PPP/RNBQK2R w KQkq - 0 6"
        board = chess.Board(fen)
        move = chess.Move.from_uci("c4e4")
        is_cand, _ = is_candidate_sacrifice(board, move)
        self.assertFalse(is_cand, "Free rook capture was falsely flagged as a sacrifice")

    def test_defended_piece_not_sacrifice(self):
        fen = "r1bqkb1r/pppp1ppp/2n2n2/4p3/3P4/2N2N2/PPP1PPPP/R1BQKB1R w KQkq - 2 4"
        board = chess.Board(fen)
        move = chess.Move.from_uci("d4e5")
        is_cand, _ = is_candidate_sacrifice(board, move)
        self.assertFalse(is_cand, "Defended capture should not be a sacrifice")

    def test_queen_sacrifice_forced_mate(self):
        # Opera Game: Queen sacrifice at b8: Qb8+! (Nxb8, Rd8#)
        fen = "4kb1r/p2n1ppp/4q3/4p1B1/4P3/1Q6/PPP2PPP/2KR4 w k - 0 16"
        board = chess.Board(fen)
        move_uci = "b3b8"
        self.assertTrue(chess.Move.from_uci(move_uci) in board.legal_moves)
        res = self.classifier.verify_candidate(self.engine, fen, move_uci, player_rating=1500)
        self.assertEqual(res["classification"], "brilliant")
        self.assertTrue(res["is_material_concession"])

    def test_greek_gift_sacrifice(self):
        # Classical Greek gift sacrifice Bxh7+!
        fen = "r1bq1rk1/ppp2ppp/2n1pn2/3p4/2PP4/2NBPN2/PP3PPP/R1BQK2R w KQ - 0 7"
        board = chess.Board(fen)
        move = chess.Move.from_uci("d3h7")
        is_cand, _ = is_candidate_sacrifice(board, move)
        self.assertTrue(is_cand, "Bxh7+ Greek gift should be identified as sacrifice candidate")

    def test_sacrifice_accepted_refuted(self):
        # Blunder hanging Queen: Qh5xf7+ with no compensation
        fen = "r1bqkbnr/pppp1ppp/2n5/4p2Q/4P3/8/PPPP1PPP/RNB1KBNR w KQkq - 2 3"
        board = chess.Board(fen)
        move_uci = "h5f7"
        res = self.classifier.verify_candidate(self.engine, fen, move_uci, player_rating=1400)
        self.assertEqual(res["classification"], "rejected", "Losing blunder refuted by acceptance must be rejected")

    def test_already_winning_sacrifice_borderline(self):
        # White has +15.0 advantage (up Queen + Rook). White sacrifices a rook on c8.
        fen = "3r2k1/5ppp/8/8/8/8/1Q5P/2R3K1 w - - 0 1"
        board = chess.Board(fen)
        move_uci = "c1c8"
        res = self.classifier.verify_candidate(self.engine, fen, move_uci, player_rating=1500)
        self.assertNotEqual(res["classification"], "brilliant", "Already crushing positions must not yield Brilliant (!!)")

    def test_best_move_not_sacrifice_rejected(self):
        # Best move is quiet castling O-O. Not a sacrifice!
        fen = "r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/3P1N2/PPP2PPP/RNBQK2R w KQkq - 1 5"
        move_uci = "e1g1"
        res = self.classifier.verify_candidate(self.engine, fen, move_uci, player_rating=1500)
        self.assertEqual(res["classification"], "rejected", "Quiet non-sacrifice must be rejected")

    def test_already_hanging_piece_not_new_sacrifice(self):
        # White knight on a4 is ALREADY hanging to Black queen on a5.
        # White plays h2-h3 (quiet move elsewhere). Must NOT be flagged as new sacrifice!
        fen = "r1b1k2r/pppp1ppp/8/q7/N7/8/PPPP1PPP/R1BQK2R w KQkq - 0 10"
        board = chess.Board(fen)
        move = chess.Move.from_uci("h2h3")
        is_cand, reason = is_candidate_sacrifice(board, move)
        self.assertFalse(is_cand, f"Move h2h3 was falsely flagged: {reason}")

    def test_moving_already_hanging_knight_to_attacked_square(self):
        # White knight on a4 is ALREADY hanging to Black queen on a5.
        # White moves that same knight to c5 (where it is attacked by pawn b6).
        # Since Na4 was already hanging, moving it to c5 is NOT a new sacrifice!
        fen = "r1b1k2r/p1pp1ppp/1p6/q7/N7/8/PPPP1PPP/R1BQK2R w KQkq - 0 10"
        board = chess.Board(fen)
        move = chess.Move.from_uci("a4c5")
        is_cand, reason = is_candidate_sacrifice(board, move)
        self.assertFalse(is_cand, f"Moving already hanging knight was falsely flagged: {reason}")

    def test_moving_already_hanging_bishop_to_attacked_square(self):
        # White bishop on a4 is ALREADY hanging to Black queen on a5.
        # Moving bishop to c6 (attacked by pawn b7/d7) is not a new sacrifice.
        fen = "r1b1k2r/pppp1ppp/8/q7/B7/8/PPPP1PPP/R1BQK2R w KQkq - 0 10"
        board = chess.Board(fen)
        move = chess.Move.from_uci("a4c6")
        is_cand, reason = is_candidate_sacrifice(board, move)
        self.assertFalse(is_cand, f"Moving already hanging bishop was falsely flagged: {reason}")

    def test_moving_already_hanging_rook_to_attacked_square(self):
        # White rook on a4 is ALREADY hanging to Black queen on a5.
        # Moving rook to c4 (attacked by pawn d5) is not a new sacrifice.
        fen = "r1b1k2r/ppp2ppp/8/q2p4/R7/8/PPPP1PPP/R1BQK2R w KQkq - 0 10"
        board = chess.Board(fen)
        move = chess.Move.from_uci("a4c4")
        is_cand, reason = is_candidate_sacrifice(board, move)
        self.assertFalse(is_cand, f"Moving already hanging rook was falsely flagged: {reason}")

if __name__ == "__main__":
    unittest.main()
