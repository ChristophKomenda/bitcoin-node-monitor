"""Beta reliability and security regression tests."""

import importlib.util
import os
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(name, relative):
    spec = importlib.util.spec_from_file_location(
        name, ROOT / relative
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


product = load("hardening_product", 'bitcoin-node-monitor/monitor.py')
dashboard = load("hardening_dashboard", 'custom_components/ck_bitcoin_node_monitor/dashboard.py')


class HardeningTests(unittest.TestCase):

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = pathlib.Path(temporary.name)

        self.state = {
            "chain": "main",
            "blocks": 100,
            "headers": 200,
            "peers": 8,
            "initial_download": True,
            "uptime_seconds": 5000,
            "intelligence_health": "syncing",
        }

    def observe(self, path, now=1000):
        return product.record_history(
            path,
            "validation",
            self.state,
            now,
            100,
        )

    def test_private_database(self):
        path = self.root / "history.sqlite3"

        old_umask = os.umask(0)

        try:
            result = self.observe(path)
        finally:
            os.umask(old_umask)

        self.assertEqual(
            result["intelligence_history_quality"],
            "learning",
        )

        self.assertEqual(
            path.stat().st_mode & 0o777,
            0o600,
        )

    def test_existing_database_permissions(self):
        path = self.root / "history.sqlite3"

        self.observe(path)
        path.chmod(0o644)

        result = self.observe(path, 1060)

        self.assertEqual(
            result["intelligence_history_samples"], 2
        )

        self.assertEqual(
            path.stat().st_mode & 0o777,
            0o600,
        )

    def test_symlink_rejected(self):
        target = self.root / "protected.txt"
        target.write_text("unchanged")

        path = self.root / "history.sqlite3"
        path.symlink_to(target)

        result = self.observe(path)

        self.assertEqual(
            result["intelligence_history_quality"],
            "unavailable",
        )

        self.assertEqual(
            target.read_text(), "unchanged"
        )

    def test_hardlink_rejected(self):
        target = self.root / "protected.txt"
        target.write_text("unchanged")

        path = self.root / "history.sqlite3"
        os.link(target, path)

        result = self.observe(path)

        self.assertEqual(
            result["intelligence_history_quality"],
            "unavailable",
        )

        self.assertEqual(
            target.read_text(), "unchanged"
        )

    def test_unsafe_sidecar_rejected(self):
        target = self.root / "protected.txt"
        target.write_text("unchanged")

        path = self.root / "history.sqlite3"

        pathlib.Path(
            str(path) + "-journal"
        ).symlink_to(target)

        result = self.observe(path)

        self.assertEqual(
            result["intelligence_history_quality"],
            "unavailable",
        )

        self.assertEqual(
            target.read_text(), "unchanged"
        )

    def test_untrusted_directory_rejected(self):
        directory = self.root / "public"
        directory.mkdir()
        directory.chmod(0o777)

        result = self.observe(
            directory / "history.sqlite3"
        )

        self.assertEqual(
            result["intelligence_history_quality"],
            "unavailable",
        )

    def test_clock_regression(self):
        path = self.root / "history.sqlite3"

        self.observe(path, 1000)

        result = self.observe(path, 900)

        self.assertEqual(
            result["intelligence_history_quality"],
            "unknown",
        )

        result = self.observe(path, 1060)

        self.assertEqual(
            result["intelligence_history_samples"], 2
        )

    def test_observation_gap(self):
        _, cache = product.evaluate_sync_intelligence(
            self.state, {}, 1000
        )

        result, _ = product.evaluate_sync_intelligence(
            {
                **self.state,
                "uptime_seconds": 6000,
            },
            cache, 2000,
        )

        self.assertEqual(
            result["intelligence_observation_minutes"],
            0,
        )

        self.assertIsNone(
            result["intelligence_block_rate"]
        )

    def test_restart_detected_from_uptime(self):
        _, cache = product.evaluate_sync_intelligence(
            self.state, {}, 1000
        )

        result, _ = product.evaluate_sync_intelligence(
            {
                **self.state,
                "uptime_seconds": 5005,
            },
            cache, 1060,
        )

        self.assertEqual(
            result["intelligence_observation_minutes"],
            0,
        )

    def test_long_stall_does_not_inflate_baseline(self):
        cache = {}

        for index in range(20):
            state = {
                **self.state,
                "blocks": 100 + min(index, 3),
                "uptime_seconds": 5000 + index * 60,
            }

            result, cache = product.evaluate_sync_intelligence(
                state,
                cache,
                1000 + index * 60,
            )

        self.assertEqual(
            result["intelligence_adaptive_stall"],
            "unusual_stall_observed",
        )

        baseline = cache["advance_interval"]

        result, cache = product.evaluate_sync_intelligence(
            {
                **self.state,
                "blocks": 104,
                "uptime_seconds": 6200,
            },
            cache,
            2200,
        )

        self.assertEqual(
            cache["advance_interval"], baseline
        )

        self.assertEqual(
            result["intelligence_adaptive_stall"],
            "no_unusual_stall_observed",
        )

    def test_dashboard_markdown(self):
        result = dashboard.build_dashboard([], [])
        content = result["views"][0]["cards"][0]["content"]

        self.assertNotIn(chr(92) + "n", content)
        self.assertIn(chr(10) * 2, content)

        self.assertNotIn(
            "Intelligence Intelligence",
            content,
        )

    def test_stable_dashboard_paths(self):
        alpha = {
            "identity": "alpha",
            "entry_id": "entry-alpha",
            "title": "Alpha",
        }

        beta = {
            "identity": "beta",
            "entry_id": "entry-beta",
            "title": "Beta",
        }

        original = dashboard.build_dashboard(
            [beta], []
        )

        expanded = dashboard.build_dashboard(
            [alpha, beta], []
        )

        self.assertEqual(
            original["views"][1]["path"],
            expanded["views"][2]["path"],
        )

    def test_same_product_node_isolation(self):
        nodes = [
            {
                "identity": identity,
                "entry_id": "entry-" + identity,
                "title": identity,
            }
            for identity in ("alpha", "beta")
        ]

        entries = []

        for identity in ("alpha", "beta"):
            prefix = (
                identity
                if dashboard.LOCAL
                else "bitcoin_node_monitor_" + identity
            )

            entries.append({
                "platform": "mqtt",
                "unique_id": prefix + "_blocks",
                "entity_id": "sensor." + identity + "_height",
                "disabled_by": None,
                "hidden_by": None,
            })

        result = dashboard.build_dashboard(
            nodes, entries
        )

        for view in result["views"][1:]:
            identity = view["title"]

            references = {
                entity["entity"]
                for card in view["cards"]
                for entity in card.get("entities", [])
            }

            self.assertEqual(
                references,
                {"sensor." + identity + "_height"},
            )


if __name__ == "__main__":
    unittest.main()
