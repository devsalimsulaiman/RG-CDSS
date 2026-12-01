# v1.5.0 per-decision computation time, five runs (manuscript Table V)

Laptop: Intel Core i7-6500U @ 2.50 GHz, 12 GB RAM, Windows 11 (build 22621), Python 3.13.2, NumPy 2.5.5, pandas 3.1.1, NetworkX 3.7. 2026-12-01.
Run 1 = `verify_extras_run.txt`; runs 2–5 = `latency_runs2-5.txt`.

| Run | Walkthrough median (ms) | p95 (ms) | Max (ms) | Mean ± SD (ms) | 12-case pooled median (ms) | 12-case p95 (ms) | 12-case max (ms) | Per-case medians (ms) |
|---|---|---|---|---|---|---|---|---|
| 1 | 0.075 | 0.145 | 0.229 | 0.097 ± 0.030 | 0.057 | 0.125 | 0.269 | 0.033–0.089 |
| 2 | 0.076 | 0.077 | 0.125 | 0.076 ± 0.003 | 0.058 | 0.081 | 0.600 | 0.032–0.080 |
| 3 | 0.071 | 0.076 | 0.145 | 0.072 ± 0.003 | 0.058 | 0.077 | 0.334 | 0.033–0.075 |
| 4 | 0.075 | 0.126 | 0.220 | 0.090 ± 0.024 | 0.069 | 0.127 | 1.152 | 0.035–0.078 |
| 5 | 0.071 | 0.073 | 0.139 | 0.072 ± 0.006 | 0.059 | 0.078 | 0.663 | 0.033–0.075 |
| **Reported** | **0.075** (median of run medians) | 0.073–0.145 | 0.125–0.229 | – | 0.057–0.069 | 0.077–0.127 | 0.269–1.152 | 0.032–0.089 |

Historical: five v1.4.0 runs on the same laptop gave a median of run medians of 0.070 ms (`../v1.4.0_latency_logs/`).
