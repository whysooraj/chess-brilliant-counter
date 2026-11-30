import os
import sys
import unittest
import chess
from src.parser import is_candidate_sacrifice, parse_game
from src.engine import StockfishEngine
from src.classifier import BrilliantClassifier

class TestBrilliantCounter(unittest.TestCase):
    def setUp(self):
        self.engine = StockfishEngine(threads=2, hash_mb=256)
        self.classifier = BrilliantClassifier(default_time=1.0, deep_time=2.0)

    def tearDown(self):
        self.engine.close()

    def test_greek_gift_sacrifice(self):
        # Classic Greek Gift: Bxh7+ Kxh7 Ng5+ Kg8 Qh5 Re8 Qxf7+
        fen = "r1bq1rk1/ppp2ppp/2n1pn2/3p4/2PP4/2N1PN2/PPB2PPP/R2QK2R w KQ - 3 9"
        board = chess.Board(fen)
        move = chess.Move.from_uci("c2h7") # Bxh7+
        
        is_cand, reason = is_candidate_sacrifice(board, move)
        self.assertTrue(is_cand, f"Greek gift sacrifice should be flagged as candidate sacrifice, reason: {reason}")

    def test_hanging_piece_rejection(self):
        # A plain blunder where a player hangs a knight for nothing
        # 1. e4 e5 2. Nf3 Nc6 3. Na3 (hanging knight if Black plays Bxa3)
        # Or White blunders knight to an attacked square: 1. e4 d5 2. Nf3 dxe4 3. Ne5 Qd5 4. Ng4?
        # Let's test a simple undefended knight move into pawn attack: e4, d5, Nf3, dxe4, Nd4, e3?
        fen = "rnbqkbnr/ppp1pppp/8/8/3P4/8/PPP1PPPP/RNBQKBNR w KQkq - 0 1"
        board = chess.Board(fen)
        # Move queen to e7 (not possible for white) - let's move bishop to h6 with gxh6
        # fen where white blunders bishop:
        blunder_fen = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"
        board2 = chess.Board(blunder_fen)
        blunder_move = chess.Move.from_uci("f1a6") # Ba6? bxa6
        is_cand, _ = is_candidate_sacrifice(board2, blunder_move)
        self.assertTrue(is_cand) # It is flagged as candidate sacrifice in pass A

        # But deep verification in pass B MUST reject it as sound sacrifice
        res = self.classifier.verify_candidate(self.engine, blunder_fen, "f1a6", player_rating=1500)
        self.assertEqual(res["classification"], "rejected", f"Blundered hanging bishop must be rejected: {res}")

    def test_move_ownership(self):
        sample_game = {
            "url": "https://www.chess.com/game/live/12345",
            "rules": "chess",
            "time_control": "600",
            "white": {"rating": 1500},
            "black": {"rating": 1600},
            "pgn": """[Event "Live Chess"]
[Site "Chess.com"]
[Date "2026.01.01"]
[White "whysooraj"]
[Black "opponent"]
[Result "1-0"]
[WhiteElo "1500"]
[BlackElo "1600"]

1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. c3 Nf6 5. d4 exd4 6. cxd4 Bb4+ 7. Bd2 Bxd2+ 8. Nbxd2 d5 9. exd5 Nxd5 10. O-O O-O 1-0"""
        }
        res = parse_game(sample_game, target_username="whysooraj")
        self.assertIsNotNone(res)
        game_rec, moves = res
        self.assertEqual(game_rec["player_color"], "white")
        # Check moves played by white
        white_moves = [m for m in moves if m["is_player_move"]]
        for m in white_moves:
            self.assertEqual(m["color"], "white")

if __name__ == "__main__":
    unittest.main()
