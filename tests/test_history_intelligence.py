
"""Persistent node history regression tests."""

import importlib.util
import pathlib
import sqlite3
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'bitcoin-node-monitor/monitor.py'

spec = importlib.util.spec_from_file_location(
    "history_product", SCRIPT
)
product = importlib.util.module_from_spec(spec)
spec.loader.exec_module(product)


class HistoryTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.path = (
            pathlib.Path(self.temp.name) / "history.sqlite3"
        )

        self.state = {
            "chain": "main",
            "blocks": 100,
            "peers": 8,
            "initial_download": True,
            "intelligence_health": "syncing",
        }

    def observe(
        self,
        now=1000,
        latency=100,
        identity="node",
        **changes,
    ):
        return product.record_history(
            self.path,
            identity,
            {**self.state, **changes},
            now,
            latency,
        )

    def test_disabled_defaults(self):
        result = product.history_defaults()
        self.assertEqual(
            result["intelligence_history_quality"],
            "disabled",
        )
        self.assertIsNone(
            result["intelligence_history_samples"]
        )

    def test_first_sample(self):
        result = self.observe()

        self.assertEqual(
            result["intelligence_history_samples"], 1
        )
        self.assertEqual(
            result["intelligence_history_quality"],
            "learning",
        )

    def test_persistence(self):
        self.observe()

        result = self.observe(now=1060)

        self.assertEqual(
            result["intelligence_history_samples"], 2
        )

    def test_baseline_requires_twenty_prior_samples(self):
        for index in range(20):
            result = self.observe(
                now=1000 + index * 60
            )

        self.assertEqual(
            result["intelligence_history_quality"],
            "learning",
        )

        result = self.observe(now=2200)

        self.assertEqual(
            result["intelligence_history_quality"],
            "baseline_ready",
        )
        self.assertEqual(
            result["intelligence_rpc_baseline_ms"], 100
        )

    def test_elevated_collection_duration(self):
        for index in range(20):
            self.observe(now=1000 + index * 60)

        result = self.observe(
            now=2200, latency=1000
        )

        self.assertEqual(
            result["intelligence_rpc_assessment"],
            "elevated_duration",
        )
        self.assertEqual(
            result["intelligence_rpc_baseline_ms"], 100
        )

    def test_identity_isolation(self):
        self.observe(identity="other")

        result = self.observe(identity="node")

        self.assertEqual(
            result["intelligence_history_samples"], 1
        )

    def test_chain_isolation(self):
        self.observe(chain="regtest")

        result = self.observe(chain="main")

        self.assertEqual(
            result["intelligence_history_samples"], 1
        )

    def test_ibd_baseline_isolation(self):
        for index in range(20):
            self.observe(now=1000 + index * 60)

        result = self.observe(
            now=2200,
            initial_download=False,
        )

        self.assertEqual(
            result["intelligence_rpc_assessment"],
            "learning",
        )

    def test_peer_connectivity_is_sample_based(self):
        self.observe(peers=0)

        result = self.observe(
            now=1060, peers=8
        )

        self.assertEqual(
            result["intelligence_peer_connected_pct"],
            50,
        )

    def test_recovery(self):
        self.observe(
            intelligence_health="attention"
        )

        result = self.observe(
            now=1060,
            intelligence_health="syncing",
        )

        self.assertEqual(
            result["intelligence_recoveries"], 1
        )

    def test_gap_does_not_infer_recovery(self):
        self.observe(
            intelligence_health="attention"
        )

        result = self.observe(
            now=2000,
            intelligence_health="syncing",
        )

        self.assertEqual(
            result["intelligence_recoveries"], 0
        )

    def test_duplicate_sample(self):
        self.observe()

        result = self.observe()

        self.assertEqual(
            result["intelligence_history_samples"], 1
        )

    def test_nonfinite_latency(self):
        result = self.observe(latency=float("nan"))

        self.assertEqual(
            result["intelligence_history_quality"],
            "unknown",
        )

    def test_invalid_peers(self):
        result = self.observe(peers=True)

        self.assertEqual(
            result["intelligence_history_quality"],
            "unknown",
        )

    def test_corrupt_database_isolated(self):
        self.path.write_bytes(b"not a database")

        result = self.observe()

        self.assertEqual(
            result["intelligence_history_quality"],
            "unavailable",
        )

    def test_retention(self):
        self.observe(now=1000)

        self.observe(now=1000 + 8 * 86400)

        with sqlite3.connect(self.path) as connection:
            count = connection.execute(
                "SELECT COUNT(*) FROM node_observations_v1"
            ).fetchone()[0]

        self.assertEqual(count, 1)

    def test_row_limit(self):
        for index in range(65):
            product.record_history(
                self.path,
                "node",
                self.state,
                1000 + index * 60,
                100,
                max_samples=60,
            )

        with sqlite3.connect(self.path) as connection:
            count = connection.execute(
                "SELECT COUNT(*) FROM node_observations_v1"
            ).fetchone()[0]

        self.assertEqual(count, 60)


if __name__ == "__main__":
    unittest.main()
