# Remote Node Intelligence

Target release: v0.2.0-beta.1

**See. Understand. Act.**

Transform existing Bitcoin Core telemetry into
understandable diagnostic observations and advisory
recommendations.

## Intelligence entities

| Entity | Purpose |
| --- | --- |
| Node Health | Overall observed diagnostic state |
| Synchronization Status | Current synchronization classification |
| Block Backlog | Known header height minus validated block height |
| Peer Health | Observed peer connectivity |
| Diagnostic Evidence | Evidence supporting the classification |
| Recommended Action | Advisory next step |

## Health states

- no_issue_observed
- syncing
- attention
- unknown

No issue observed is not a guarantee of node health.

## Security and scope

- No additional RPC methods.
- No additional runtime dependencies.
- No shared SDK required.
- Existing MQTT discovery identities preserved.
- Existing lifecycle controls unchanged.
- Existing heartbeat protocol unchanged.
- Recommendations never execute commands.
- Remote filesystem free space is not inferred.

The block backlog is not a completion-time estimate.
Observed sync stalls are not proof of a physical fault.
Adaptive baselines and historical intelligence are
future development stages.

Intelligence entities follow existing MQTT availability
and expiration behavior.

## Validation

Automated tests cover diagnostic classifications,
missing measurements, invalid counts, storage scope,
snapshot integration and legacy discovery compatibility.

Physical runtime validation remains a separate release gate.

## Synchronization Intelligence

Six additional diagnostic entities:

| Entity | Purpose |
| --- | --- |
| Observed Block Rate | Average validated blocks per hour |
| Sync Observation Duration | Continuous observation window |
| Observed Backlog Trend | Header-to-block backlog direction |
| Sync Progress Trend | Observed progress or height regression |
| Adaptive Stall Assessment | Advisory initial-sync stall heuristic |
| Sync Observation Quality | Learning, observed or unknown |

Block rate requires at least five minutes of continuous
observations. The adaptive stall assessment requires
at least three observed advancement intervals.

Observation windows reset after excessive sampling gaps,
chain changes, uptime regressions, synchronization phase
changes and height regressions.

Block height regression does not prove corruption.
Peer connectivity does not establish peer quality.
The adaptive stall heuristic does not establish root cause.

The existing fixed-threshold sync stall diagnostic
remains unchanged. The new assessment is supplementary.

No synchronization completion-time estimate is provided.
No new RPC methods, external services or dependencies.

Physical runtime validation remains pending.
