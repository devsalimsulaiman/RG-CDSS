"""
verify_extras.py  --  verification harness for the RG-CDSS reference implementation (v1.5.0).

    python verify_extras.py                  full run (sections 1-6), as reported in the manuscript
    python verify_extras.py --quick          smaller n for a fast smoke check (NOT for reporting)
    python verify_extras.py --json out.json  also write every number to a machine-readable file
    python verify_extras.py --no-latency     skip section 4 (timing)

Sections 1-4 print exactly the same quantities as v1.4.0 (seed 11), so the archived logs in
results/v1.4.0_latency_logs/ remain directly comparable. Sections 2b, 5 and 6 are new in v1.5.0.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import datetime, timezone

from rgcdss import __version__
from rgcdss.algorithms import run_algorithm_2
from rgcdss.latency import environment_info, environment_sentence, measure, summarise
from rgcdss.mutation import CHECKS, mutation_analysis, unmutated_baseline
from rgcdss.scenarios import get_scenario_registry
from rgcdss.verification import (b2_order_sensitivity, baseline_table, canonical_conformance, run_fuzz,
                                 safety_first_violations)


def _dist(d):
    order = ["PRIMARY_VERIFIED", "SUBSTITUTION_CANDIDATES", "CRISIS_ESCALATION"]
    n = sum(d.values()) or 1
    return " | ".join(f"{k} {d.get(k, 0)} ({100 * d.get(k, 0) / n:.1f}%)" for k in order)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--quick", action="store_true", help="smaller sample sizes (smoke check only)")
    ap.add_argument("--json", metavar="PATH", help="write all results to a JSON file")
    ap.add_argument("--no-latency", action="store_true", help="skip the timing section")
    ap.add_argument("--no-mutation", action="store_true", help="skip the mutation analysis")
    args = ap.parse_args(argv)

    n_fuzz = 2000 if args.quick else 20000
    n_mut = 500 if args.quick else 2000
    out = {"software_version": __version__, "run_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "quick": args.quick}
    reg = get_scenario_registry()
    print(f"RG-CDSS reference implementation v{__version__}" + ("   [QUICK MODE: not for reporting]" if args.quick else ""))
    print()

    print("== 1. Eq.(1) conformance on the 11 canonical scenarios + walkthrough ==")
    ok, total, failed = canonical_conformance()
    print(f"   {ok}/{total} conform" + (f"   FAILED: {failed}" if failed else "") + "\n")
    out["canonical"] = {"conform": ok, "total": total, "failed": failed}

    print(f"== 2. Randomised conformance (seed 11, {n_fuzz:,} cases each) ==")
    f1 = run_fuzz(n_fuzz, False, 11)
    f2 = run_fuzz(n_fuzz, True, 11)
    print(f"   finite telemetry only : {f1['violations'] + f1['lexicographic_set_mismatches']} violations")
    print(f"   + NaN/inf/1e9 payloads: {f2['violations'] + f2['lexicographic_set_mismatches']} violations")
    print("   2b. outcome coverage (new in v1.5.0): share of randomized cases per decision state")
    print(f"      finite   : {_dist(f1['status_counts'])}")
    print(f"      malformed: {_dist(f2['status_counts'])}")
    print(f"      cases with >= 2 ranked candidates: finite {sum(v for k, v in f1['candidate_counts'].items() if k >= 2)}, "
          f"malformed {sum(v for k, v in f2['candidate_counts'].items() if k >= 2)}")
    print()
    out["fuzz_v140"] = {"finite": f1, "malformed": f2}

    print("== 3. Baselines COMPUTED and judged against the Eq.(1) oracle (canonical scenarios A-K) ==")
    print(f"   {'scenario':<11}{'B1':>16}{'B2':>16}{'RG-CDSS':>16}")
    rows = baseline_table()
    cnt = {k: {"ACTIONABLE": 0, "NON-ACTIONABLE": 0, "NONE": 0, "ESCALATE": 0} for k in ("B1", "B2", "RG")}
    for r in rows:
        for key in ("B1", "B2", "RG"):
            cnt[key][r[key]] += 1
        print(f"   {r['scenario']:<11}{r['B1']:>16}{r['B2']:>16}{r['RG']:>16}")
    for key in cnt:
        print(f"   {key}: {cnt[key]}")
    print()
    out["baselines"] = {"rows": rows, "counts": cnt}

    if not args.no_latency:
        print("== 4. Algorithmic latency (one complete Algorithm 1-2 decision cycle = one run_algorithm_2 call) ==")
        print("   Timed: Safety_Gate + Algorithm 1 for every evaluated pathway + scoring + ranking + rejection log.")
        print("   NOT timed: Streamlit rendering, FHIR serialisation, disk I/O, network I/O. Single thread, perf_counter_ns.")
        it = reg["Walkthrough (Sec. IV-D)"]
        one = lambda: run_algorithm_2(it["patient"], it["primary_id"], it["dlkg"])  # noqa: E731
        h = summarise(measure(one, reps=2000, warmup=0))
        print(f"   4a headline (walkthrough, n = {h['n']}, no warm-up): median {h['median']:.3f} ms | p95 {h['p95']:.3f} ms | "
              f"max {h['max']:.3f} ms | mean {h['mean']:.3f} ms | sd {h['sd']:.3f} ms")
        pooled, per_case = [], {}
        reps = 2000 if args.quick else 10000
        for name, item in reg.items():
            fn = lambda item=item: run_algorithm_2(item["patient"], item["primary_id"], item["dlkg"])  # noqa: E731
            ts = measure(fn, reps=reps, warmup=500)
            pooled.extend(ts)
            per_case[name] = statistics.median(ts)
        p = summarise(pooled)
        print(f"   4b supplementary (12 canonical cases x {reps:,} reps after 500 warm-up, pooled n = {p['n']}): "
              f"median {p['median']:.3f} ms | p95 {p['p95']:.3f} ms | max {p['max']:.3f} ms | "
              f"per-case medians {min(per_case.values()):.3f}-{max(per_case.values()):.3f} ms")
        env = environment_info()
        print("   4c environment (paste into the manuscript):")
        print(f"      {environment_sentence(env)}")
        print("   Latency is machine-specific and not a deployment-performance guarantee. Latency is measured separately from the")
        print("   randomized conformance runs of sections 1-3.")
        print()
        out["latency"] = {"headline_4a": h, "supplementary_4b": p, "per_case_median_ms": per_case, "environment": env,
                          "definition": "per-decision computation time of one in-memory run_algorithm_2 call; excludes UI rendering, "
                                        "FHIR serialisation, disk and network I/O"}

    print("== 5. Additional checks (new in v1.5.0) ==")
    sf = safety_first_violations(n_fuzz // 10, 11, "balanced")
    print(f"   5a safety-first ordering (instrumented Algorithm 1; 12 canonical + {n_fuzz // 10:,} balanced cases): {sf} violations")
    b1f = run_fuzz(n_fuzz, False, 2026, "balanced")
    b2f = run_fuzz(n_fuzz, True, 2026, "balanced")
    print(f"   5b balanced generator (seed 2026, {n_fuzz:,} cases each): finite {b1f['violations'] + b1f['lexicographic_set_mismatches']} violations, "
          f"malformed {b2f['violations'] + b2f['lexicographic_set_mismatches']} violations")
    print(f"      finite   : {_dist(b1f['status_counts'])}")
    print(f"      malformed: {_dist(b2f['status_counts'])}")
    sens = b2_order_sensitivity()
    print("   5c B2 sensitivity to the order of the Alternative_To list (all orders enumerated):")
    for r in sens:
        if r["ACTIONABLE"] and (r["NON-ACTIONABLE"] or r["NONE"]):
            print(f"      {r['scenario']}: actionable in {r['ACTIONABLE']}/{r['orders']} orders, non-actionable in {r['NON-ACTIONABLE']}/{r['orders']}")
    lo = sum(1 for r in sens if r["ACTIONABLE"] == r["orders"])
    hi = sum(1 for r in sens if r["ACTIONABLE"] > 0)
    print(f"      B2 actionable count over A-K ranges from {lo} to {hi} depending on list order (reported value uses the shipped order)")
    print()
    out["additional"] = {"safety_first_violations": sf, "fuzz_balanced": {"finite": b1f, "malformed": b2f},
                         "b2_order_sensitivity": sens, "b2_actionable_range": [lo, hi]}

    if not args.no_mutation:
        print(f"== 6. Mutation analysis of the harness ({len(__import__('rgcdss.mutation', fromlist=['MUTANTS']).MUTANTS)} single-fault mutants, n = {n_mut:,} per randomized check) ==")
        base = unmutated_baseline(n_mut)
        print(f"   unmutated implementation passes all checks: {all(base.values())}")
        rows = mutation_analysis(n_mut)
        for r in rows:
            print(f"   {r['id']:<4} {'KILLED ' if r['killed'] else 'SURVIVED'}  by {','.join(r['killed_by']) or '-':<22} {r['fault']}")
        killed = sum(r["killed"] for r in rows)
        print(f"   killed {killed}/{len(rows)}   (checks: " + "; ".join(f"{k} {v}" for k, v in CHECKS.items()) + ")")
        print()
        out["mutation"] = {"baseline_passes": base, "rows": rows, "killed": killed, "total": len(rows), "n": n_mut}

    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=2, default=str)
        print(f"Results written to {args.json}")
    fails = bool(failed) or f1["violations"] or f2["violations"]
    return 1 if fails else 0


# pytest entry points (kept from v1.4.0 so that `pytest verify_extras.py` still works)
def test_eq1_conformance_all_scenarios():
    assert not canonical_conformance()[2]


def test_random_finite_inputs():
    r = run_fuzz(5000, malformed=False)
    assert r["violations"] == 0 and r["lexicographic_set_mismatches"] == 0


def test_random_malformed_telemetry_never_unlocks_mask():
    r = run_fuzz(5000, malformed=True)
    assert r["violations"] == 0 and r["lexicographic_set_mismatches"] == 0


if __name__ == "__main__":
    sys.exit(main())
