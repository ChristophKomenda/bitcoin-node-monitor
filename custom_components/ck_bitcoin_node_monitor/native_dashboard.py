"""Administrator-only dashboard WebSocket endpoint."""

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry

from .const import DOMAIN, CONF_DEVICE_ID
from .dashboard import build_dashboard


@websocket_api.websocket_command({
    vol.Required("type"): DOMAIN + "/dashboard",
})
@websocket_api.require_admin
@websocket_api.async_response
async def websocket_dashboard(hass, connection, msg):
    """Generate a dashboard for loaded companion entries."""
    nodes = [
        {
            "identity": entry.data[CONF_DEVICE_ID],
            "entry_id": entry.entry_id,
            "title": entry.title,
        }
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
        and CONF_DEVICE_ID in entry.data
    ]

    if not nodes:
        connection.send_error(
            msg["id"],
            "not_loaded",
            "Set up a Bitcoin companion first.",
        )
        return

    registry = entity_registry.async_get(hass)

    entries = [
        {
            "entity_id": item.entity_id,
            "unique_id": item.unique_id,
            "platform": item.platform,
            "disabled_by": item.disabled_by,
            "hidden_by": item.hidden_by,
        }
        for item in registry.entities.values()
    ]

    connection.send_result(
        msg["id"],
        build_dashboard(nodes, entries),
    )


def async_register_commands(hass):
    """Register the read-only dashboard endpoint."""
    websocket_api.async_register_command(
        hass, websocket_dashboard
    )
