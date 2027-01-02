# Phase 8.07 · Notifications

Frozen before production changes.

1. Reproduce visible delivery delay and separate watched from unattended runs.
2. Compare polling, adaptive polling, long polling, SSE and WebSockets.
3. Test one isolated foreground event-reuse candidate on the actual production desktop.
4. Verify ordering, deduplication, bounded history and cursor-based catch-up.
5. Exercise hidden state, reconnect, deletion, ownership rotation and expiry.
6. Measure renderer and process CPU, RAM, requests and idle wakeups.
7. Repeat the extended heap observation with matched checkpoints.
8. Decide from correctness and measurements, then document limitations and reproduction.

**8/8 verified.** Items 1–3 and 6 use the matched offset and idle measurements. Items 4–5 use the held-response race, hidden/visible replay and the 10 onboarding and 6 Assistant browser tests. Item 7 repeats the prior 1,000-cycle trace. Item 8 retains only the terminal hint. [Decision and measurements](README.md) · [Regression](targeted.json) · [Heap](heap.json)
