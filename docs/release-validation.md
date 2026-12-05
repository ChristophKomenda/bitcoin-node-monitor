# Beta release validation

## Reliability and security

- Private SQLite database permissions (0600).
- Trusted history directory required.
- Unsafe links and sidecars rejected.
- Database errors isolated from normal telemetry.
- Out-of-order history timestamps rejected.
- Observation continuity evaluated using elapsed time and uptime.
- Observation gaps reset synchronization assessment.
- Long stalls excluded from adaptive baseline learning.
- Stable dashboard paths and corrected Markdown.
- No additional RPC methods or runtime dependencies.

Filesystem protection assumes a trusted parent directory
hierarchy and uncompromised publisher account.

## Previous runtime evidence

The previous candidate registered 40 local and 38 remote
MQTT entities in isolated Home Assistant and Mosquitto.

Synthetic RPC snapshots validated peer failure, recovery,
availability transitions and cross-product dashboard isolation.

These results must be repeated for the hardened revision.

## Remaining release gates

- Actual publisher main-loop validation.
- Non-administrator WebSocket authorization.
- Same-product multi-node runtime validation.
- Heartbeat expiry and recovery.
- Real Bitcoin Core RPC validation.
- Browser dashboard rendering.
- Statement and branch coverage.
- Supply-chain review and release provenance.
- Upgrade and rollback validation.
- Final merged revision validation.

No production deployment performed.


## Local coverage measurement

- Regression tests: 95
- Statement coverage: 82.04%
- Branch coverage: 78.24%
- Combined coverage: 80.94%

Coverage describes measured Python modules only.
Unimported runtime modules and JavaScript are not
included in these percentages.
