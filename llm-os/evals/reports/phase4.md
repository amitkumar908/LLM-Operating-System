# phase4 evaluation

Dataset v1, scripted-offline, 60 HTTP tasks.

| Metric | all | dev | held |
|---|---|---|---|
| standalone router precision | 34/35 (0.9714) | 14/14 (1.0) | 20/21 (0.9524) |
| standalone router recall | 34/34 (1.0) | 14/14 (1.0) | 20/20 (1.0) |
| completion | 60/60 (1.0) | 24/24 (1.0) | 36/36 (1.0) |
| precision | 34/35 (0.9714) | 14/14 (1.0) | 20/21 (0.9524) |
| recall | 34/34 (1.0) | 14/14 (1.0) | 20/20 (1.0) |
| f1 | 68/69 (0.9855) | 28/28 (1.0) | 40/41 (0.9756) |
| irrelevant | 1 | 0 | 1 |
| missed | 0 | 0 | 0 |
| selection observed | 58/60 (0.9667) | 23/24 (0.9583) | 35/36 (0.9722) |
| no tools exact | 29/30 (0.9667) | 12/12 (1.0) | 17/18 (0.9444) |
| mixed coverage | 6/6 (1.0) | 3/3 (1.0) | 3/3 (1.0) |
| error classification | 28/28 (1.0) | 12/12 (1.0) | 16/16 (1.0) |
| grounded | 19/19 (1.0) | 7/7 (1.0) | 12/12 (1.0) |
| abstention | 5/5 (1.0) | 2/2 (1.0) | 3/3 (1.0) |
| permission enforced | 4/4 (1.0) | 2/2 (1.0) | 2/2 (1.0) |
| successful tool calls | 28/40 (0.7) | 11/17 (0.6471) | 17/23 (0.7391) |
| valid tool calls | 31/40 (0.775) | 13/17 (0.7647) | 18/23 (0.7826) |
| model calls per task | 91/60 (1.5167) | 36/24 (1.5) | 55/36 (1.5278) |
| tool calls per task | 30/60 (0.5) | 12/24 (0.5) | 18/36 (0.5) |
| retry frequency | 6/60 (0.1) | 2/24 (0.0833) | 4/36 (0.1111) |
| retries | 6 | 2 | 4 |
| prompt chars per call | 13013/91 (143.0) | 5148/36 (143.0) | 7865/55 (143.0) |
| schema chars per call | 18105/91 (198.956) | 7469/36 (207.4722) | 10636/55 (193.3818) |
| context chars per call | 34765/91 (382.033) | 12232/36 (339.7778) | 22533/55 (409.6909) |
| repeated tool blocks | 0 | 0 | 0 |
| reported usage calls | 0 | 0 | 0 |
| reported prompt tokens | unreported | unreported | unreported |
| reported completion tokens | unreported | unreported | unreported |
| latency ms | p50 1.37, p95 77.39 (n=60) | p50 1.62, p95 62.56 (n=24) | p50 1.25, p95 79.18 (n=36) |
