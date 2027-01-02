"""Keep only sanitized retainer paths to detached synthetic UI roots, never a heap dump."""

import json
import re
from collections import deque


def inspect(cdp):
    chunks = []
    cdp.send("HeapProfiler.enable")
    cdp.on(
        "HeapProfiler.addHeapSnapshotChunk", lambda event: chunks.append(event["chunk"])
    )
    cdp.send("HeapProfiler.takeHeapSnapshot", {"reportProgress": False})
    snapshot = json.loads("".join(chunks))
    chunks.clear()
    cdp.send("DOM.enable")
    roots = cdp.send("DOM.getDetachedDomNodes")["detachedNodes"]
    targets = {}
    for root in roots:
        node = root["treeNode"]
        attrs = node.get("attributes", [])
        cls = dict(zip(attrs[::2], attrs[1::2])).get("class", "").split(" ")[0]
        if (
            cls not in ("window", "task-manager", "application-body", "fileviewer-dir")
            or cls in targets
        ):
            continue
        obj = cdp.send(
            "DOM.resolveNode",
            {"backendNodeId": node["backendNodeId"], "objectGroup": "phase803"},
        )
        oid = cdp.send(
            "HeapProfiler.getHeapObjectId", {"objectId": obj["object"]["objectId"]}
        )
        targets[cls] = int(oid["heapSnapshotObjectId"])
    cdp.send("Runtime.releaseObjectGroup", {"objectGroup": "phase803"})
    meta = snapshot["snapshot"]["meta"]
    nodes, edges, strings = (snapshot[k] for k in ("nodes", "edges", "strings"))
    nf, ef = meta["node_fields"], meta["edge_fields"]
    nw, ew = len(nf), len(ef)
    offsets = [0]
    for pos in range(0, len(nodes), nw):
        offsets.append(offsets[-1] + nodes[pos + nf.index("edge_count")] * ew)
    node_ids = {
        nodes[pos + nf.index("id")]: pos // nw for pos in range(0, len(nodes), nw)
    }
    prev = [-1] * len(offsets)
    via = [-1] * len(offsets)
    prev[0] = 0
    todo = deque([0])
    while todo:
        source = todo.popleft()
        for e in range(offsets[source], offsets[source + 1], ew):
            target = edges[e + ef.index("to_node")] // nw
            if prev[target] >= 0 or meta["edge_types"][0][edges[e]] == "weak":
                continue
            prev[target], via[target] = source, e
            todo.append(target)

    def label(raw):
        return (
            raw
            if re.fullmatch(r"[\w$ .:()<>/-]{1,65}", raw)
            and not any(s in raw for s in ("http", "/", "\\"))
            else "<value>"
        )

    result = {}
    for cls, oid in targets.items():
        path = []
        target = node_ids.get(oid, -1)
        while target > 0 and prev[target] >= 0:
            e = via[target]
            kind = meta["edge_types"][0][edges[e]]
            ix = edges[e + ef.index("name_or_index")]
            key = str(ix) if kind in ("element", "hidden") else label(strings[ix])
            name = label(strings[nodes[target * nw + nf.index("name")]])
            path.append([kind, key, name])
            target = prev[target]
        result[cls] = path[::-1]
    return result
