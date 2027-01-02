# Phase 8.06 acceptance

~~~text
01. Backend resource ownership reviewed.
02. Frontend resource ownership reviewed.
03. Python baseline memory measured.
04. Browser baseline memory measured.
05. JavaScript heap measured.
06. DOM node growth measured.
07. Event listener growth measured.
08. Detached element behavior investigated.
09. Background timers reviewed.
10. Polling subscription lifecycle verified.
11. Asyncio task ownership verified.
12. Worker lifecycle verified.
13. Database connection lifecycle verified.
14. Transaction cleanup verified.
15. Provider resource lifecycle verified.
16. MCP resource lifecycle verified.
17. Window creation and closure stability verified.
18. Conversation navigation stability verified.
19. File preview stability verified.
20. Task cancellation cleanup verified.
21. Notification retention remains bounded.
22. Session expiry cleanup verified.
23. Backend restart recovery verified.
24. Complete shutdown resource cleanup verified.
25. Extended workload completed.
26. Memory plateau investigated with evidence.
27. Low-memory operating assumptions documented.
28. Laptop resource budget prepared.
29. Applicable regression tests passed.
30. Final resource optimization report completed.
~~~

Master-plan gate. No post-shutdown jobs, live subscriptions or lease. Check retry, pending approval, slow work, hard restart and duplicate dispatch.

## Qualification

| Items | Evidence |
|---|---|
| 01–02, 09 | [Resource owners, scope and release points](README.md) |
| 03–07, 17–19, 25–26 | [Natural measurements](natural-lifecycle.json), [diagnostic GC checkpoints](profiled-lifecycle.json) and [browser-native control](control-lifecycle.json) |
| 08 | [Detached roots, heap inspection, console cleanup and Python allocation categories](control-lifecycle.json) |
| 10–14, 24 | [Standalone backend counters, actual connections, loop tasks and shutdown](mixed-processes.json) and [browser subscription census](profiled-lifecycle.json) |
| 15–16, 20–23, 29 | [Review, cancellation, recovery, approvals and onboarding](checks-resource.json), [optional MCP smoke in its correct environment](checks-mcp.json), [provider/permission contracts](../phase-8.04/checks-backend.json) |
| 27–28, 30 | [16 GiB budget and scenarios](../../../PHASE8_BACKEND_DATABASE_RESOURCE_REPORT.md) and [phase report](README.md) |

Result: 30/30. Slow work, duplicate admission, pending approvals and real process restart are covered by the review and recovery suites. After close, browser contexts and their intervals are disposed, the TCP server has zero connections and the backend has zero owned jobs, transactions or lease. No production resource change was retained.
