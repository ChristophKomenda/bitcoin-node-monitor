"""Configure Bitcoin Node Monitor devices."""

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.components.mqtt import ReceiveMessage
from homeassistant.const import CONF_NAME

from .const import DOMAIN, CONF_DEVICE_ID
from .protocol import parse_heartbeat, valid_device_id


class BitcoinNodeMonitorConfigFlow(
    config_entries.ConfigFlow,
    domain=DOMAIN,
):
    """Set up a companion for one Bitcoin monitor."""

    VERSION = 1

    def __init__(self):
        self._discovered_id = None

    async def async_step_user(self, user_input=None):
        errors = {}

        if user_input is not None:
            device_id = user_input[CONF_DEVICE_ID].strip()

            if not valid_device_id(device_id):
                errors[CONF_DEVICE_ID] = "invalid_device_id"
            else:
                await self.async_set_unique_id(device_id)
                self._abort_if_unique_id_configured()

                return self.async_create_entry(
                    title=user_input[CONF_NAME].strip() or "Bitcoin Node Monitor",
                    data={CONF_DEVICE_ID: device_id},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Required(CONF_DEVICE_ID): str,
                vol.Required(
                    CONF_NAME,
                    default="Bitcoin Node Monitor",
                ): str,
            }),
            errors=errors,
        )

    async def async_step_mqtt(
        self,
        discovery_info: ReceiveMessage,
    ):
        try:
            data = parse_heartbeat(
                discovery_info.topic,
                discovery_info.payload,
            )
        except (ValueError, TypeError):
            return self.async_abort(
                reason="invalid_discovery",
            )

        self._discovered_id = data["device_id"]

        await self.async_set_unique_id(self._discovered_id)
        self._abort_if_unique_id_configured()

        self.context["title_placeholders"] = {
            "name": f"Bitcoin Node Monitor {self._discovered_id[:8]}"
        }

        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input=None):
        if user_input is not None:
            self._abort_if_unique_id_configured()

            return self.async_create_entry(
                title=user_input[CONF_NAME].strip() or "Bitcoin Node Monitor",
                data={
                    CONF_DEVICE_ID: self._discovered_id,
                },
            )

        return self.async_show_form(
            step_id="confirm",
            data_schema=vol.Schema({
                vol.Required(
                    CONF_NAME,
                    default=f"Bitcoin Node Monitor {self._discovered_id[:8]}",
                ): str,
            }),
        )
