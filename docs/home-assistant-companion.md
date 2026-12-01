# Bitcoin Node Monitor Companion

Experimental native Home Assistant integration for the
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
2. Configure its restricted Bitcoin RPC connection.
3. Add this repository as a custom integration in HACS.
4. Install the companion and restart Home Assistant.
5. Confirm the discovered monitor in Devices & services.

Manual setup uses the node_id from the monitor configuration.
The default node_id is bitcoin.

Use a unique node ID for every monitor instance.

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

Experimental release.

Unit tests, HACS validation and Hassfest validation are
provided. Native integration runtime testing, multiple
monitor instances, reload, timeout and HACS installation
remain to be validated.

Public HACS catalog inclusion is pending.
