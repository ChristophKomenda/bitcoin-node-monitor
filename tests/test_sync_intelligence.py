
"""Synchronization intelligence regression tests."""

import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'bitcoin-node-monitor/monitor.py'

spec = importlib.util.spec_from_file_location(
    "sync_intelligence_product", SCRIPT
)
product = importlib.util.module_from_spec(spec)
spec.loader.exec_module(product)


class SynchronizationTests(unittest.TestCase):

    def observe(self, previous=None, now=1000, **changes):
        state = {
            "blocks": 100,
            "headers": 200,
            "uptime_seconds": 5000 + now - 1000,
            "chain": "main",
            "initial_download": True,
        }
        state.update(changes)

        return product.evaluate_sync_intelligence(
            state,
            previous or {},
            now,
        )

    def test_initial_observation(self):
        result, cache = self.observe()

        self.assertEqual(
            result["intelligence_observation_quality"],
            "learning",
        )
        self.assertIsNone(
            result["intelligence_block_rate"]
        )
        self.assertEqual(cache["blocks"], 100)

    def test_progress_and_backlog_recovery(self):
        _, cache = self.observe()

        result, _ = self.observe(
            cache, now=1300, blocks=150
        )

        self.assertEqual(
            result["intelligence_progress_trend"],
            "progressing",
        )
        self.assertEqual(
            result["intelligence_backlog_trend"],
            "decreasing",
        )
        self.assertEqual(
            result["intelligence_block_rate"], 600
        )
        self.assertEqual(
            result["intelligence_observation_minutes"], 5
        )

    def test_header_growth(self):
        _, cache = self.observe()

        result, _ = self.observe(
            cache, now=1060, headers=210
        )

        self.assertEqual(
            result["intelligence_backlog_trend"],
            "increasing",
        )

    def test_short_observation_has_no_rate(self):
        _, cache = self.observe()

        result, _ = self.observe(
            cache, now=1060, blocks=101
        )

        self.assertIsNone(
            result["intelligence_block_rate"]
        )

    def test_observation_gap_resets(self):
        _, cache = self.observe()

        result, _ = self.observe(
            cache, now=5000, blocks=120
        )

        self.assertEqual(
            result["intelligence_observation_quality"],
            "learning",
        )
        self.assertIsNone(
            result["intelligence_block_rate"]
        )

    def test_restart_resets(self):
        _, cache = self.observe()

        result, _ = self.observe(
            cache,
            now=1060,
            uptime_seconds=10,
        )

        self.assertEqual(
            result["intelligence_progress_trend"],
            "unknown",
        )

    def test_chain_change_resets(self):
        _, cache = self.observe()

        result, _ = self.observe(
            cache, now=1060, chain="regtest"
        )

        self.assertIsNone(
            result["intelligence_block_rate"]
        )

    def test_height_regression(self):
        _, cache = self.observe()

        result, _ = self.observe(
            cache, now=1060, blocks=99
        )

        self.assertEqual(
            result["intelligence_progress_trend"],
            "height_regression",
        )
        self.assertIsNone(
            result["intelligence_block_rate"]
        )

    def test_invalid_input(self):
        result, cache = self.observe(blocks=True)

        self.assertEqual(
            result["intelligence_observation_quality"],
            "unknown",
        )
        self.assertEqual(cache, {})

    def test_nonfinite_time(self):
        result, cache = self.observe(now=float("nan"))

        self.assertEqual(
            result["intelligence_observation_quality"],
            "unknown",
        )
        self.assertEqual(cache, {})

    def test_duplicate_timestamp(self):
        _, cache = self.observe()

        result, _ = self.observe(cache, now=1000)

        self.assertEqual(
            result["intelligence_observation_quality"],
            "learning",
        )

    def test_corrupt_cache(self):
        result, _ = self.observe(
            {"observed_at": "invalid"},
        )

        self.assertEqual(
            result["intelligence_observation_quality"],
            "learning",
        )

    def test_adaptive_learning_stall_and_recovery(self):
        _, cache = self.observe()

        for index in range(1, 4):
            result, cache = self.observe(
                cache,
                now=1000 + index * 60,
                blocks=100 + index,
            )

        self.assertEqual(
            result["intelligence_adaptive_stall"],
            "no_unusual_stall_observed",
        )

        for index in range(4, 20):
            result, cache = self.observe(
                cache,
                now=1000 + index * 60,
                blocks=103,
            )

        self.assertEqual(
            result["intelligence_adaptive_stall"],
            "unusual_stall_observed",
        )

        result, cache = self.observe(
            cache, now=2200, blocks=104
        )

        self.assertEqual(
            result["intelligence_adaptive_stall"],
            "no_unusual_stall_observed",
        )

    def test_not_applicable_outside_ibd(self):
        result, _ = self.observe(
            initial_download=False,
        )

        self.assertEqual(
            result["intelligence_adaptive_stall"],
            "not_applicable",
        )

    def test_snapshot_fields(self):
        from test_monitor import Fake
        state, cache = product.snapshot(Fake(), {}, 100, 30)

        for key in product.SYNC_INTELLIGENCE_SENSORS:
            self.assertIn(key, state)

        self.assertIn("sync_intelligence", cache)


if __name__ == "__main__":
    unittest.main()
