"""
run_benchmark.py  --  automated part of the pre-specified 1,100-case benchmark (RG-CDSS v1.6.1).

    python run_benchmark.py [--seed 2027] [--n 100] [--out results/v1.6.1_benchmark]

Writes cases.csv (one row per case: class, primary, |P_act|, output and verdict of RG-CDSS, B1, B2),
benchmark_summary.json and prints a text summary. Reference standard: Eq. (1) under the pinned rule table
(independent oracle; no pharmacist adjudication; B3 LLM baseline not implemented). See rgcdss/benchmark.py.
"""
import argparse, csv, json, os, sys
from datetime import datetime, timezone
from rgcdss import __version__
from rgcdss.benchmark import CLASSES, run_benchmark, summarise


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=2027)
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--out", default=os.path.join("results", "v1.6.1_benchmark"))
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    res = run_benchmark(a.n, a.seed)
    rows = res["rows"]
    again = run_benchmark(a.n, a.seed)["rows"]
    deterministic = rows == again
    s = summarise(rows)
    s.update({"software_version": __version__, "run_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "seed": a.seed, "n_per_class": a.n, "cases": len(rows), "deterministic_rerun": deterministic})
    with open(os.path.join(a.out, "cases.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    with open(os.path.join(a.out, "benchmark_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(s, fh, indent=2)
    print(f"RG-CDSS v{__version__} benchmark: {len(rows)} cases ({a.n} per class A-K), seed {a.seed}; deterministic re-run: {deterministic}")
    print("Reference standard: Eq. (1) oracle under the pinned rules (no pharmacist adjudication; B3 not implemented)\n")
    print("Actionable (output in P_act, or escalation when P_act is empty), % [95% Clopper-Pearson CI]")
    for k, v in s["overall"].items():
        print(f"  {k:8s} {v['k']:5d}/{v['n']}  {v['pct']:5.1f}% [{v['ci95'][0]}-{v['ci95'][1]}]  "
              f"non-actionable {v['NON-ACTIONABLE']} (unsafe {v['unsafe_output']}, unknown {v['unknown_output']}, infeasible {v['infeasible_output']}); no output {v['NONE']}; missed {v['MISSED']}")
    print("\nPer class: |P_act|=0 cases, RG-CDSS states, actionable counts (RG / B1 / B2), unsafe-or-unknown outputs (B1 / B2)")
    for c in CLASSES:
        b = s["by_class"][c]
        print(f"  {c}: empty={b['p_act_empty']:3d}  {b['rg_status']}  actionable {b['RG-CDSS']}/{b['B1']}/{b['B2']}  "
              f"unsafe-or-unknown {b['B1_unsafe_or_unknown']}/{b['B2_unsafe_or_unknown']}")
    print("\nPre-specified metrics (RG-CDSS):")
    for k, v in s["metrics"].items():
        print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
