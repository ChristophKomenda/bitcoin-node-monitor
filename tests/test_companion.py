"""Regression tests for the native monitor companion."""

import ast
import importlib.util
import io
import json
import unittest
import urllib.error

from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components/ck_bitcoin_node_monitor"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


monitor = load(
    "companion_monitor",
    ROOT / "bitcoin-node-monitor/monitor.py",
)

protocol = load(
    "companion_protocol",
    COMPONENT / "protocol.py",
)

TOPIC = "bitcoin_node_monitor/bitcoin/companion/heartbeat"

DATA = {
    "protocol": 1,
    "device_id": "bitcoin",
    "node_status": "running",
    "sensor_count": 19,
    "interval": 60,
}


def rpc_response(error=None, result=None, ident="monitor"):
    return json.dumps({
        "id": ident,
        "error": error,
        "result": result,
    }).encode()


class CompanionTests(unittest.TestCase):

    def test_running_protocol(self):
        data = protocol.parse_heartbeat(TOPIC, json.dumps(DATA))
        self.assertEqual(data["node_status"], "running")
        self.assertEqual(data["sensor_count"], 19)

    def test_starting_protocol(self):
        data = {**DATA, "node_status": "starting", "sensor_count": 0}
        result = protocol.parse_heartbeat(TOPIC, json.dumps(data))
        self.assertEqual(result["node_status"], "starting")

    def test_error_protocol(self):
        data = {**DATA, "node_status": "error", "sensor_count": 0}
        result = protocol.parse_heartbeat(TOPIC, json.dumps(data))
        self.assertEqual(result["node_status"], "error")

    def test_remote_stopped_is_not_inferred(self):
        data = {**DATA, "node_status": "stopped", "sensor_count": 0}
        with self.assertRaises(ValueError):
            protocol.parse_heartbeat(TOPIC, json.dumps(data))

    def test_invalid_protocol(self):
        for changes in [
            {"protocol": 2},
            {"protocol": True},
            {"device_id": "wrong"},
            {"sensor_count": -1},
            {"sensor_count": True},
            {"interval": 0},
            {"node_status": "unknown"},
            {"node_status": "starting"},
        ]:
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):
                    protocol.parse_heartbeat(
                        TOPIC, json.dumps({**DATA, **changes})
                    )

    def test_non_retained_heartbeat(self):
        client = Mock()

        monitor.companion_heartbeat(
            client, "bitcoin", "running", 19, 60
        )

        args, kwargs = client.publish.call_args
        self.assertEqual(args[0], TOPIC)
        self.assertEqual(kwargs["qos"], 1)
        self.assertFalse(kwargs["retain"])
        self.assertEqual(json.loads(args[1])["sensor_count"], 19)

    def test_heartbeat_failure_isolated(self):
        client = Mock()
        client.publish.side_effect = RuntimeError("MQTT unavailable")

        monitor.companion_heartbeat(
            client, "bitcoin", "error", 0, 60
        )

    def test_valid_rpc_result(self):
        self.assertEqual(
            monitor.parse_rpc_response(rpc_response(result=42)),
            42,
        )

    def test_rpc_warmup(self):
        with self.assertRaises(monitor.RPCStarting):
            monitor.parse_rpc_response(
                rpc_response(error={"code": -28})
            )

    def test_other_rpc_error(self):
        with self.assertRaises(ValueError):
            monitor.parse_rpc_response(
                rpc_response(error={"code": -1})
            )

    def test_invalid_response_id(self):
        with self.assertRaises(ValueError):
            monitor.parse_rpc_response(
                rpc_response(error={"code": -28}, ident="wrong")
            )

    def test_oversized_response(self):
        with self.assertRaises(ValueError):
            monitor.parse_rpc_response(b"x" * 2_000_001)

    def test_http_500_warmup(self):
        rpc = monitor.RPC({
            "rpc_url": "https://localhost:8332",
            "rpc_username": "monitor",
            "rpc_password": "test",
            "allow_insecure_rpc": False,
        })

        error = urllib.error.HTTPError(
            rpc.url, 500, "Internal Server Error", {},
            io.BytesIO(rpc_response(error={"code": -28})),
        )

        with patch.object(rpc.opener, "open", side_effect=error):
            with self.assertRaises(monitor.RPCStarting):
                rpc.call("getblockchaininfo")

    def test_http_500_result_is_not_success(self):
        rpc = monitor.RPC({
            "rpc_url": "https://localhost:8332",
            "rpc_username": "monitor",
            "rpc_password": "test",
            "allow_insecure_rpc": False,
        })

        error = urllib.error.HTTPError(
            rpc.url, 500, "Internal Server Error", {},
            io.BytesIO(rpc_response(result=42)),
        )

        with patch.object(rpc.opener, "open", side_effect=error):
            with self.assertRaises(ValueError):
                rpc.call("uptime")

    def test_rpc_whitelist_unchanged(self):
        self.assertEqual(monitor.METHODS, {
            "getblockchaininfo", "getnetworkinfo",
            "getnettotals", "uptime",
        })

    def test_legacy_discovery(self):
        configs = list(
            monitor.configs("bitcoin", "homeassistant", 180)
        )
        self.assertEqual(len(configs), 19)
        self.assertEqual(
            len({cfg["unique_id"] for _, cfg in configs}), 19
        )

    def test_event_loop_callbacks(self):
        tree = ast.parse((COMPONENT / "__init__.py").read_text())

        required = {
            "notify", "expire", "cancel_timer", "receive_heartbeat"
        }

        found = set()

        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name in required:
                self.assertTrue(any(
                    isinstance(d, ast.Name) and d.id == "callback"
                    for d in node.decorator_list
                ))
                found.add(node.name)

        self.assertEqual(found, required)


if __name__ == "__main__":
    unittest.main()
