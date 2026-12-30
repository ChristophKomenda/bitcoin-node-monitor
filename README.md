# Bitcoin Node Monitor — Bitcoin Core Monitoring for Home Assistant


**Stable Home Assistant integration:** [Latest published release](https://github.com/ChristophKomenda/bitcoin-node-monitor/releases/latest). Development milestone notes below describe their respective historical versions.

The Home Assistant companion and the HAOS application have independent release lifecycles. The companion's stable release does not imply a stable HAOS application release.



**Local-first · Restricted RPC · MQTT discovery**

Experimental Home Assistant OS app for monitoring an existing Bitcoin Core node.
No bundled blockchain, wallet, mining, Docker socket or node lifecycle management.

[![CI](https://github.com/ChristophKomenda/bitcoin-node-monitor/actions/workflows/validate.yml/badge.svg)](https://github.com/ChristophKomenda/bitcoin-node-monitor/actions/workflows/validate.yml)
[![HACS & Hassfest](https://github.com/ChristophKomenda/bitcoin-node-monitor/actions/workflows/home-assistant.yml/badge.svg?branch=main)](https://github.com/ChristophKomenda/bitcoin-node-monitor/actions/workflows/home-assistant.yml)

[![Open in HACS / Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=ChristophKomenda&repository=bitcoin-node-monitor&category=integration)

**Bitcoin Node Monitor** is included in the [HACS default catalog](https://github.com/hacs/default/pull/16389). HACS installs the optional read-only companion; it requires the monitor app connected to an existing Bitcoin Core node and MQTT.

[Companion setup](#install-the-home-assistant-integration-hacs) · [Monitor app setup](#getting-started)

**Install the separate experimental HAOS monitor app:**

[![Add repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FChristophKomenda%2Fbitcoin-node-monitor)

## Install the Home Assistant integration (HACS)

The **Bitcoin Node Monitor app** collects data from your existing Bitcoin Core
node and publishes it via MQTT. The **HACS integration** is its optional,
read-only Home Assistant companion — it does not run or replace the app.

**Before you start:** Home Assistant 2026.6 or newer, a configured MQTT
integration, and the monitor app (0.1.0-alpha.3 or later) running and connected
to your node and MQTT broker. See [app setup](#getting-started).

1. In HACS, search for **Bitcoin Node Monitor** and download the integration.
2. Restart Home Assistant.
3. Open **Settings → Devices & services**, then accept the discovered monitor
   or select **Add integration → Bitcoin Node Monitor**.
4. If adding manually, enter the app's configured node ID (default: `bitcoin`).
   Check that the companion's heartbeat and telemetry diagnostics update.

[Full companion setup and requirements](docs/home-assistant-companion.md) ·
[Upgrading from v0.2.1 or earlier](docs/home-assistant-companion.md#upgrading-from-v021-or-earlier)

The integration has been accepted into the [HACS default catalog](https://github.com/hacs/default/pull/16389).
If it is not visible yet, allow the catalog to refresh.

## Remote Node Intelligence

**See. Understand. Act.**

Experimental intelligence features under development
for v0.2.0-beta.1:

- Understand node health and synchronization.
- Inspect peer connectivity and diagnostic evidence.
- Evaluate context-specific advisory recommendations.

[Explore Node Intelligence](docs/node-intelligence.md)

## Native Remote Node Intelligence dashboard

**See. Understand. Act.**

Explore synchronization, diagnostic evidence,
historical observations and advisory recommendations
through a native Home Assistant dashboard.

[Experimental dashboard setup](docs/native-dashboard.md)

<!-- ux-guided-entry -->
## Is this the right project for you?

| Your situation | Recommended path |
| --- | --- |
| Existing Bitcoin Core node and HAOS | [Set up the monitor app](#getting-started) |
| Monitor app already running | [Install the Home Assistant integration](#install-the-home-assistant-integration-hacs) |
| Need to deploy a node first | [Bitcoin Pi Node](https://github.com/ChristophKomenda/bitcoin-pi-node) |
| Working host-side MQTT publisher | Keep it unless you need this separate workflow |

**First success:** Confirm fresh block height and synchronization readings using restricted RPC credentials. This app is experimental and does not manage wallets, mining or node lifecycle.

## At a glance

| Feature | Status |
| --- | --- |
| 19 MQTT discovery entities | Implemented; unit tests |
| Bitcoin Core RPC method allowlist | Implemented in client; server restriction required |
| ARM64 / AMD64 | Build targets; CI verification pending |
| HAOS / real Bitcoin Core / MQTT runtime | Experimental; validation pending |
| Free space on remote node | Not available through the supported RPC calls |

## Getting started

1. Read the [configuration and security guide](bitcoin-node-monitor/DOCS.md).
2. Add this repository to HAOS and install the experimental app.
3. Configure dedicated, server-restricted RPC credentials and an MQTT broker.
4. Start the app and verify its logs, MQTT availability and Home Assistant entities.

Do not expose Bitcoin RPC to the internet or change a working node's RPC binding just to use this app. Keep the existing host-side [Bitcoin Pi Node](https://github.com/ChristophKomenda/bitcoin-pi-node) publisher if it already meets your needs. Use separate entity IDs to avoid mixing publishers.

## Monitoring

Block/header height, verification progress, peer counts, blockchain data size, prune height, chain, Core version, uptime, network totals, initial block download, pruning, synchronization, no peers and observed initial-sync stall duration/status.

## Development

`python3 -m unittest discover -s tests -v`

Build tests are not runtime tests. No image publishing is configured. Also available through the experimental [Home Assistant Community Apps](https://github.com/ChristophKomenda/home-assistant-apps) catalog. Live RPC and HAOS runtime validation remain pending.

MIT licensed. Independent community project; not affiliated with Bitcoin Core or Home Assistant.

<!-- github-seo:begin -->

## Frequently asked questions — quick answers

### Can Home Assistant monitor an existing Bitcoin Core node?

This experimental app queries an existing node over restricted RPC and publishes data through MQTT discovery. See the validation status and security requirements before installation.

### Does this app run its own Bitcoin node?

No. It does not bundle Bitcoin Core or a blockchain. Use an existing node and dedicated, restricted RPC credentials; never expose Bitcoin RPC to the public internet.

<!-- github-seo:end -->

<!-- github-sponsors:begin -->

## Support open-source development

[![Sponsor on GitHub](https://img.shields.io/badge/Sponsor-GitHub-ea4aaa?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/ChristophKomenda)

If you find this project useful, consider supporting its continued development, testing, documentation and maintenance.

[Become a GitHub Sponsor](https://github.com/sponsors/ChristophKomenda)

Sponsorship is voluntary and helps support sustainable,
local-first open-source development.

<!-- github-sponsors:end -->


## Native Home Assistant Companion

An optional native Home Assistant integration complements
the existing Bitcoin Node Monitor application.

- MQTT-based automatic discovery
- Monitor heartbeat and freshness diagnostics
- Versioned companion protocol
- RPC warmup detection
- Multiple monitor configuration support
- English and German translations
- HACS default catalog inclusion

All existing MQTT telemetry entities remain unchanged.
The companion is strictly read-only.

[Companion installation guide](docs/home-assistant-companion.md) · [Domain migration for existing users](docs/home-assistant-companion.md#upgrading-from-v021-or-earlier)

The companion is included in the HACS default catalog.
[Install the integration](#install-the-home-assistant-integration-hacs).
Companion runtime was validated using synthetic MQTT fixtures
in an isolated Home Assistant environment. Live Bitcoin RPC
and full HAOS app validation remain separate requirements.
