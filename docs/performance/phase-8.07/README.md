# Notification delivery

The shell reads readiness and notifications together every 15 seconds while visible. A saved-run watcher separately receives durable, globally sequenced execution events. The existing floor set at pairing, cursor, suppression of private runs, deletion joins and approval classification live on the server. Reuse a terminal observation as a reason to read the authoritative feed early. Publishing a second locally inferred notice would duplicate that classification and could surface historical runs after pairing.

The prior unattended measurements ranged from 4.91 to 15.02 seconds with insertion at different phases of the heartbeat. Compare real commit timestamps with DOM badge mutations at fixed offsets from a successful periodic read, for watched and unattended completions, using an accepted production bundle as control. Count reads and measure renderer task time, working set, and process CPU during a separate 16-second idle interval. Verify hidden and restored visibility with the original cursor.

| Completion after heartbeat | Feed only, ms | Event-triggered feed, ms |
|---|---:|---:|
| Watched, 0 s | 14,928.00 | 28.00 |
| Watched, 5 s | 9,932.99 | 24.99 |
| Watched, 10 s | 4,931.00 | 21.98 |
| Unattended, 5 s | 9,977.99 | 9,983.99 |

Retain the watcher hint. The median of three watched observations fell from 9,932.99 to 24.99 ms. The backend stores the event before the UI receives it. One event-triggered read per previously unseen terminal sequence is possible in addition to the normal heartbeat. Multiple watchers share the same session store and sequence high-water mark. A commit during an in-flight readiness read gets one follow-up if the returned cursor is still behind. The server remains solely responsible for the projection. A historical or deleted event cannot force a private row into the center. A controlled stale-response test verified one notice after catch-up and after replay.

| Transport | Decision on this workload |
|---|---|
| Shared 15-second polling | Retain for blind completion and reconnect. One visible idle health request in 16 seconds, zero while hidden in both runs. |
| Watcher-triggered read | Retain for already-observed terminal events. No new timer. |
| Adaptive polling | Shortening the interval when a visible watcher is already polling duplicates activity. Blind completions still need a reliable activity signal. |
| Long polling | A held request could reduce blind delay; requires timeout, cancellation, authenticated replay and connection ownership. |
| SSE | A one-way stream fits background delivery but requires authenticated reconnect, bounded replay and slow-client handling. |
| WebSocket | Bidirectional transport adds a connection and additional session lifecycle for a one-way notification. |

In the 16-second visible idle window, renderer task time was 3.293 → 3.120 ms; combined Python browser-driver/server CPU was 15.625 → 31.250 ms. These small single-window differences include Windows timer granularity. Host working set was 83.37 → 83.51 MB and Chrome summed working sets were 468.84 → 464.47 MB. CPU and RAM establish scale, not a demonstrated energy saving. Active-watcher cadence and focus affect delivery. [Baseline](baseline.json) · [Candidate](candidate.json) · [Stale response replay](race.json)

The matched post-GC run retained exactly 1,341 DOM nodes and 332 listeners at cycles 250, 500 and 1,000. Heap moved from 6,991,888 to 7,297,868 bytes over the last 500 cycles, a 305,980-byte rise versus the previous 249,424. The two finite runs show a small continuing rise, without growing late DOM/listener counts or surviving jobs, lease or sockets. They do not establish a long-term heap plateau. [Resource trace](heap.json) · [Earlier trace](../phase-8.06/profiled-lifecycle.json)
