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
