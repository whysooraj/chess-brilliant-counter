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

    def setUp(self):
        # Clear engine hash between tests to prevent transposition table state pollution
        self.engine.clear_hash()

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
        # Stockfish eval_before_cp can cross already_crushing threshold on slower CI runners
        self.assertIn(res["classification"], ("engine_verified_brilliant", "borderline_candidate"))
        self.assertTrue(res["is_material_concession"])

    def test_forced_only_legal_move_rejected(self):
        # Game 167543451010 move 35: Kg2 is the only legal move out of check (material sacrifice)
        fen = "6nr/1P3k2/8/4R3/p1P3p1/8/P4P2/3R2Kr w - - 1 35"
        res = self.classifier.verify_candidate(self.engine, fen, "g1g2", player_rating=1500)
        self.assertEqual(res["classification"], "rejected")
        self.assertTrue(res.get("is_forced_move"))
        self.assertIn("Forced only legal move", res["notes"])

    def test_forced_ordinary_move_rejected(self):
        # White king on h1 in check from Ra1+, only legal move is Kg2 (no sacrifice)
        fen = "4k3/8/8/8/8/8/5P1P/r6K w - - 0 1"
        res = self.classifier.verify_candidate(self.engine, fen, "h1g2", player_rating=1500)
        self.assertEqual(res["classification"], "rejected")
        self.assertTrue(res.get("is_forced_move"))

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
        self.assertNotEqual(res["classification"], "engine_verified_brilliant", "Already crushing positions must not yield Brilliant (!!)")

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

    def test_material_concession_en_passant(self):
        # White plays e5xf6 e.p. capturing pawn. Leaves rook on a1 safe or checks exposure.
        fen = "rnbqkbnr/ppppp1p1/8/4Pp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3"
        board = chess.Board(fen)
        move = chess.Move.from_uci("e5f6")
        self.assertTrue(board.is_en_passant(move))
        res = self.classifier.verify_candidate(self.engine, fen, "e5f6")
        # En passant pawn capture is an equal pawn trade / standard capture, not a concession
        self.assertFalse(res["is_material_concession"], "Standard en passant capture must not be flagged as concession")

    def test_material_concession_queen_capture_offering_rook(self):
        # White captures Black Queen on d8 (Qxd8+), while White rook on c1 is en prise to Black bishop on a3
        # Capturing Queen (+900) while offering Rook (+500) -> Net +400 for White -> NOT a concession
        fen = "r2qkb1r/pp3ppp/8/8/8/b7/PP3PPP/2RQK2R w Kkq - 0 12"
        board = chess.Board(fen)
        move = chess.Move.from_uci("d1d8")
        self.assertTrue(move in board.legal_moves)
        res = self.classifier.verify_candidate(self.engine, fen, "d1d8")
        self.assertFalse(res["is_material_concession"], "Queen capture offering rook must not be a material concession")

    def test_material_concession_exchange_sacrifice(self):
        # White sacrifices Rook for Knight on c6 (Rxc6): direct SEE = 320 - 500 = -180 cp
        # Genuine exchange sacrifice concession on open c-file
        fen_exc = "r1bqk2r/pp2bppp/2n1pn2/8/8/4PN2/PP2BPPP/2RQ1RK1 w kq - 0 1"
        res = self.classifier.verify_candidate(self.engine, fen_exc, "c1c6")
        self.assertTrue(res["is_material_concession"], "Rook for minor piece exchange sacrifice must be a material concession")

    def test_material_concession_promotion_underpromotion(self):
        # White promotes e7-e8=R instead of Queen, with no capture on square covered by d8 rook.
        # Direct SEE of promotion to rook on empty square guarded by enemy rook
        fen = "3r2k1/4P3/8/8/8/8/8/6K1 w - - 0 1"
        res = self.classifier.verify_candidate(self.engine, fen, "e7e8r")
        # Lands on square attacked by d8 rook without defense -> genuine sacrifice
        self.assertTrue(res["is_material_concession"], "Promoting into immediate capture is a material concession")

    def test_material_concession_multiple_pieces_en_prise(self):
        # Move leaves both Bishop and Knight attacked. Net material offered must count highest en prise piece.
        fen = "4r1k1/ppp2ppp/8/8/8/8/PPP1BPPP/1K6 w - - 0 1"
        board = chess.Board(fen)
        res = self.classifier.verify_candidate(self.engine, fen, "b2b3")
        self.assertTrue(res["is_material_concession"], "Leaving hanging bishop without capturing must flag concession")

    def test_incomplete_acceptance_search_not_brilliant(self):
        class FakeEngineIncomplete:
            def evaluate_position(self, fen, time_limit=0.4, multipv=1):
                if multipv > 1:
                    return {
                        "multipv_lines": [
                            {"best_move": "b5c6", "score_cp": 150, "mate_score": None},
                            {"best_move": "a2a3", "score_cp": 20, "mate_score": None},
                        ]
                    }
                return {"score_cp": None, "mate_score": None}

            def evaluate_specific_move(self, fen, move_uci, time_limit=0.4):
                return {
                    "player_score_cp": 150,
                    "player_mate_score": None,
                    "opp_best_move": "b7c6",
                    "pv": "b7c6",
                }

        fen = "r1bqkbnr/pppp1ppp/2n5/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 2 4"
        res = self.classifier.verify_candidate(FakeEngineIncomplete(), fen, "b5c6")
        self.assertFalse(res["search_complete"])
        self.assertEqual(res["classification"], "unverified")

    def test_structured_evidence_fields_present(self):
        fen = "r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/3P1N2/PPP2PPP/RNBQ1RK1 w kq - 0 1"
        res = self.classifier.verify_candidate(self.engine, fen, "c4f7")
        for key in (
            "classification",
            "material_concession",
            "is_best_move",
            "eval_drop_cp",
            "score_after_cp",
            "acceptance_score_cp",
            "mate_status",
            "search_complete",
            "notes",
        ):
            self.assertIn(key, res)

    def test_pgn_export_reconstructs_full_game(self):
        import io
        import chess.pgn
        from src.app import BrilliantCounterApp

        sample_pgn = (
            '[Event "Live Chess"]\n'
            '[Site "Chess.com"]\n'
            '[White "whysooraj"]\n'
            '[Black "opponent"]\n'
            '[Result "1-0"]\n\n'
            '1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. Bxf7+ Kxf7 1-0\n'
        )
        row = {
            "pgn": sample_pgn,
            "ply": 7,
            "move_uci": "c4f7",
            "move_san": "Bxf7+",
            "eval_after": 120,
            "continuation": "Kxf7",
            "date": "2026-01-01",
            "color": "white",
            "opponent_username": "opponent",
            "fen_before": "r1bqk1nr/pppp1ppp/2n5/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4",
        }
        annotated = BrilliantCounterApp._build_annotated_pgn(row, "whysooraj")
        parsed = chess.pgn.read_game(io.StringIO(annotated))
        self.assertIsNotNone(parsed)
        node = parsed
        for _ in range(7):
            node = node.variation(0)
        self.assertEqual(node.move.uci(), "c4f7")
        self.assertIn(chess.pgn.NAG_BRILLIANT_MOVE, node.nags)
        self.assertIn("Engine-verified brilliant candidate", node.comment)

        # Fallback when original PGN is unavailable
        row_no_pgn = dict(row, pgn=None)
        fallback = BrilliantCounterApp._build_annotated_pgn(row_no_pgn, "whysooraj")
        self.assertIn("Position Study (Original PGN Unavailable)", fallback)


if __name__ == "__main__":
    unittest.main()
