"""Companion diagnostic sensors."""

from homeassistant.components.sensor import (
    SensorEntity,
    SensorDeviceClass,
)
from homeassistant.const import EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import DOMAIN, CONF_DEVICE_ID


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([
        CompanionSensor(entry, "protocol_version"),
        CompanionSensor(entry, "sensor_count"),
        CompanionSensor(entry, "node_status"),
        CompanionSensor(entry, "last_heartbeat"),
    ])


class CompanionSensor(SensorEntity):
    """Represent additional agent diagnostics."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry, key):
        self.entry = entry
        self.key = key
        ident = entry.data[CONF_DEVICE_ID]

        self._attr_unique_id = f"{ident}_companion_{key}"
        self._attr_translation_key = key

        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, ident)},
            name=entry.title,
            manufacturer="Bitcoin Node Monitor",
            model="Companion",
        )

        if key == "last_heartbeat":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def runtime(self):
        return self.hass.data[DOMAIN][self.entry.entry_id]

    @property
    def available(self):
        if self.key == "last_heartbeat":
            return self.runtime["last_seen"] is not None
        return self.runtime["fresh"]

    @property
    def native_value(self):
        if self.key == "last_heartbeat":
            return self.runtime["last_seen"]

        heartbeat = self.runtime["heartbeat"] or {}
        return heartbeat.get(self.key)

    async def async_added_to_hass(self):
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                f"{DOMAIN}_{self.entry.entry_id}",
                self.async_write_ha_state,
            )
        )
