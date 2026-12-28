# Native Remote Node Intelligence dashboard

**See. Understand. Act.**

An experimental native Home Assistant dashboard strategy
for exploring existing Bitcoin monitoring entities.

## Setup

1. Install the matching native companion integration.
2. Configure the node identity and verify MQTT telemetry.
3. Restart Home Assistant after installing the integration.
4. In Settings > Dashboards > Resources, add the JavaScript
   module:

   `/ck_bitcoin_node_monitor/strategy.js`

   Advanced mode may be required to manage resources.

5. Create a separate dashboard and set its raw configuration
   to:

```yaml
strategy:
  type: custom:bitcoin-node-monitor-intelligence
```

The exact dashboard creation interface depends on the
Home Assistant version. Preserve existing dashboards.

Existing users upgrading from v0.2.1 must update the resource URL to the new path above, then reload the browser. The strategy type stays unchanged. See the [companion migration guide](home-assistant-companion.md#upgrading-from-v021-or-earlier).

## Product experience

- Multi-node overview.
- Separate views for loaded companion entries.
- Node health and synchronization assessment.
- Diagnostic evidence and advisory recommendations.
- Historical intelligence and baseline learning status.
- Native Home Assistant history graphs.
- Registry-based entity resolution.

## Boundaries

- Dashboard generation requires an administrator session.
- No dashboard or configuration is automatically saved.
- No automatic actions or lifecycle controls.
- No additional RPC calls or external frontend libraries.
- Missing, hidden and disabled entities are not fabricated.
- Ambiguous registry identities are excluded.
- Discovery is refreshed when the strategy regenerates.
- History graphs use Home Assistant Recorder data.
- SQLite observation retention is separate from Recorder.
- History disabled and learning states remain meaningful.
- Remote filesystem free space is not inferred.

## Validation

Automated tests cover entity resolution, renamed entities,
multiple nodes, missing observations, identity isolation,
native cards and JavaScript strategy registration.

Actual Home Assistant startup, WebSocket authorization,
resource loading, browser rendering and runtime validation
remain required before beta publication.
