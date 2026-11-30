import unittest
import sqlite3
from pathlib import Path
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

    def test_distinct_keys_for_all_parameters(self):
        fen1 = "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3"
        fen2 = "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 2"

        # Baseline key
        base = self.engine._make_cache_key(fen1, time_limit=0.3, depth_limit=None, multipv=1)

        # 1. Changing FEN
        k_fen = self.engine._make_cache_key(fen2, time_limit=0.3, depth_limit=None, multipv=1)
        self.assertNotEqual(base, k_fen, "Different FEN must produce distinct key")

        # 2. Changing search time
        k_time = self.engine._make_cache_key(fen1, time_limit=1.0, depth_limit=None, multipv=1)
        self.assertNotEqual(base, k_time, "Different search time must produce distinct key")

        # 3. Changing depth limit
        k_depth = self.engine._make_cache_key(fen1, time_limit=None, depth_limit=18, multipv=1)
        self.assertNotEqual(base, k_depth, "Different depth limit must produce distinct key")

        # 4. Changing MultiPV
        k_mpv = self.engine._make_cache_key(fen1, time_limit=0.3, depth_limit=None, multipv=2)
        self.assertNotEqual(base, k_mpv, "Different MultiPV must produce distinct key")

        # 5. Changing Threads
        old_th = self.engine.threads
        self.engine.threads = 8
        k_th = self.engine._make_cache_key(fen1, time_limit=0.3, depth_limit=None, multipv=1)
        self.engine.threads = old_th
        self.assertNotEqual(base, k_th, "Different threads must produce distinct key")

        # 6. Changing Hash
        old_h = self.engine.hash_mb
        self.engine.hash_mb = 2048
        k_h = self.engine._make_cache_key(fen1, time_limit=0.3, depth_limit=None, multipv=1)
        self.engine.hash_mb = old_h
        self.assertNotEqual(base, k_h, "Different hash size must produce distinct key")

        # 7. Changing Engine Version
        old_v = self.engine.engine_version
        self.engine.engine_version = "Stockfish_19_DEV"
        k_v = self.engine._make_cache_key(fen1, time_limit=0.3, depth_limit=None, multipv=1)
        self.engine.engine_version = old_v
        self.assertNotEqual(base, k_v, "Different engine version must produce distinct key")

    def test_shallow_cached_search_cannot_satisfy_deeper_request(self):
        fen = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1"
        # Shallow search (0.2s)
        shallow_res = self.engine.evaluate_position(fen, time_limit=0.2, multipv=1)
        hits_before = self.engine.cache_hits

        # Request deeper search (1.0s) on identical FEN
        deep_res = self.engine.evaluate_position(fen, time_limit=1.0, multipv=1)
        hits_after = self.engine.cache_hits

        # Must NOT be a cache hit!
        self.assertEqual(hits_before, hits_after, "Deeper search must not be satisfied by shallow cached search")

    def test_streaming_hash_covers_end_of_file_and_nnue(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_bin = Path(tmpdir) / "fake_sf"
            # Write >64KB file
            tmp_bin.write_bytes(b"A" * 70000)
            v1 = StockfishEngine._compute_engine_version(str(tmp_bin))

            # 1. Modify last byte only (at offset > 65536)
            tmp_bin.write_bytes((b"A" * 69999) + b"B")
            v2 = StockfishEngine._compute_engine_version(str(tmp_bin))
            self.assertNotEqual(v1, v2, "Modifying byte after first 64KB must change engine version signature")

            # 2. Add an external NNUE file
            nnue1 = Path(tmpdir) / "net_a.nnue"
            nnue1.write_bytes(b"NNUE_A_DATA_V1")
            v3 = StockfishEngine._compute_engine_version(str(tmp_bin))
            self.assertNotEqual(v2, v3, "Adding NNUE file must change engine version signature")

            # 3. Modify an existing NNUE file in-place (same length, different byte)
            nnue1.write_bytes(b"NNUE_A_DATA_V2")
            v4 = StockfishEngine._compute_engine_version(str(tmp_bin))
            self.assertNotEqual(v3, v4, "Modifying existing NNUE file must change engine version signature")

            # 4. Multiple NNUE files
            nnue2 = Path(tmpdir) / "net_b.nnue"
            nnue2.write_bytes(b"NNUE_B_DATA")
            v5 = StockfishEngine._compute_engine_version(str(tmp_bin))
            self.assertNotEqual(v4, v5, "Adding multiple NNUE files must change engine version signature")

            # 5. File replacement / renaming preserving total directory size
            # e.g., net_a: 14 bytes, net_b: 11 bytes (total 25)
            # swap data or rename so sizes sum to 25 bytes
            nnue1.unlink()
            nnue2.unlink()
            (Path(tmpdir) / "net_c.nnue").write_bytes(b"NNUE_B_DATA") # 11 bytes
            (Path(tmpdir) / "net_d.nnue").write_bytes(b"NNUE_A_DATA_V2") # 14 bytes
            v6 = StockfishEngine._compute_engine_version(str(tmp_bin))
            self.assertNotEqual(v5, v6, "File boundary / filename changes preserving directory size must change signature")

if __name__ == "__main__":
    unittest.main()
