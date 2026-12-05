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

def snapshot(rpc, previous, now, stall_minutes):
    c, n, t, uptime = (rpc.call(m) for m in ('getblockchaininfo','getnetworkinfo','getnettotals','uptime'))
    blocks, headers = int(c['blocks']), int(c['headers'])
    ibd = bool(c['initialblockdownload'])
    last = previous.get('last', now)
    if previous.get('blocks') != blocks or previous.get('chain') != c['chain'] or not ibd or now < last:
        last = now
    duration = (now-last)/60 if ibd else 0
    peers = int(n['connections'])
    state = dict(blocks=blocks, headers=headers, verification_progress=round(float(c['verificationprogress'])*100,4), peers=peers, inbound=int(n['connections_in']), outbound=int(n['connections_out']), disk_gib=round(int(c['size_on_disk'])/2**30,3), prune_height=c.get('pruneheight'), chain=c['chain'], version=n['subversion'], uptime_seconds=int(uptime), bytes_received_gib=round(int(t['totalbytesrecv'])/2**30,4), bytes_sent_gib=round(int(t['totalbytessent'])/2**30,4), initial_download=ibd, pruned=bool(c['pruned']), synchronized=not ibd and blocks>0 and 0<=headers-blocks<=1, no_peers=peers==0, sync_stalled_minutes=round(duration,1), sync_stalled=ibd and duration>=stall_minutes)
    state.update(evaluate_intelligence(state))
    return state, dict(blocks=blocks, chain=c['chain'], last=last)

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
                    state, previous=snapshot(rpc,previous,time.monotonic(),int(o['stall_minutes']))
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
