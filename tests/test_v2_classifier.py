import unittest
import chess
from src.see import static_exchange_evaluation
from src.parser import is_candidate_sacrifice
from src.classifier import BrilliantClassifier
from src.engine import StockfishEngine

class TestChessBrilliantV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = StockfishEngine(threads=2, hash_mb=256)
        cls.classifier = BrilliantClassifier(default_time=0.4, deep_time=1.2, multipv=2)

    @classmethod
    def tearDownClass(cls):
        cls.engine.close()

    def test_free_rook_capture_not_sacrifice(self):
        # A free piece capture must NEVER be marked as a sacrifice
        # Black left rook on e4 undefended. White captures Bxe4.
        fen = "r1bqk2r/pppp1ppp/2n5/8/2B1r3/5N2/PPPP1PPP/RNBQK2R w KQkq - 0 6"
        board = chess.Board(fen)
        move = chess.Move.from_uci("c4e4") # Bxe4 (free rook)
        is_cand, _ = is_candidate_sacrifice(board, move)
        self.assertFalse(is_cand, "Free rook capture was falsely flagged as a sacrifice")

    def test_defended_piece_not_sacrifice(self):
        # Standard development: knight moves to d4 defended by pawn on c3
        fen = "r1bqkb1r/pppp1ppp/2n2n2/4p3/3P4/2N2N2/PPP1PPPP/R1BQKB1R w KQkq - 2 4"
        board = chess.Board(fen)
        move = chess.Move.from_uci("d4e5") # dxe5
        is_cand, _ = is_candidate_sacrifice(board, move)
        self.assertFalse(is_cand, "Defended capture should not be a sacrifice")

    def test_queen_sacrifice_forced_mate(self):
        # Opera Game: Queen sacrifice at b8: Qb8+! (Nxb8, Rd8#)
        fen = "4kb1r/p2n1ppp/4q3/4p1B1/4P3/1Q6/PPP2PPP/2KR4 w k - 0 16"
        board = chess.Board(fen)
        move_uci = "b3b8"
        self.assertTrue(chess.Move.from_uci(move_uci) in board.legal_moves)
        res = self.classifier.verify_candidate(self.engine, fen, move_uci, player_rating=1500)
        self.assertIn(res["classification"], ["brilliant", "borderline"])
        self.assertTrue(res["is_material_concession"])

    def test_greek_gift_sacrifice(self):
        # Classical Greek gift sacrifice Bxh7+!
        fen = "r1bq1rk1/ppp2ppp/2n1pn2/3p4/2PP4/2NBPN2/PP3PPP/R1BQK2R w KQ - 0 7"
        board = chess.Board(fen)
        move = chess.Move.from_uci("d3h7") # Bxh7+
        is_cand, _ = is_candidate_sacrifice(board, move)
        self.assertTrue(is_cand, "Bxh7+ Greek gift should be identified as sacrifice candidate")

    def test_losing_sacrifice_rejected(self):
        # Hanging a queen for nothing (blunder): Qh5xf7+ with no compensation
        fen = "r1bqkbnr/pppp1ppp/2n5/4p2Q/4P3/8/PPPP1PPP/RNB1KBNR w KQkq - 2 3"
        board = chess.Board(fen)
        move_uci = "h5f7" # Kxf7, white is completely lost
        res = self.classifier.verify_candidate(self.engine, fen, move_uci, player_rating=1400)
        self.assertEqual(res["classification"], "rejected", "Losing blunder must be rejected")

    def test_already_winning_sacrifice_borderline(self):
        # White has +15.0 advantage (up Queen + Rook). White sacrifices a bishop.
        # Should be classified as borderline or rejected, not full brilliant.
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

if __name__ == "__main__":
    unittest.main()
