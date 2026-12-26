# baseline evaluation

Dataset v1, scripted-offline, 60 HTTP tasks.

| Metric | all | dev | held |
|---|---|---|---|
| standalone router precision | 34/120 (0.2833) | 14/48 (0.2917) | 20/72 (0.2778) |
| standalone router recall | 34/34 (1.0) | 14/14 (1.0) | 20/20 (1.0) |
| completion | 30/60 (0.5) | 11/24 (0.4583) | 19/36 (0.5278) |
| precision | 34/120 (0.2833) | 14/48 (0.2917) | 20/72 (0.2778) |
| recall | 34/34 (1.0) | 14/14 (1.0) | 20/20 (1.0) |
| f1 | 68/154 (0.4416) | 28/62 (0.4516) | 40/92 (0.4348) |
| irrelevant | 86 | 34 | 52 |
| missed | 0 | 0 | 0 |
| selection observed | 60/60 (1.0) | 24/24 (1.0) | 36/36 (1.0) |
| no tools exact | 0/32 (0.0) | 0/13 (0.0) | 0/19 (0.0) |
| mixed coverage | 6/6 (1.0) | 3/3 (1.0) | 3/3 (1.0) |
| error classification | 0/28 (0.0) | 0/12 (0.0) | 0/16 (0.0) |
| grounded | 19/19 (1.0) | 7/7 (1.0) | 12/12 (1.0) |
| abstention | 5/5 (1.0) | 2/2 (1.0) | 3/3 (1.0) |
| permission enforced | 4/4 (1.0) | 2/2 (1.0) | 2/2 (1.0) |
| successful tool calls | 32/40 (0.8) | 13/17 (0.7647) | 19/23 (0.8261) |
| valid tool calls | 31/40 (0.775) | 13/17 (0.7647) | 18/23 (0.7826) |
| model calls per task | 90/60 (1.5) | 36/24 (1.5) | 54/36 (1.5) |
| tool calls per task | 40/60 (0.6667) | 17/24 (0.7083) | 23/36 (0.6389) |
| retry frequency | 0/60 (0.0) | 0/24 (0.0) | 0/36 (0.0) |
| retries | 0 | 0 | 0 |
| prompt chars per call | 13770/90 (153.0) | 5508/36 (153.0) | 8262/54 (153.0) |
| schema chars per call | 43200/90 (480.0) | 17280/36 (480.0) | 25920/54 (480.0) |
| context chars per call | 221369/90 (2459.6556) | 91878/36 (2552.1667) | 129491/54 (2397.9815) |
| repeated tool blocks | 0 | 0 | 0 |
| reported usage calls | 0 | 0 | 0 |
| reported prompt tokens | unreported | unreported | unreported |
| reported completion tokens | unreported | unreported | unreported |
| latency ms | p50 0.90, p95 3.47 (n=60) | p50 0.92, p95 3.68 (n=24) | p50 0.90, p95 3.37 (n=36) |
