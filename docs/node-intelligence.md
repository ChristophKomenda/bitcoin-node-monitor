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


## Historical Intelligence

Optional SQLite-based observation history.

Set history_enabled: true in the app options.

History is disabled by default.

### Diagnostic entities

| Entity | Purpose |
| --- | --- |
| Historical Observation Quality | Disabled, learning, baseline_ready or unavailable |
| Historical Observation Count | Recorded samples during the last 24 hours |
| RPC Collection Duration | Measured collection duration in milliseconds |
| RPC Collection Baseline | Median of up to 120 prior compatible observations |
| RPC Performance Assessment | Advisory comparison with the learned baseline |
| Observed Peer Connectivity | Percentage of recorded samples with peers |
| Observed Health Recoveries | Observed attention-to-normal transitions |

The local publisher measures the four RPC command calls.
The remote monitor measures its complete snapshot collection.

These measurements are not individual RPC round-trip latency.

The baseline requires 20 prior observations and excludes
the current sample. Initial synchronization and normal
operation are evaluated separately.

Peer connectivity is sample-based and does not establish
network uptime. Missing observations are not failures.

Recoveries are inferred only between consecutive recorded
health observations no more than five minutes apart.

### Persistence boundaries

- Seven-day observation retention.
- Maximum 50,000 rows per database.
- Aggregated connectivity and recovery metrics cover 24 hours.
- Separate node identity and chain histories.
- No credentials or RPC URLs stored.
- Local database errors do not interrupt normal telemetry.
- Storage free-space history is recorded only when available.
- Disabling history stops new observations but does not erase
  the existing database.
- Row limits do not guarantee an exact database file size.

This feature does not introduce new RPC methods, external
services, automatic node actions or Python dependencies.

Synchronization ETA and historical trend visualization
remain future product features.

Production persistence, filesystem permissions, read-only
container deployment and multi-node runtime validation
remain separate release gates.
