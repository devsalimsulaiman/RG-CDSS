# Automated 1,100-case benchmark (software version 1.6.1, run 2026-12-02)

`python run_benchmark.py` (seed 2027, 100 cases per scenario class A–K). Code: `rgcdss/benchmark.py`, `run_benchmark.py`.
Decision logic (`safety.py`, `algorithms.py`, scenarios, tiers) is unchanged from 1.5.0/1.6.0.

## What was run
The automated part of the benchmark pre-specified in manuscript Section V-B / 5.2. Each case keeps the defining perturbation of
its class (A stock-out; B linezolid DDI; C penicillin cross-allergy; D renal impairment; E compound polypharmacy; F stale
telemetry; G no infusion pump; H undocumented allergy status; I total stock-out; J corrupt payload; K negative control) and
randomizes patient age, sex, MAP, lactate, SOFA, eGFR, ALT, QTc, IV access, unrelated co-medication and allergies, stock levels,
telemetry ages and the order of the Alternative_To lists. B2 is evaluated on that permuted order.

## What was NOT run
* Pharmacist adjudication. The reference standard is Eq. (1) evaluated by the independent oracle under the pinned, illustrative
  rule table; RG-CDSS agrees with it by construction, so its 100% is a fidelity check. The informative numbers are the baselines'.
* Baseline B3 (LLM / RAG): not implemented.

## Results (`benchmark_run.txt`, `benchmark_summary.json`, `cases.csv`)
| System | Actionable | 95% CI (Clopper–Pearson) | Failures |
|---|---|---|---|
| RG-CDSS | 1,100 / 1,100 | 99.7–100% | none; 0 escalations among the 443 cases with a non-empty P_act |
| B1 (always p0) | 100 / 1,100 (9.1%) | 7.5–10.9% | 900 safe but non-executable, 100 UNKNOWN (class H) |
| B2 (first in-stock) | 335 / 1,100 (30.5%) | 27.7–33.3% | 265 UNSAFE, 100 UNKNOWN, 188 non-executable, 212 no output and no escalation |

Actionable = a pathway in P_act, or (RG-CDSS only, which issues an explicit escalation) escalation when P_act is empty.
A baseline that returns nothing is counted as "no output", not as an escalation, as in manuscript Table 1.
Re-running with the same seed gives identical rows (checked inside `run_benchmark.py`).
