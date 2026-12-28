"""Native dashboard generation regression tests."""

import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'custom_components/ck_bitcoin_node_monitor/dashboard.py'

spec = importlib.util.spec_from_file_location(
    "bitcoin_dashboard", SCRIPT
)
dashboard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dashboard)


class DashboardTests(unittest.TestCase):

    def setUp(self):
        self.nodes = [{
            "identity": "alpha",
            "entry_id": "entry-alpha",
            "title": "Alpha Node",
        }]

        self.prefix = (
            "alpha"
            if dashboard.LOCAL
            else "bitcoin_node_monitor_alpha"
        )

    def entry(
        self,
        key,
        entity_id,
        platform="mqtt",
        **extra,
    ):
        prefix = (
            self.prefix
            if platform == "mqtt"
            else "alpha_companion"
        )

        return {
            "entity_id": entity_id,
            "platform": platform,
            "unique_id": f"{prefix}_{key}",
            "disabled_by": None,
            "hidden_by": None,
            **extra,
        }

    def references(self, result):
        return {
            item["entity"]
            for view in result["views"]
            for card in view["cards"]
            for item in card.get("entities", [])
        }

    def test_empty_dashboard(self):
        result = dashboard.build_dashboard([], [])
        self.assertEqual(len(result["views"]), 1)

    def test_renamed_entity(self):
        entries = [
            self.entry("blocks", "sensor.my_renamed_height")
        ]

        result = dashboard.build_dashboard(
            self.nodes, entries
        )

        self.assertIn(
            "sensor.my_renamed_height",
            self.references(result),
        )

    def test_disabled_entity_excluded(self):
        entries = [
            self.entry(
                "blocks",
                "sensor.disabled_height",
                disabled_by="user",
            ),
        ]

        result = dashboard.build_dashboard(
            self.nodes, entries
        )

        self.assertNotIn(
            "sensor.disabled_height",
            self.references(result),
        )

    def test_hidden_entity_excluded(self):
        entries = [
            self.entry(
                "blocks",
                "sensor.hidden_height",
                hidden_by="user",
            ),
        ]

        result = dashboard.build_dashboard(
            self.nodes, entries
        )

        self.assertNotIn(
            "sensor.hidden_height",
            self.references(result),
        )

    def test_unrelated_node_excluded(self):
        entries = [{
            "entity_id": "sensor.other_node",
            "platform": "mqtt",
            "unique_id": "unrelated_blocks",
            "disabled_by": None,
            "hidden_by": None,
        }]

        result = dashboard.build_dashboard(
            self.nodes, entries
        )

        self.assertNotIn(
            "sensor.other_node",
            self.references(result),
        )

    def test_companion_identity(self):
        entries = [
            self.entry(
                "node_status",
                "sensor.alpha_status",
                dashboard.DOMAIN,
            ),
        ]

        result = dashboard.build_dashboard(
            self.nodes, entries
        )

        self.assertIn(
            "sensor.alpha_status",
            self.references(result),
        )

    def test_core_domain_registry_entries_excluded(self):
        entries = [
            self.entry("node_status", "sensor.core_status", "bitcoin_node_monitor"),
            self.entry("node_status", "sensor.custom_status", dashboard.DOMAIN),
        ]
        references = self.references(dashboard.build_dashboard(self.nodes, entries))
        self.assertNotIn("sensor.core_status", references)
        self.assertIn("sensor.custom_status", references)

    def test_local_storage_boundary(self):
        entries = [
            self.entry(
                "storage_free_gib",
                "sensor.alpha_storage",
            ),
        ]

        result = dashboard.build_dashboard(
            self.nodes, entries
        )

        self.assertEqual(
            "sensor.alpha_storage" in self.references(result),
            dashboard.LOCAL,
        )

    def test_no_invented_entity_ids(self):
        result = dashboard.build_dashboard(
            self.nodes, []
        )

        self.assertEqual(
            self.references(result),
            set(),
        )

    def test_ambiguous_identity_excluded(self):
        entries = [
            self.entry("blocks", "sensor.alpha_one"),
            self.entry("blocks", "sensor.alpha_two"),
        ]

        result = dashboard.build_dashboard(
            self.nodes, entries
        )

        self.assertEqual(
            self.references(result),
            set(),
        )

    def test_multiple_nodes(self):
        nodes = [
            *self.nodes,
            {
                "identity": "beta",
                "entry_id": "entry-beta",
                "title": "Beta Node",
            },
        ]

        result = dashboard.build_dashboard(nodes, [])

        self.assertEqual(
            len(result["views"]), 3
        )

        self.assertEqual(
            len({v["path"] for v in result["views"]}),
            3,
        )

    def test_dashboard_contains_no_control_cards(self):
        entries = [
            self.entry(
                "intelligence_action",
                "sensor.recommendation",
            ),
        ]

        result = dashboard.build_dashboard(
            self.nodes, entries
        )

        for view in result["views"]:
            for card in view["cards"]:
                self.assertIn(
                    card["type"],
                    {
                        "markdown",
                        "entities",
                        "history-graph",
                    },
                )

    def test_native_history_graph(self):
        entries = [
            self.entry(
                "verification_progress",
                "sensor.sync_progress",
            ),
        ]

        result = dashboard.build_dashboard(
            self.nodes, entries
        )

        cards = [
            card
            for view in result["views"]
            for card in view["cards"]
            if card["type"] == "history-graph"
        ]

        self.assertTrue(cards)
        self.assertEqual(cards[0]["hours_to_show"], 24)


if __name__ == "__main__":
    unittest.main()
