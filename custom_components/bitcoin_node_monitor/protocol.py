"""Validate the Bitcoin Node Monitor companion protocol."""

import json
import re

DEVICE_ID = re.compile(r"[a-zA-Z0-9_-]{1,48}")


def valid_device_id(value):
    return (
        isinstance(value, str)
        and bool(DEVICE_ID.fullmatch(value))
    )


def parse_heartbeat(topic, payload):
    if len(payload) > 16384:
        raise ValueError("Payload too large")

    parts = topic.split("/")

    if (
        len(parts) != 4
        or parts[0] != "bitcoin_node_monitor"
        or parts[2:] != ["companion", "heartbeat"]
        or not valid_device_id(parts[1])
    ):
        raise ValueError("Invalid heartbeat topic")

    data = json.loads(payload)

    if not isinstance(data, dict):
        raise ValueError("Invalid payload")

    if type(data.get("protocol")) is not int:
        raise ValueError("Invalid protocol")

    if data["protocol"] != 1:
        raise ValueError("Unsupported protocol")

    if data.get("device_id") != parts[1]:
        raise ValueError("Device identity mismatch")

    status = data.get("node_status")
    count = data.get("sensor_count")
    interval = data.get("interval")

    if status not in ("running", "starting", "error"):
        raise ValueError("Invalid node status")

    if type(count) is not int or not 0 <= count <= 100000:
        raise ValueError("Invalid telemetry count")

    if status != "running" and count != 0:
        raise ValueError("Invalid non-running telemetry count")

    if type(interval) is not int or not 15 <= interval <= 86400:
        raise ValueError("Invalid interval")

    return {
        "device_id": parts[1],
        "protocol_version": str(data["protocol"]),
        "sensor_count": count,
        "interval": interval,
        "node_status": status,
    }
