"""Summarize live V8 nodes by type while keeping strings and heap dumps private."""

import json
from collections import Counter


def census(cdp):
    chunks = []

    def collect(event):
        chunks.append(event["chunk"])

    cdp.send("HeapProfiler.enable")
    signal = "HeapProfiler.addHeapSnapshotChunk"
    cdp.on(signal, collect)
    try:
        cdp.send("HeapProfiler.takeHeapSnapshot", {"reportProgress": False})
    finally:
        cdp.remove_listener(signal, collect)
    snapshot = json.loads("".join(chunks))
    chunks.clear()
    meta = snapshot["snapshot"]["meta"]
    fields = meta["node_fields"]
    typ, size, name = map(fields.index, ("type", "self_size", "name"))
    types = meta["node_types"][typ]
    nodes = snapshot["nodes"]
    counts = Counter()
    sizes = Counter()
    constructors = {
        "Array",
        "Object",
        "Map",
        "Set",
        "Promise",
        "EventListener",
        "AbortController",
        "PerformanceResourceTiming",
        "MutationObserver",
    }
    for i in range(0, len(nodes), len(fields)):
        kind = types[nodes[i + typ]]
        group = kind
        if kind in ("object", "native"):
            cls = snapshot["strings"][nodes[i + name]]
            if cls in constructors:
                group = kind + " " + cls
        sizes[group] += nodes[i + size]
        counts[group] += 1
    return {k: {"count": v, "self_bytes": sizes[k]} for k, v in sorted(counts.items())}
