# Bitcoin Node Monitor Companion

Native Home Assistant integration for the
existing Bitcoin Node Monitor application.

The companion complements the existing application and
MQTT Discovery entities. It does not replace them.

## Requirements

- Home Assistant 2026.6 or newer
- Configured MQTT integration
- Updated monitor application (0.1.0-alpha.3 or later)
- MQTT ACL allowing the companion heartbeat topic

## Installation

1. Install or update the Bitcoin Node Monitor application.
2. Configure its restricted Bitcoin RPC connection and MQTT broker,
   then start the app. It must remain running for fresh telemetry.
3. In HACS, search for **Bitcoin Node Monitor** and download the integration.
4. Restart Home Assistant.
5. Open **Settings → Devices & services** and accept the discovered monitor,
   or select **Add integration → Bitcoin Node Monitor**.

Manual setup uses the node_id from the monitor configuration.
The default node_id is bitcoin.

Use a unique node ID for every monitor instance.

## Upgrading from v0.2.1 or earlier

v0.2.2 moves the custom integration to the unique Home Assistant
domain `ck_bitcoin_node_monitor` to avoid a core-domain conflict.
The MQTT wire protocol (including discovery topics, IDs and heartbeat)
and the HAOS application are unchanged.

1. Back up Home Assistant and note the node IDs, names, companion
   entity IDs and any automations or dashboard references.
2. Before upgrading, remove only the old custom companion config
   entries from Devices & services. Do not remove the MQTT integration
   or MQTT Discovery devices.
3. Update the integration through HACS (or reinstall it as a custom
   repository if needed). Verify that the old custom directory
   `custom_components/bitcoin_node_monitor` is no longer present;
   remove only that obsolete **custom** copy if necessary. Do not edit
   Home Assistant Core or its built-in integration files.
4. Restart Home Assistant, then add Bitcoin Node Monitor again using
   the same node IDs (or accept MQTT discovery).
5. Check the five companion diagnostics and update references to any
   changed companion entity IDs. For the native dashboard, replace the
   old resource URL with `/ck_bitcoin_node_monitor/strategy.js`, then
   reload the browser. The strategy type is unchanged.

Config entries, companion registry identities and historical entity
references may change with the domain; there is no automatic migration.
Existing MQTT Discovery entities keep their original identifiers.

## Additional diagnostics

- Monitor heartbeat connectivity
- Monitor protocol version
- Published telemetry count
- Last received heartbeat
- RPC operating status

## RPC operating states

- running: complete telemetry snapshot succeeded
- starting: explicit Bitcoin Core RPC warmup error (-28)
- error: RPC collection failed
- unavailable: monitor heartbeat expired

An unreachable remote RPC endpoint does not establish that
Bitcoin Core was intentionally stopped.

The monitor may remain reachable even when its RPC endpoint
is temporarily unavailable.

## MQTT protocol

Topic:

    bitcoin_node_monitor/NODE_ID/companion/heartbeat

QoS 1, non-retained.

Protocol version: 1.

Retained heartbeat messages do not establish live freshness.

Freshness expires after max(180, interval * 4 + 120) seconds.

## Compatibility and security

All 19 existing MQTT Discovery entities remain unchanged.

The companion is read-only and uses the existing MQTT
integration. It does not connect directly to Bitcoin RPC.

The RPC whitelist remains restricted to:

- getblockchaininfo
- getnetworkinfo
- getnettotals
- uptime

No wallet methods, lifecycle commands, additional privileged
access or Docker socket access are introduced.

Existing TLS defaults, explicit insecure transport opt-ins,
URL validation and redirect restrictions remain unchanged.

No credentials or RPC URLs are included in companion
heartbeat messages.

## Validation

Previous companion runtime validation used isolated Home Assistant and synthetic MQTT fixtures. The domain change requires fresh CI and targeted runtime/upgrade verification; live Bitcoin RPC and HAOS application validation remain separate.

The integration was accepted into the [HACS default catalog](https://github.com/hacs/default/pull/16389).
If it is not visible yet, allow the catalog to refresh.
