"""Heartbeat freshness diagnostics."""

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorDeviceClass,
)
from homeassistant.const import EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import DOMAIN, CONF_DEVICE_ID


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([HeartbeatSensor(entry)])


class HeartbeatSensor(BinarySensorEntity):
    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_translation_key = "heartbeat"

    def __init__(self, entry):
        self.entry = entry
        ident = entry.data[CONF_DEVICE_ID]

        self._attr_unique_id = f"{ident}_companion_heartbeat"

        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, ident)},
            name=entry.title,
            manufacturer="Bitcoin Node Monitor",
            model="Companion",
        )

    @property
    def available(self):
        runtime = self.hass.data[DOMAIN][self.entry.entry_id]
        return runtime["last_seen"] is not None

    @property
    def is_on(self):
        return self.hass.data[DOMAIN][self.entry.entry_id]["fresh"]

    async def async_added_to_hass(self):
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                f"{DOMAIN}_{self.entry.entry_id}",
                self.async_write_ha_state,
            )
        )
