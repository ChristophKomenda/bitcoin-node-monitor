"""Privacy-conscious diagnostics."""

from .const import DOMAIN


async def async_get_config_entry_diagnostics(hass, entry):
    runtime = hass.data[DOMAIN][entry.entry_id]
    heartbeat = runtime["heartbeat"] or {}

    return {
        "protocol": 1,
        "fresh": runtime["fresh"],
        "protocol_version": heartbeat.get("protocol_version"),
        "sensor_count": heartbeat.get("sensor_count"),
        "node_status": heartbeat.get("node_status"),
        "interval": heartbeat.get("interval"),
        "last_heartbeat": (
            runtime["last_seen"].isoformat()
            if runtime["last_seen"]
            else None
        ),
    }
