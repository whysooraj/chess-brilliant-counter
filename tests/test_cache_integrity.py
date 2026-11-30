import unittest
import sqlite3
from src.engine import StockfishEngine

class TestEngineCacheIntegrity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = sqlite3.connect(":memory:")
        cls.conn.row_factory = sqlite3.Row
        cls.conn.execute("""
            CREATE TABLE engine_analyses (
                fen TEXT PRIMARY KEY,
                depth INTEGER,
                score_cp INTEGER,
                mate_score INTEGER,
                best_move TEXT,
                pv TEXT,
                nodes INTEGER,
                nps INTEGER,
                time_ms INTEGER,
                multipv_data TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cls.engine = StockfishEngine(threads=2, hash_mb=256, db_conn=cls.conn)

    @classmethod
    def tearDownClass(cls):
        cls.engine.close()
        cls.conn.close()

    def test_cache_hits_and_misses(self):
        fen = "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3"
        # First call: miss
        res1 = self.engine.evaluate_position(fen, time_limit=0.3, multipv=2)
        self.assertEqual(self.engine.cache_misses, 1)
        self.assertEqual(self.engine.cache_hits, 0)

        # Second identical call: hit!
        res2 = self.engine.evaluate_position(fen, time_limit=0.3, multipv=2)
        self.assertEqual(self.engine.cache_hits, 1)
        self.assertEqual(res1["best_move"], res2["best_move"])
        self.assertEqual(res1["score_cp"], res2["score_cp"])

    def test_different_search_params_yield_distinct_cache_keys(self):
        fen = "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3"
        k1 = self.engine._make_cache_key(fen, time_limit=0.3, depth_limit=None, multipv=1)
        k2 = self.engine._make_cache_key(fen, time_limit=1.0, depth_limit=None, multipv=1)
        k3 = self.engine._make_cache_key(fen, time_limit=0.3, depth_limit=None, multipv=2)

        self.assertNotEqual(k1, k2, "Changing search time must produce a distinct cache key")
        self.assertNotEqual(k1, k3, "Changing MultiPV must produce a distinct cache key")

if __name__ == "__main__":
    unittest.main()
