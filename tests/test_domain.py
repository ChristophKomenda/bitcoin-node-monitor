"""Guard against a Home Assistant domain conflict or MQTT identity regression."""
import ast
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
DOMAIN = "ck_bitcoin_node_monitor"
MQTT = "bitcoin_node_monitor"
COMPONENT = ROOT / "custom_components" / DOMAIN


def constant(path, name):
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == name for target in node.targets
        ):
            return ast.literal_eval(node.value)
    raise AssertionError(name)


class DomainTests(unittest.TestCase):
    def test_domain_and_folder_agree(self):
        manifest = json.loads((COMPONENT / "manifest.json").read_text())
        self.assertEqual(manifest["domain"], DOMAIN)
        self.assertEqual(constant(COMPONENT / "const.py", "DOMAIN"), DOMAIN)
        self.assertEqual(constant(COMPONENT / "dashboard.py", "DOMAIN"), DOMAIN)
        self.assertFalse((COMPONENT.parent / MQTT).exists())

    def test_wire_namespace_stays_compatible(self):
        manifest = json.loads((COMPONENT / "manifest.json").read_text())
        self.assertEqual(manifest["mqtt"], [f"{MQTT}/+/companion/heartbeat"])
        self.assertEqual(constant(COMPONENT / "const.py", "MQTT_PREFIX"), MQTT)

    def test_frontend_uses_new_domain(self):
        source = (COMPONENT / "strategy.js").read_text()
        self.assertIn(f'"{DOMAIN}/dashboard"', source)
        self.assertNotIn(f'"{MQTT}/dashboard"', source)
        self.assertIn(f"/{DOMAIN}/strategy.js", (ROOT / "docs/native-dashboard.md").read_text())
