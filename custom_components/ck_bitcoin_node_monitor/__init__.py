"""Bitcoin Node Monitor native companion integration."""

from datetime import datetime, timezone

from homeassistant.components import mqtt
from homeassistant.core import callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_call_later

from .const import DOMAIN, CONF_DEVICE_ID, MQTT_PREFIX, PLATFORMS
from .protocol import parse_heartbeat



async def async_setup(hass, config):
    """Register native dashboard resources once."""
    from pathlib import Path
    from homeassistant.components.http import StaticPathConfig
    from .native_dashboard import async_register_commands

    await hass.http.async_register_static_paths([
        StaticPathConfig(
            f"/{DOMAIN}/strategy.js",
            str(Path(__file__).with_name("strategy.js")),
            False,
        ),
    ])

    async_register_commands(hass)
    return True


async def async_setup_entry(hass, entry):
    """Connect to the configured MQTT integration."""

    if not await mqtt.async_wait_for_mqtt_client(hass):
        raise ConfigEntryNotReady("MQTT is not ready")

    ident = entry.data[CONF_DEVICE_ID]
    base = f"{MQTT_PREFIX}/{ident}"
    signal = f"{DOMAIN}_{entry.entry_id}"

    runtime = {
        "heartbeat": None,
        "last_seen": None,
        "fresh": False,
        "timer": None,
    }

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime

    @callback
    def notify():
        async_dispatcher_send(hass, signal)

    @callback
    def expire(_now):
        runtime["timer"] = None
        runtime["fresh"] = False
        notify()

    @callback
    def cancel_timer():
        if runtime["timer"] is not None:
            runtime["timer"]()
            runtime["timer"] = None

    @callback
    def receive_heartbeat(message):
        # A retained heartbeat is not evidence of current liveness.
        if message.retain:
            return

        try:
            data = parse_heartbeat(
                message.topic,
                message.payload,
            )
        except (ValueError, TypeError):
            return

        cancel_timer()

        runtime["heartbeat"] = data
        runtime["last_seen"] = datetime.now(timezone.utc)
        runtime["fresh"] = True

        # Allow extended provider collection times and jitter.
        timeout = max(180, data["interval"] * 4 + 120)

        runtime["timer"] = async_call_later(
            hass,
            timeout,
            expire,
        )

        notify()

    subscriptions = []

    try:
        subscriptions.append(await mqtt.async_subscribe(
            hass,
            base + "/companion/heartbeat",
            receive_heartbeat,
            qos=1,
        ))



        await hass.config_entries.async_forward_entry_setups(
            entry,
            PLATFORMS,
        )

    except Exception:
        cancel_timer()
        for unsubscribe in subscriptions:
            unsubscribe()
        hass.data[DOMAIN].pop(entry.entry_id, None)
        raise

    def cleanup():
        cancel_timer()
        for unsubscribe in subscriptions:
            unsubscribe()

    runtime["cleanup"] = cleanup
    return True


async def async_unload_entry(hass, entry):
    """Remove subscriptions and timers."""

    unloaded = await hass.config_entries.async_unload_platforms(
        entry,
        PLATFORMS,
    )

    if unloaded:
        runtime = hass.data[DOMAIN].pop(entry.entry_id)
        runtime["cleanup"]()

    return unloaded
