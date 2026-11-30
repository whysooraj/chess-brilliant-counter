import unittest
import chess
from src.see import see_move, see_square

class TestSEEComprehensive(unittest.TestCase):
    def test_winning_exchange(self):
        # White Q takes undefended Black Rook: gains 500
        b = chess.Board("4k3/8/8/8/4r3/8/8/4Q1K1 w - - 0 1")
        self.assertEqual(see_move(b, chess.Move.from_uci("e1e4")), 500)

    def test_losing_exchange(self):
        # White Q takes Black pawn defended by pawn: loses 800 (900 Q for 100 P)
        b = chess.Board("4k3/8/5p2/4p3/8/8/8/4Q1K1 w - - 0 1")
        self.assertEqual(see_move(b, chess.Move.from_uci("e1e5")), -800)

    def test_equal_exchange(self):
        # Knight takes Knight defended by pawn: 320 for 320 -> 0 net gain
        b = chess.Board("4k3/8/3p4/4n3/8/2N5/8/4K3 w - - 0 1")
        self.assertEqual(see_move(b, chess.Move.from_uci("c3e5")), 0)

    def test_pinned_attacker_cannot_capture(self):
        # King on a8, Bishop on c6, White Queen on h1.
        # Black has Knight on d7. White plays Rd4xd7.
        # Bishop on c6 is absolutely pinned to King on a8 along the long diagonal by Queen on h1.
        # It cannot capture on d7. King on a8 cannot reach d7.
        # Therefore White takes d7 for free (+320 net gain).
        b = chess.Board("k7/3n4/2b5/8/3R4/8/8/7Q w - - 0 1")
        m = chess.Move.from_uci("d4d7")
        self.assertEqual(see_move(b, m), 320)

    def test_illegal_king_recapture(self):
        # White Bishop on f7 protected by Knight on g5. Black King on e8 cannot take on f7.
        b = chess.Board("4k3/5B2/8/6N1/8/8/8/4K3 b - - 0 1")
        self.assertEqual(see_move(b, chess.Move.from_uci("e8f7")), 0)
        self.assertEqual(see_square(b, chess.F7), 0)

    def test_xray_attacker(self):
        # Two rooks battery on d-file: Rd1 and Rd2 against Black Rd8
        b = chess.Board("3r2k1/8/8/8/8/8/3R4/3R2K1 w - - 0 1")
        self.assertEqual(see_move(b, chess.Move.from_uci("d2d8")), 500)

    def test_pawn_promotion_exchange_queen(self):
        # White pawn on e7 captures Black rook on d8 promoting to Queen
        b = chess.Board("3r2k1/4P3/8/8/8/8/8/4K3 w - - 0 1")
        m = chess.Move.from_uci("e7d8q")
        self.assertEqual(see_move(b, m), 1300)

    def test_underpromotion_knight(self):
        # White pawn on e7 captures Black rook on d8 promoting to KNIGHT (underpromotion)
        b = chess.Board("3r2k1/4P3/8/8/8/8/8/4K3 w - - 0 1")
        m = chess.Move.from_uci("e7d8n")
        self.assertEqual(see_move(b, m), 720)

    def test_underpromotion_rook(self):
        # White pawn on e7 captures Black rook on d8 promoting to ROOK
        b = chess.Board("3r2k1/4P3/8/8/8/8/8/4K3 w - - 0 1")
        m = chess.Move.from_uci("e7d8r")
        self.assertEqual(see_move(b, m), 900)

    def test_en_passant_capture(self):
        # White pawn on e5, Black pawn moved f7-f5.
        # En passant capture e5xf6: Black pawn on f5 is captured.
        b = chess.Board("4k3/8/8/4Pp2/8/8/8/4K3 w - f6 0 1")
        m = chess.Move.from_uci("e5f6")
        self.assertTrue(b.is_en_passant(m))
        self.assertEqual(see_move(b, m), 100)

    def test_en_passant_defended_recapture(self):
        # White captures en passant e5xf6, but f6 is defended by Black pawn on g7.
        # Black recaptures g7xf6.
        # White gains 100 (f5 pawn), loses 100 (e5 pawn) -> net 0.
        b = chess.Board("4k3/6p1/8/4Pp2/8/8/8/4K3 w - f6 0 1")
        m = chess.Move.from_uci("e5f6")
        self.assertEqual(see_move(b, m), 0)

    def test_pawn_recapture_on_promotion_rank(self):
        # White pawn on e7 captures Black rook on d8 promoting to Queen: net gain 1300
        # Black Queen on a8 recaptures on d8 (Qa8xd8):
        # White King on g1 (no check on long diagonal).
        # White gains 500 (Rook) + 800 (promotion to Q) - 900 (lost White Queen to Black Qa8) = +400!
        b = chess.Board("q2r2k1/4P3/8/8/8/8/8/6K1 w - - 0 1")
        m = chess.Move.from_uci("e7d8q")
        self.assertEqual(see_move(b, m), 400)

if __name__ == "__main__":
    unittest.main()
