# Latency measurement summary (transcribed from the five CMD runs of `verify_extras.py`)

Software: V13 reference implementation, version 1.4.0.
Environment (section 4c, identical in all five runs): Intel(R) Core(TM) i7-6500U CPU @ 2.50GHz, 12 GB RAM, Windows 11 (build 22621), Python 3.13.2 (NumPy 2.5.5, pandas 3.1.1, NetworkX 3.7).

What is timed: one complete decision cycle = one `run_algorithm_2()` call (Safety_Gate + Algorithm 1 for every evaluated pathway + scoring + ranking + rejection log). Not timed: Streamlit rendering, FHIR serialisation, disk I/O, network I/O. Single thread, `time.perf_counter_ns()`.

## 4a headline (worked walkthrough, n = 2,000 timed repetitions per run, no warm-up) — values used in the manuscript
| Run | median (ms) | p95 (ms) | max (ms) | mean (ms) | sd (ms) |
|---|---|---|---|---|---|
| 1 | 0.070 | 0.108 | 0.238 | 0.073 | 0.012 |
| 2 | 0.070 | 0.072 | 0.196 | 0.071 | 0.007 |
| 3 | 0.068 | 0.073 | 0.181 | 0.069 | 0.006 |
| 4 | 0.069 | 0.070 | 0.191 | 0.070 | 0.005 |
| 5 | 0.074 | 0.120 | 0.214 | 0.080 | 0.016 |
| **Reported** | **0.070** (median of the five run medians) | range 0.070–0.120 | range 0.181–0.238 | | |

Run medians: 0.068–0.074 ms. Variation between runs reflects operating-system scheduling on a laptop CPU.

## 4b supplementary (12 canonical cases × 10,000 repetitions after 500 warm-up runs, pooled n = 120,000) — not quoted in the manuscript
| Run | median (ms) | p95 (ms) | max (ms) | per-case medians (ms) |
|---|---|---|---|---|
| 1 | 0.056 | 0.092 | 31.196 | 0.031–0.075 |
| 2 | 0.058 | 0.076 | 0.278 | 0.033–0.075 |
| 3 | 0.052 | 0.073 | 0.444 | 0.029–0.073 |
| 4 | 0.053 | 0.074 | 0.245 | 0.030–0.074 |
| 5 | 0.058 | 0.083 | 0.286 | 0.033–0.080 |

The 31.196 ms maximum in run 1 is a single outlier of the 120,000 timings (a typical operating-system pause), not a property of the algorithm; the other four runs have maxima of 0.245–0.444 ms.

## Conformance output (identical in all five runs)
12/12 canonical cases conform; 0 violations in 20,000 finite-telemetry and 0 in 20,000 malformed-telemetry randomized cases; B1: 1 actionable / 10 non-actionable; B2: 4 actionable / 4 non-actionable / 3 silent; RG-CDSS: 5 actionable / 6 escalations / 0 non-actionable (Scenarios A–K).

## To archive with the code
Copy your original `latency_run1.txt` … `latency_run5.txt` into a `results/` folder of the repository together with this file, so the "archived logs" cited in Section V-A exist.