"""Generate native read-only Bitcoin Intelligence dashboards."""

import re


PRODUCT = 'Remote Node Intelligence'
DOMAIN = 'bitcoin_node_monitor'
LOCAL = False

GROUPS = (
    (
        "Overview",
        (
            "node_status",
            "heartbeat",
            "intelligence_health",
            "verification_progress",
            "blocks",
            "headers",
            "peers",
            "synchronized",
            "storage_free_gib",
        ),
    ),
    (
        "Understand your node",
        (
            "intelligence_sync",
            "intelligence_backlog",
            "intelligence_peers",
            "intelligence_evidence",
            "intelligence_action",
            "low_storage",
            "no_peers",
            "sync_stalled",
        ),
    ),
    (
        "Synchronization Intelligence",
        (
            "intelligence_block_rate",
            "intelligence_observation_minutes",
            "intelligence_backlog_trend",
            "intelligence_progress_trend",
            "intelligence_adaptive_stall",
            "intelligence_observation_quality",
        ),
    ),
    (
        "Historical Intelligence",
        (
            "intelligence_history_quality",
            "intelligence_history_samples",
            "intelligence_rpc_collection_ms",
            "intelligence_rpc_baseline_ms",
            "intelligence_rpc_assessment",
            "intelligence_peer_connected_pct",
            "intelligence_recoveries",
        ),
    ),
    (
        "Publisher diagnostics",
        (
            "protocol_version",
            "sensor_count",
            "last_heartbeat",
            "uptime_seconds",
            "version",
            "chain",
        ),
    ),
)

COMPANION_KEYS = frozenset({
    "heartbeat",
    "node_status",
    "protocol_version",
    "sensor_count",
    "last_heartbeat",
})

BINARY_KEYS = frozenset({
    "heartbeat",
    "synchronized",
    "low_storage",
    "no_peers",
    "sync_stalled",
})

LOCAL_KEYS = frozenset({
    "storage_free_gib",
    "low_storage",
})

ENTITY_ID = re.compile(
    r"(sensor|binary_sensor)\.[a-z0-9_]+"
)


def build_entity_index(entries):
    """Index enabled and visible registered entities."""
    index = {}
    ambiguous = set()

    for entry in entries:
        entity_id = entry.get("entity_id")
        platform = entry.get("platform")
        unique_id = entry.get("unique_id")

        if not (
            isinstance(entity_id, str)
            and ENTITY_ID.fullmatch(entity_id)
            and isinstance(unique_id, str)
            and platform in ("mqtt", DOMAIN)
        ):
            continue

        if entry.get("disabled_by") is not None:
            continue

        if entry.get("hidden_by") is not None:
            continue

        domain = entity_id.split(".", 1)[0]
        key = (domain, platform, unique_id)

        if key in index:
            ambiguous.add(key)
        else:
            index[key] = entity_id

    for key in ambiguous:
        index.pop(key, None)

    return index


def resolve_node(index, node):
    """Resolve registry identities without guessing entity IDs."""
    ident = node["identity"]
    entry_id = node["entry_id"]

    if not (
        isinstance(ident, str)
        and re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", ident)
    ):
        return {}

    mqtt_ident = (
        ident
        if LOCAL
        else "bitcoin_node_monitor_" + ident
    )

    result = {}

    for _, keys in GROUPS:
        for key in keys:
            if key in LOCAL_KEYS and not LOCAL:
                continue

            entity_domain = (
                "binary_sensor"
                if key in BINARY_KEYS
                else "sensor"
            )

            if key in COMPANION_KEYS:
                lookup = (
                    entity_domain,
                    DOMAIN,
                    f"{ident}_companion_{key}",
                )
            else:
                lookup = (
                    entity_domain,
                    "mqtt",
                    f"{mqtt_ident}_{key}",
                )

            entity_id = index.get(lookup)

            if entity_id is not None:
                result[key] = entity_id

    return result


def entities_card(title, keys, resolved):
    """Return a native entities card for available references."""
    entities = [
        {"entity": resolved[key]}
        for key in keys
        if key in resolved
    ]

    if not entities:
        return None

    return {
        "type": "entities",
        "title": title,
        "show_header_toggle": False,
        "entities": entities,
    }


def history_card(title, keys, resolved):
    """Create native history graphs without invented measurements."""
    entities = [
        {"entity": resolved[key]}
        for key in keys
        if key in resolved
    ]

    if not entities:
        return None

    return {
        "type": "history-graph",
        "title": title,
        "hours_to_show": 24,
        "entities": entities,
    }


def build_dashboard(nodes, entries):
    """Build dashboard configuration without persistent writes."""
    index = build_entity_index(entries)

    overview_cards = [{
        "type": "markdown",
        "content": (
            "# " + PRODUCT + " Intelligence\\n\\n"
            "**See. Understand. Act.**\\n\\n"
            "Inspect node health, synchronization, diagnostic "
            "evidence and advisory recommendations. "
            "Missing measurements are not evidence of healthy operation. "
            "Use the view tabs for individual nodes."
        ),
    }]

    overview = {
        "title": "Overview",
        "path": "overview",
        "icon": "mdi:bitcoin",
        "cards": overview_cards,
    }

    views = [overview]

    for number, node in enumerate(
        sorted(nodes, key=lambda item: item["entry_id"]),
        start=1,
    ):
        resolved = resolve_node(index, node)

        title = node.get("title") or f"Node {number}"

        summary = entities_card(
            title,
            (
                "node_status",
                "heartbeat",
                "intelligence_health",
                "verification_progress",
                "intelligence_action",
            ),
            resolved,
        )

        if summary is not None:
            overview_cards.append(summary)

        cards = [{
            "type": "markdown",
            "content": (
                "## See. Understand. Act.\\n\\n"
                "Review observations before taking action. "
                "Historical metrics require recorded data and "
                "may be disabled or learning. "
                "Recommendations are advisory."
            ),
        }]

        if not resolved:
            cards.append({
                "type": "markdown",
                "content": (
                    "No matching enabled telemetry entities found. "
                    "Check publisher availability, MQTT Discovery "
                    "and the configured node identity."
                ),
            })

        for group, keys in GROUPS:
            card = entities_card(group, keys, resolved)
            if card is not None:
                cards.append(card)

        for graph_title, keys in (
            (
                "Synchronization history",
                ("verification_progress",),
            ),
            (
                "Block backlog history",
                ("intelligence_backlog",),
            ),
            (
                "Observed peer count",
                ("peers",),
            ),
            (
                "RPC collection history",
                (
                    "intelligence_rpc_collection_ms",
                    "intelligence_rpc_baseline_ms",
                ),
            ),
        ):
            graph = history_card(
                graph_title, keys, resolved
            )

            if graph is not None:
                cards.append(graph)

        if LOCAL:
            graph = history_card(
                "Local storage history",
                ("storage_free_gib",),
                resolved,
            )

            if graph is not None:
                cards.append(graph)

        views.append({
            "title": title,
            "path": "node-" + str(number),
            "icon": "mdi:server",
            "cards": cards,
        })

    if len(overview_cards) == 1:
        overview_cards.append({
            "type": "markdown",
            "content": (
                "No node summary is currently available. "
                "Configure a companion and verify MQTT telemetry."
            ),
        })

    return {"title": PRODUCT, "views": views}
