import unittest

import chess
import chess.engine

from src.engine import StockfishEngine, EngineStateError, _PROBE_FEN


class TestHashClear(unittest.TestCase):
    def setUp(self):
        self.e = StockfishEngine(threads=1, hash_mb=64)

    def tearDown(self):
        self.e.close()

    def _dirty(self):
        # Fill the table with the probe position itself, deeper than the probe depth.
        self.e.engine.analyse(chess.Board(_PROBE_FEN), chess.engine.Limit(depth=14))

    def test_clear_succeeds_after_dirty_hash(self):
        self._dirty()
        self.e.clear_hash()  # must not raise
        self.assertEqual(self.e._probe_nodes(), self.e._probe_baseline)

    def test_dirty_hash_changes_probe(self):
        # sanity: the verification can actually detect a dirty table
        self._dirty()
        self.assertNotEqual(self.e._probe_nodes(), self.e._probe_baseline)

    def test_command_failure_is_raised_not_swallowed(self):
        def boom(_):
            raise chess.engine.EngineError("simulated")
        self.e.engine.configure = boom
        with self.assertRaises(EngineStateError):
            self.e.clear_hash()

    def test_ineffective_clear_is_detected(self):
        self._dirty()
        self.e.engine.configure = lambda _: None  # command "succeeds" but does nothing
        with self.assertRaises(EngineStateError):
            self.e.clear_hash()

    def test_multithread_engine_still_raises_on_command_failure(self):
        e = StockfishEngine(threads=2, hash_mb=64)
        try:
            self.assertIsNone(e._probe_baseline)
            e.clear_hash()
            def boom(_):
                raise chess.engine.EngineError("simulated")
            e.engine.configure = boom
            with self.assertRaises(EngineStateError):
                e.clear_hash()
        finally:
            e.close()


if __name__ == "__main__":
    unittest.main()
