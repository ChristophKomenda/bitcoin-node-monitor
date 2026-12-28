"""Constants for the Bitcoin Node Monitor companion."""

DOMAIN = "ck_bitcoin_node_monitor"
# Publisher wire protocol is independent of the Home Assistant domain.
MQTT_PREFIX = "bitcoin_node_monitor"
CONF_DEVICE_ID = "device_id"
PROTOCOL_VERSION = 1
PLATFORMS = ["sensor", "binary_sensor"]
