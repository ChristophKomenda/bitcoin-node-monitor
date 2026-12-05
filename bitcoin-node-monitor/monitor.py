"""Restricted Bitcoin Core RPC to MQTT telemetry. No wallet or lifecycle calls."""
import base64
import json
import re
import signal
import threading
import time
import urllib.request
import urllib.error
from pathlib import Path
from urllib.parse import urlsplit

METHODS = frozenset(('getblockchaininfo', 'getnetworkinfo', 'getnettotals', 'uptime'))
STOP = threading.Event()


INTELLIGENCE_SENSORS = {
    "intelligence_health": "Node Health",
    "intelligence_sync": "Synchronization Status",
    "intelligence_backlog": "Block Backlog",
    "intelligence_peers": "Peer Health",
    "intelligence_evidence": "Diagnostic Evidence",
    "intelligence_action": "Recommended Action",
}



SYNC_INTELLIGENCE_SENSORS = {
    "intelligence_block_rate": "Observed Block Rate",
    "intelligence_observation_minutes": "Sync Observation Duration",
    "intelligence_backlog_trend": "Observed Backlog Trend",
    "intelligence_progress_trend": "Sync Progress Trend",
    "intelligence_adaptive_stall": "Adaptive Stall Assessment",
    "intelligence_observation_quality": "Sync Observation Quality",
}

INTELLIGENCE_SENSORS.update(SYNC_INTELLIGENCE_SENSORS)


def observation_continuous(previous, state, now, max_gap):
    """Require consecutive compatible node observations."""
    import math

    if not isinstance(previous, dict):
        return False

    before = previous.get("observed_at")
    uptime_before = previous.get("uptime")
    uptime_now = state.get("uptime_seconds")

    if not (
        type(before) in (float, int)
        and abs(before) <= 1e15
        and math.isfinite(before)
        and type(now) in (float, int)
        and abs(now) <= 1e15
        and math.isfinite(now)
        and type(uptime_before) is int
        and type(uptime_now) is int
        and uptime_before >= 0
        and uptime_now >= 0
        and previous.get("chain") == state.get("chain")
        and previous.get("ibd")
            is state.get("initial_download")
    ):
        return False

    elapsed = now - before
    uptime_delta = uptime_now - uptime_before

    if not 0 < elapsed <= max_gap:
        return False

    if uptime_delta < 0:
        return False

    # Permit measurement jitter but reject substantial
    # disagreement between elapsed time and node uptime.
    tolerance = max(10, elapsed * 0.25)

    return abs(uptime_delta - elapsed) <= tolerance


def evaluate_sync_intelligence(
    state,
    previous,
    now,
    max_gap=300,
):
    """Assess synchronization using consecutive observations."""
    import math

    def valid_number(value):
        return (
            type(value) in (int, float)
            and abs(value) <= 1e15
            and math.isfinite(value)
        )

    def valid_count(value):
        return (
            type(value) is int
            and 0 <= value <= 10**12
        )

    result = {
        "intelligence_block_rate": None,
        "intelligence_observation_minutes": None,
        "intelligence_backlog_trend": "unknown",
        "intelligence_progress_trend": "unknown",
        "intelligence_adaptive_stall": "unknown",
        "intelligence_observation_quality": "unknown",
    }

    blocks = state.get("blocks")
    headers = state.get("headers")
    uptime = state.get("uptime_seconds")
    chain = state.get("chain")
    ibd = state.get("initial_download")

    if not (
        valid_count(blocks)
        and valid_count(headers)
        and headers >= blocks
        and valid_count(uptime)
        and isinstance(chain, str)
        and bool(chain)
        and type(ibd) is bool
        and valid_number(now)
        and valid_number(max_gap)
        and max_gap > 0
    ):
        return result, {}

    current = {
        "blocks": blocks,
        "headers": headers,
        "uptime": uptime,
        "chain": chain,
        "ibd": ibd,
        "observed_at": now,
        "started_at": now,
        "started_blocks": blocks,
        "last_advance": now,
        "advance_interval": None,
        "advance_samples": 0,
    }

    result["intelligence_observation_quality"] = "learning"
    result["intelligence_observation_minutes"] = 0

    if not ibd:
        result["intelligence_adaptive_stall"] = "not_applicable"

    if not isinstance(previous, dict):
        return result, current

    old_time = previous.get("observed_at")
    old_blocks = previous.get("blocks")
    old_headers = previous.get("headers")
    old_uptime = previous.get("uptime")
    started_at = previous.get("started_at")
    started_blocks = previous.get("started_blocks")
    last_advance = previous.get("last_advance")
    old_interval = previous.get("advance_interval")
    old_samples = previous.get("advance_samples", 0)

    valid_previous = (
        valid_number(old_time)
        and valid_count(old_blocks)
        and valid_count(old_headers)
        and old_headers >= old_blocks
        and valid_count(old_uptime)
        and valid_number(started_at)
        and valid_count(started_blocks)
        and valid_number(last_advance)
        and valid_count(old_samples)
        and started_blocks <= old_blocks
        and started_at <= last_advance <= old_time
        and (
            old_interval is None
            or (
                valid_number(old_interval)
                and old_interval > 0
            )
        )
    )

    if not valid_previous:
        return result, current

    elapsed = now - old_time

    if (
        not observation_continuous(
            previous, state, now, max_gap
        )
    ):
        return result, current

    # Height regression may reflect a reorganization.
    # It is not proof of corruption or a node failure.
    if blocks < old_blocks or headers < old_headers:
        result["intelligence_progress_trend"] = "height_regression"
        return result, current

    current["started_at"] = started_at
    current["started_blocks"] = started_blocks
    current["last_advance"] = last_advance
    current["advance_interval"] = old_interval
    current["advance_samples"] = old_samples

    duration = now - started_at
    result["intelligence_observation_minutes"] = round(
        duration / 60, 2
    )

    if duration >= 300:
        result["intelligence_block_rate"] = round(
            (blocks - started_blocks) * 3600 / duration,
            2,
        )
        result["intelligence_observation_quality"] = "observed"

    old_backlog = old_headers - old_blocks
    backlog = headers - blocks

    if backlog < old_backlog:
        result["intelligence_backlog_trend"] = "decreasing"
    elif backlog > old_backlog:
        result["intelligence_backlog_trend"] = "increasing"
    else:
        result["intelligence_backlog_trend"] = "stable"

    if blocks > old_blocks:
        result["intelligence_progress_trend"] = "progressing"

        observed_interval = now - last_advance

        # A long observed stall must not become
        # the new normal block advancement interval.
        existing_threshold = (
            max(
                900,
                min(7200, old_interval * 4),
                max_gap * 2,
            )
            if old_interval is not None
            else 900
        )

        if observed_interval < existing_threshold:
            if old_interval is None:
                current["advance_interval"] = observed_interval
            else:
                current["advance_interval"] = (
                    0.75 * old_interval
                    + 0.25 * observed_interval
                )

            current["advance_samples"] += 1
        current["last_advance"] = now

    else:
        result["intelligence_progress_trend"] = (
            "no_advance_observed"
        )

    if not ibd:
        result["intelligence_adaptive_stall"] = "not_applicable"

    elif (
        current["advance_samples"] < 3
        or current["advance_interval"] is None
    ):
        result["intelligence_adaptive_stall"] = "learning"

    else:
        # Advisory heuristic, not a diagnosis of a fault.
        threshold = max(
            900,
            min(7200, current["advance_interval"] * 4),
            max_gap * 2,
        )

        stalled = (
            now - current["last_advance"]
            >= threshold
        )

        result["intelligence_adaptive_stall"] = (
            "unusual_stall_observed"
            if stalled
            else "no_unusual_stall_observed"
        )

    return result, current



HISTORY_SENSORS = {
    "intelligence_history_quality": "Historical Observation Quality",
    "intelligence_history_samples": "Historical Observation Count",
    "intelligence_rpc_collection_ms": "RPC Collection Duration",
    "intelligence_rpc_baseline_ms": "RPC Collection Baseline",
    "intelligence_rpc_assessment": "RPC Performance Assessment",
    "intelligence_peer_connected_pct": "Observed Peer Connectivity",
    "intelligence_recoveries": "Observed Health Recoveries",
}

INTELLIGENCE_SENSORS.update(HISTORY_SENSORS)


def history_defaults(quality="disabled"):
    return {
        "intelligence_history_quality": quality,
        "intelligence_history_samples": None,
        "intelligence_rpc_collection_ms": None,
        "intelligence_rpc_baseline_ms": None,
        "intelligence_rpc_assessment": "unknown",
        "intelligence_peer_connected_pct": None,
        "intelligence_recoveries": None,
    }


def prepare_history_file(path):
    """Prepare a private regular database in a trusted directory."""
    import os
    import stat

    path = Path(path)

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
        mode=0o700,
    )

    directory = path.parent.stat()

    if (
        directory.st_uid != os.geteuid()
        or directory.st_mode & 0o022
    ):
        raise OSError("Untrusted history directory")

    # Reject unexpected SQLite sidecar file types.
    for suffix in ("-journal", "-wal", "-shm"):
        sidecar = Path(str(path) + suffix)

        try:
            info = sidecar.lstat()
        except FileNotFoundError:
            continue

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.geteuid()
            or info.st_nlink != 1
            or info.st_mode & 0o077
        ):
            raise OSError("Unsafe SQLite sidecar")

    fd = os.open(
        path,
        os.O_CREAT
        | os.O_RDWR
        | os.O_NOFOLLOW
        | os.O_NONBLOCK,
        0o600,
    )

    try:
        info = os.fstat(fd)

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.geteuid()
            or info.st_nlink != 1
        ):
            raise OSError("Unsafe history database")

        os.fchmod(fd, 0o600)

    finally:
        os.close(fd)


def record_history(
    path,
    identity,
    state,
    now,
    collection_ms,
    retention_days=7,
    max_samples=50000,
):
    """Persist bounded observations and derive advisory metrics."""
    import math
    import sqlite3
    import statistics

    result = history_defaults("unknown")

    def valid_number(value):
        return (
            type(value) in (int, float)
            and abs(value) <= 1e15
            and math.isfinite(value)
        )

    def valid_count(value):
        return (
            type(value) is int
            and 0 <= value <= 10**12
        )

    if not (
        isinstance(identity, str)
        and 1 <= len(identity) <= 128
        and valid_number(now)
        and now >= 0
        and valid_number(collection_ms)
        and collection_ms >= 0
        and type(retention_days) is int
        and 1 <= retention_days <= 30
        and type(max_samples) is int
        and 60 <= max_samples <= 50000
    ):
        return result

    chain = state.get("chain")
    blocks = state.get("blocks")
    peers = state.get("peers")
    health = state.get("intelligence_health")
    ibd = state.get("initial_download")

    if not (
        isinstance(chain, str)
        and 1 <= len(chain) <= 32
        and valid_count(blocks)
        and valid_count(peers)
        and type(ibd) is bool
        and health in (
            "attention",
            "syncing",
            "unknown",
            "no_issue_observed",
        )
    ):
        return result

    storage = state.get("storage_free_gib")

    if not valid_number(storage) or storage < 0:
        storage = None

    path = Path(path)
    connection = None

    try:
        path.parent.mkdir(
            parents=True,
            exist_ok=True,
            mode=0o700,
        )

        prepare_history_file(path)

        connection = sqlite3.connect(
            path,
            timeout=2,
        )

        with connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS node_observations_v1 (
                    identity TEXT NOT NULL,
                    chain TEXT NOT NULL,
                    observed_at REAL NOT NULL,
                    blocks INTEGER NOT NULL,
                    peers INTEGER NOT NULL,
                    health TEXT NOT NULL,
                    ibd INTEGER NOT NULL,
                    collection_ms REAL NOT NULL,
                    storage_free_gib REAL,
                    recovery INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (
                        identity, chain, observed_at
                    )
                )
            """)

            connection.execute("""
                DELETE FROM node_observations_v1
                WHERE observed_at < ?
            """, (now - retention_days * 86400,))

            previous = connection.execute("""
                SELECT observed_at, health
                FROM node_observations_v1
                WHERE identity = ?
                  AND chain = ?
                ORDER BY observed_at DESC
                LIMIT 1
            """, (identity, chain)).fetchone()

            if previous is not None and now < previous[0]:
                return history_defaults("unknown")

            # Do not infer recovery after a long gap,
            # clock regression or duplicate observation.
            recovery = int(
                previous is not None
                and 0 < now - previous[0] <= 300
                and previous[1] == "attention"
                and health in (
                    "syncing",
                    "no_issue_observed",
                )
            )

            # The baseline excludes the current sample.
            baseline_values = connection.execute("""
                SELECT collection_ms
                FROM node_observations_v1
                WHERE identity = ?
                  AND chain = ?
                  AND ibd = ?
                  AND observed_at >= ?
                  AND observed_at < ?
                ORDER BY observed_at DESC
                LIMIT 120
            """, (
                identity,
                chain,
                int(ibd),
                now - 86400,
                now,
            )).fetchall()

            connection.execute("""
                INSERT OR IGNORE INTO node_observations_v1 (
                    identity,
                    chain,
                    observed_at,
                    blocks,
                    peers,
                    health,
                    ibd,
                    collection_ms,
                    storage_free_gib,
                    recovery
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                identity,
                chain,
                now,
                blocks,
                peers,
                health,
                int(ibd),
                collection_ms,
                storage,
                recovery,
            ))

            # Bound total database rows.
            connection.execute("""
                DELETE FROM node_observations_v1
                WHERE rowid IN (
                    SELECT rowid
                    FROM node_observations_v1
                    ORDER BY observed_at DESC, rowid DESC
                    LIMIT -1 OFFSET ?
                )
            """, (max_samples,))

            aggregate = connection.execute("""
                SELECT
                    COUNT(*),
                    SUM(CASE WHEN peers > 0 THEN 1 ELSE 0 END),
                    SUM(recovery)
                FROM node_observations_v1
                WHERE identity = ?
                  AND chain = ?
                  AND observed_at >= ?
                  AND observed_at <= ?
            """, (
                identity,
                chain,
                now - 86400,
                now,
            )).fetchone()

        samples, connected, recoveries = aggregate

        result.update({
            "intelligence_history_quality": "learning",
            "intelligence_history_samples": samples,
            "intelligence_rpc_collection_ms": round(
                collection_ms, 2
            ),
            "intelligence_rpc_assessment": "learning",
            "intelligence_peer_connected_pct": (
                round(connected * 100 / samples, 2)
                if samples else None
            ),
            "intelligence_recoveries": recoveries or 0,
        })

        if len(baseline_values) >= 20:
            baseline = statistics.median(
                item[0] for item in baseline_values
            )

            result["intelligence_history_quality"] = (
                "baseline_ready"
            )

            result["intelligence_rpc_baseline_ms"] = round(
                baseline, 2
            )

            threshold = max(
                baseline * 3,
                baseline + 250,
            )

            result["intelligence_rpc_assessment"] = (
                "elevated_duration"
                if collection_ms > threshold
                else "within_baseline"
            )

        return result

    except (sqlite3.Error, OSError):
        # Optional history must not interrupt telemetry.
        return history_defaults("unavailable")

    finally:
        if connection is not None:
            connection.close()


def evaluate_intelligence(state, *, local_storage=False):
    """Evaluate observed telemetry without inferring root causes."""
    blocks = state.get("blocks")
    headers = state.get("headers")
    peers = state.get("peers")
    ibd = state.get("initial_download")

    def valid_count(value):
        return type(value) is int and value >= 0

    backlog = None
    if valid_count(blocks) and valid_count(headers):
        if headers >= blocks:
            backlog = headers - blocks

    if backlog is None or type(ibd) is not bool:
        sync = "unknown"
    elif ibd and state.get("sync_stalled") is True:
        sync = "observed_stall"
    elif ibd:
        sync = "initial_sync"
    elif state.get("synchronized") is True:
        sync = "synchronized"
    else:
        sync = "catching_up"

    if not valid_count(peers):
        peer_health = "unknown"
    elif peers == 0:
        peer_health = "disconnected"
    else:
        peer_health = "connected"

    evidence = [
        f"sync={sync}",
        f"peers={peer_health}",
    ]

    storage_low = False
    storage_unknown = False

    if local_storage:
        storage = state.get("low_storage")

        if storage is True:
            storage_low = True
            evidence.append("storage=low")
        elif storage is False:
            evidence.append("storage=within_threshold")
        else:
            storage_unknown = True
            evidence.append("storage=unknown")

    if storage_low:
        health = "attention"
        action = "Review available node storage."

    elif peer_health == "disconnected":
        health = "attention"
        action = "Review node connectivity and peer settings."

    elif sync == "observed_stall":
        health = "attention"
        action = "Review sync progress, resources and connectivity."

    elif (
        sync == "unknown"
        or peer_health == "unknown"
        or storage_unknown
    ):
        health = "unknown"
        action = "Verify missing or inconsistent telemetry."

    elif sync in ("initial_sync", "catching_up"):
        health = "syncing"
        action = "Observe synchronization progress."

    else:
        health = "no_issue_observed"
        action = "No immediate action indicated by current telemetry."

    return {
        "intelligence_health": health,
        "intelligence_sync": sync,
        "intelligence_backlog": backlog,
        "intelligence_peers": peer_health,
        "intelligence_evidence": "; ".join(evidence),
        "intelligence_action": action,
    }


def intelligence_configs(
    discovery_prefix,
    device_id,
    device,
    state_topic,
    availability_topic,
    expiry,
):
    """Create additive MQTT Discovery entities."""
    for key, name in INTELLIGENCE_SENSORS.items():
        template = (
            "{{ value_json."
            + key
            + " if value_json."
            + key
            + " is defined and value_json."
            + key
            + " is not none else 'unknown' }}"
        )

        config = {
            "name": name,
            "unique_id": f"{device_id}_{key}",
            "state_topic": state_topic,
            "availability_topic": availability_topic,
            "value_template": template,
            "expire_after": expiry,
            "device": device,
            "entity_category": "diagnostic",
        }

        topic = (
            f"{discovery_prefix}/sensor/"
            f"{device_id}/{key}/config"
        )

        if key == "intelligence_block_rate":
            config["unit_of_measurement"] = "blocks/h"
            config["state_class"] = "measurement"

        if key == "intelligence_observation_minutes":
            config["unit_of_measurement"] = "min"
            config["state_class"] = "measurement"

        history_units = {
            "intelligence_rpc_collection_ms": "ms",
            "intelligence_rpc_baseline_ms": "ms",
            "intelligence_peer_connected_pct": "%",
        }

        if key in history_units:
            config["unit_of_measurement"] = history_units[key]
            config["state_class"] = "measurement"

        yield topic, config


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class RPCStarting(RuntimeError):
    """Bitcoin Core reports expected RPC warmup."""


def parse_rpc_response(raw):
    """Validate a bounded JSON-RPC response without exposing secrets."""
    if len(raw) > 2_000_000:
        raise ValueError("RPC response too large")

    data = json.loads(raw)

    if not isinstance(data, dict) or data.get("id") != "monitor":
        raise ValueError("Invalid RPC response")

    error = data.get("error")

    if (
        isinstance(error, dict)
        and type(error.get("code")) is int
        and error["code"] == -28
    ):
        raise RPCStarting("Bitcoin Core RPC warming up")

    if error is not None or "result" not in data:
        raise ValueError("RPC response error")

    return data["result"]


class RPC:
    def __init__(self, options):
        self.url = options['rpc_url']
        u = urlsplit(self.url)
        if u.scheme not in ('http', 'https') or not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ('', '/'):
            raise ValueError('RPC URL must be a node root HTTP(S) URL without credentials')
        if u.scheme == 'http' and not options['allow_insecure_rpc']:
            raise ValueError('Plain HTTP RPC requires explicit opt-in')
        if not options['rpc_username'] or not options['rpc_password']:
            raise ValueError('Dedicated RPC credentials required')
        self.auth = 'Basic ' + base64.b64encode((options['rpc_username'] + ':' + options['rpc_password']).encode()).decode()
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def call(self, method):
        if method not in METHODS:
            raise ValueError('RPC method not allowed')
        request = urllib.request.Request(self.url, json.dumps({'jsonrpc':'1.0','id':'monitor','method':method,'params':[]}).encode(), {'Authorization':self.auth,'Content-Type':'application/json'})
        try:
            with self.opener.open(request, timeout=10) as response:
                return parse_rpc_response(
                    response.read(2_000_001)
                )
        except urllib.error.HTTPError as exc:
            with exc:
                if exc.code == 500:
                    # Only explicit JSON-RPC warmup is expected.
                    # Never accept a successful result from HTTP 500.
                    parse_rpc_response(exc.read(2_000_001))
            raise ValueError("RPC HTTP error") from exc

SENSORS = {
    'blocks': ('Block Height', None), 'headers': ('Header Height', None),
    'verification_progress': ('Verification Progress', '%'), 'peers': ('Connected Peers', None),
    'inbound': ('Inbound Peers', None), 'outbound': ('Outbound Peers', None),
    'disk_gib': ('Blockchain Data Size', 'GiB'), 'prune_height': ('Prune Height', None),
    'chain': ('Chain', None), 'version': ('Bitcoin Core Version', None),
    'uptime_seconds': ('Node Uptime', 's'), 'bytes_received_gib': ('Network Received', 'GiB'),
    'bytes_sent_gib': ('Network Sent', 'GiB'), 'sync_stalled_minutes': ('Observed Sync Stall Duration', 'min'),
}
BINARY = {'initial_download':'Initial Block Download','pruned':'Pruning Enabled','synchronized':'Synchronized','no_peers':'No Peers','sync_stalled':'Observed Sync Stall'}

def snapshot(
    rpc, previous, now, stall_minutes, *, max_gap=300
):
    c, n, t, uptime = (rpc.call(m) for m in ('getblockchaininfo','getnetworkinfo','getnettotals','uptime'))
    blocks, headers = int(c['blocks']), int(c['headers'])
    ibd = bool(c['initialblockdownload'])
    last = previous.get('last', now)
    if previous.get('blocks') != blocks or previous.get('chain') != c['chain'] or not ibd or now < last:
        last = now
    if not observation_continuous(
        previous.get("sync_intelligence", {}),
        {
            "uptime_seconds": int(uptime),
            "chain": c["chain"],
            "initial_download": ibd,
        },
        now,
        max_gap,
    ):
        last = now

    duration = (now-last)/60 if ibd else 0
    peers = int(n['connections'])
    state = dict(blocks=blocks, headers=headers, verification_progress=round(float(c['verificationprogress'])*100,4), peers=peers, inbound=int(n['connections_in']), outbound=int(n['connections_out']), disk_gib=round(int(c['size_on_disk'])/2**30,3), prune_height=c.get('pruneheight'), chain=c['chain'], version=n['subversion'], uptime_seconds=int(uptime), bytes_received_gib=round(int(t['totalbytesrecv'])/2**30,4), bytes_sent_gib=round(int(t['totalbytessent'])/2**30,4), initial_download=ibd, pruned=bool(c['pruned']), synchronized=not ibd and blocks>0 and 0<=headers-blocks<=1, no_peers=peers==0, sync_stalled_minutes=round(duration,1), sync_stalled=ibd and duration>=stall_minutes)
    state.update(evaluate_intelligence(state))
    sync_state, sync_cache = evaluate_sync_intelligence(
        state,
        previous.get("sync_intelligence", {}),
        now,
        max_gap=max_gap,
    )

    state.update(sync_state)

    return state, dict(
        blocks=blocks,
        chain=c["chain"],
        last=last,
        sync_intelligence=sync_cache,
    )

def configs(node, prefix, expiry, *, intelligence=False):
    base = 'bitcoin_node_monitor/'+node
    device = {'identifiers':['bitcoin_node_monitor_'+node], 'name':'Bitcoin Node Monitor '+node, 'manufacturer':'Community','model':'Bitcoin Core'}
    for kind, fields in [('sensor',SENSORS),('binary_sensor',BINARY)]:
        for key, spec in fields.items():
            name, unit = spec if kind=='sensor' else (spec,None)
            cfg = dict(name=name, unique_id='bitcoin_node_monitor_'+node+'_'+key, state_topic=base+'/state', availability_topic=base+'/availability', expire_after=expiry, device=device)
            cfg['value_template'] = '{{ value_json.'+key+' }}' if kind=='sensor' else "{{ 'ON' if value_json."+key+" else 'OFF' }}"
            if unit: cfg['unit_of_measurement']=unit
            if key=='uptime_seconds': cfg['device_class']='duration'
            if key in ('no_peers','sync_stalled'): cfg['device_class']='problem'
            yield f'{prefix}/{kind}/bitcoin_node_monitor_{node}/{key}/config', cfg

    if intelligence:
        yield from intelligence_configs(
            prefix,
            "bitcoin_node_monitor_" + node,
            device,
            base + "/state",
            base + "/availability",
            expiry,
        )


def send(client, topic, payload):
    info=client.publish(topic,payload,qos=1,retain=True)
    info.wait_for_publish(timeout=10)
    if not info.is_published(): raise RuntimeError('MQTT publication failed')


def companion_heartbeat(client, node, status, count, interval):
    """Publish non-retained diagnostics without disrupting telemetry."""
    try:
        payload = {
            "protocol": 1,
            "device_id": node,
            "node_status": status,
            "sensor_count": count,
            "interval": interval,
        }

        info = client.publish(
            f"bitcoin_node_monitor/{node}/companion/heartbeat",
            json.dumps(payload, separators=(",", ":")),
            qos=1,
            retain=False,
        )

        info.wait_for_publish(timeout=5)

        if not info.is_published():
            raise RuntimeError("Heartbeat not acknowledged")

    except Exception as exc:
        # Never log credentials, URLs or response contents.
        print(
            "Companion heartbeat unavailable: "
            + type(exc).__name__,
            flush=True,
        )


def main():
    import paho.mqtt.client as mqtt
    o=json.loads(Path('/data/options.json').read_text())
    node=o['node_id']; prefix=o['discovery_prefix'].strip('/'); interval=int(o['poll_interval'])
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,48}',node) or not prefix or any(x in prefix for x in '+#\x00') or not 15<=interval<=3600: raise ValueError('Invalid node ID, prefix or interval')
    if not o['mqtt_tls'] and not o['allow_insecure_mqtt']: raise ValueError('Plain MQTT requires explicit opt-in')
    rpc=RPC(o); base='bitcoin_node_monitor/'+node; previous={}
    signal.signal(signal.SIGTERM,lambda *_:STOP.set()); signal.signal(signal.SIGINT,lambda *_:STOP.set())
    while not STOP.is_set():
        previous = {}
        client=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,client_id='bnm_'+node)
        ready=threading.Event(); refresh=threading.Event(); refresh.set()
        def connected(c,u,f,rc,p):
            if rc==0:
                c.subscribe(prefix+'/status'); refresh.set(); ready.set()
            else: ready.clear()
        def disconnected(*args): ready.clear()
        def message(c,u,msg):
            if msg.payload==b'online': refresh.set()
        client.on_connect=connected; client.on_disconnect=disconnected; client.on_message=message
        client.will_set(base+'/availability','offline',qos=1,retain=True)
        if o['mqtt_username']: client.username_pw_set(o['mqtt_username'],o['mqtt_password'])
        if o['mqtt_tls']: client.tls_set()
        started=False
        try:
            client.connect(o['mqtt_host'],int(o['mqtt_port']),keepalive=30); client.loop_start(); started=True
            if not ready.wait(15): raise RuntimeError('MQTT connection unavailable')
            send(client,base+'/availability','offline')
            while not STOP.is_set() and ready.is_set():
                if refresh.is_set():
                    refresh.clear()
                    for topic,cfg in configs(node,prefix,max(180,interval*3+60), intelligence=True): send(client,topic,json.dumps(cfg))
                try:
                    collection_started = time.monotonic()
                    state, previous=snapshot(
                        rpc, previous, time.monotonic(),
                        int(o["stall_minutes"]),
                        max_gap=max(300, interval * 3),
                    )
                    collection_ms = (
                        time.monotonic() - collection_started
                    ) * 1000

                    history = history_defaults()

                    if o.get("history_enabled") is True:
                        history = record_history(
                            Path("/data/node-intelligence-history.sqlite3"),
                            node,
                            state,
                            time.time(),
                            collection_ms,
                        )

                    state.update(history)

                    payload=json.dumps(state,allow_nan=False)
                except RPCStarting:
                    previous = {}
                    send(client, base+'/availability', 'offline')
                    companion_heartbeat(
                        client, node, 'starting', 0, interval
                    )
                    print('Bitcoin Core RPC warming up', flush=True)
                except Exception as exc:
                    previous = {}
                    send(client, base+'/availability', 'offline')
                    companion_heartbeat(
                        client, node, 'error', 0, interval
                    )
                    print(
                        'RPC unavailable: ' + type(exc).__name__,
                        flush=True,
                    )
                else:
                    send(client, base+'/state', payload)
                    send(client, base+'/availability', 'online')
                    companion_heartbeat(
                        client, node, 'running', len(state), interval
                    )
                STOP.wait(interval)
        except Exception as exc:
            print('Monitoring transport unavailable: '+type(exc).__name__,flush=True)
        finally:
            if started:
                if ready.is_set():
                    try: send(client,base+'/availability','offline')
                    except Exception: pass
                client.disconnect(); client.loop_stop()
        STOP.wait(5)

if __name__=='__main__':
    try: main()
    except Exception as exc:
        print('Configuration/startup failed: '+type(exc).__name__,flush=True)
        raise SystemExit(1)
