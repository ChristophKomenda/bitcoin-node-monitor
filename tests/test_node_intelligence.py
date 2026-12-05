
"""Product-first node intelligence regression tests."""

import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'bitcoin-node-monitor/monitor.py'

spec = importlib.util.spec_from_file_location(
    "intelligence_product", SCRIPT
)
product = importlib.util.module_from_spec(spec)
spec.loader.exec_module(product)


class IntelligenceTests(unittest.TestCase):

    def evaluate(self, **changes):
        state = {
            "blocks": 100,
            "headers": 100,
            "peers": 8,
            "initial_download": False,
            "synchronized": True,
            "sync_stalled": False,
            "low_storage": False,
        }
        state.update(changes)

        return product.evaluate_intelligence(
            state,
            local_storage=False,
        )

    def test_no_issue_observed(self):
        result = self.evaluate()
        self.assertEqual(
            result["intelligence_health"],
            "no_issue_observed",
        )

    def test_initial_sync(self):
        result = self.evaluate(
            headers=120,
            initial_download=True,
            synchronized=False,
        )

        self.assertEqual(
            result["intelligence_sync"],
            "initial_sync",
        )
        self.assertEqual(
            result["intelligence_health"],
            "syncing",
        )
        self.assertEqual(
            result["intelligence_backlog"], 20
        )

    def test_observed_stall(self):
        result = self.evaluate(
            headers=120,
            initial_download=True,
            synchronized=False,
            sync_stalled=True,
        )

        self.assertEqual(
            result["intelligence_health"],
            "attention",
        )
        self.assertEqual(
            result["intelligence_sync"],
            "observed_stall",
        )

    def test_stall_recovery(self):
        result = self.evaluate(
            headers=120,
            initial_download=True,
            synchronized=False,
            sync_stalled=False,
        )

        self.assertEqual(
            result["intelligence_health"],
            "syncing",
        )

    def test_no_peers(self):
        result = self.evaluate(peers=0)
        self.assertEqual(
            result["intelligence_health"],
            "attention",
        )

    def test_unknown_peer_count(self):
        result = self.evaluate(peers=None)
        self.assertEqual(
            result["intelligence_health"],
            "unknown",
        )

    def test_boolean_peer_count_rejected(self):
        result = self.evaluate(peers=True)
        self.assertEqual(
            result["intelligence_peers"],
            "unknown",
        )

    def test_negative_peer_count(self):
        result = self.evaluate(peers=-1)
        self.assertEqual(
            result["intelligence_peers"],
            "unknown",
        )

    def test_invalid_block_backlog(self):
        result = self.evaluate(headers=90)
        self.assertIsNone(
            result["intelligence_backlog"]
        )
        self.assertEqual(
            result["intelligence_health"],
            "unknown",
        )

    def test_local_storage_boundary(self):
        result = self.evaluate(low_storage=True)

        expected = (
            "attention"
            if False
            else "no_issue_observed"
        )

        self.assertEqual(
            result["intelligence_health"], expected
        )

    def test_missing_storage_boundary(self):
        result = self.evaluate(low_storage=None)

        expected = (
            "unknown"
            if False
            else "no_issue_observed"
        )

        self.assertEqual(
            result["intelligence_health"], expected
        )

    def test_advisory_action_available(self):
        result = self.evaluate()
        self.assertTrue(
            result["intelligence_action"]
        )

    def test_legacy_discovery_preserved(self):
        legacy = dict(product.configs("test", "homeassistant", 180))
        extended = dict(product.configs("test", "homeassistant", 180, intelligence=True))

        self.assertEqual(
            len(extended), len(legacy) + 19
        )

        for topic, config in legacy.items():
            self.assertEqual(extended[topic], config)

        self.assertEqual(
            len({
                cfg["unique_id"]
                for cfg in extended.values()
            }),
            len(extended),
        )

    def test_intelligence_availability(self):
        legacy = dict(product.configs("test", "homeassistant", 180))
        extended = dict(product.configs("test", "homeassistant", 180, intelligence=True))

        for topic in extended.keys() - legacy.keys():
            config = extended[topic]

            self.assertTrue(
                config["availability_topic"]
            )
            self.assertGreater(
                config["expire_after"], 0
            )
            self.assertEqual(
                config["entity_category"],
                "diagnostic",
            )

    def test_snapshot_includes_intelligence(self):
        from test_monitor import Fake
        state, _ = product.snapshot(Fake(), {}, 100, 30)

        self.assertEqual(
            (set(product.INTELLIGENCE_SENSORS) - set(product.HISTORY_SENSORS))
            & set(state),
            (set(product.INTELLIGENCE_SENSORS) - set(product.HISTORY_SENSORS)),
        )


if __name__ == "__main__":
    unittest.main()
