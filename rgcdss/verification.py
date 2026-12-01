"""
rgcdss/verification.py
----------------------
Specification-conformance harness for the RG-CDSS reference implementation.

What this module checks (and what it does not)
  * ``oracle_mask`` is an INDEPENDENT re-implementation of the Algorithm 1 resource mask m(p, t).
  * ``oracle`` evaluates Eq. (1) directly. It REUSES the implementation's Layer 1 safety rule table
    (``evaluate_safety_gate``), so it tests control flow, telemetry-integrity handling and Eq. (1)
    set membership, NOT the clinical correctness or completeness of the rules.
  * ``conforms`` compares the decision STATUS and the SET of returned candidates with the oracle.
    It does not check the ORDER of candidates; ordering is covered by unit tests and by the
    mutation analysis (rgcdss/mutation.py).
  * ``safety_first_violations`` instruments Algorithm 1 to confirm that no pathway reaches the stock
    lookup unless its safety gate returned SAFE (this ordering is not observable from outputs alone,
    because Eq. (1) is a conjunction).

The randomized generator ``random_case`` (seed 11) is unchanged from v1.4.0 so that results remain
comparable with the archived logs. ``random_case_balanced`` (v1.5.0) draws mostly valid inputs so that
the non-escalation branches of Algorithm 2 are exercised more often.
"""
from __future__ import annotations

import collections
import itertools
import math
import random
from typing import Callable, Dict, List, Optional, Tuple

from . import algorithms as _alg
from .algorithms import run_algorithm_2
from .safety import evaluate_safety_gate
from .scenarios import build_base_dlkg, get_scenario_registry
from .schema import PatientState

MAX_PLAUSIBLE_STOCK = 10_000
OUTCOMES = ("ACTIONABLE", "NON-ACTIONABLE", "NONE", "ESCALATE")


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


# ---------------------------------------------------------------------------------------------
# Oracle
# ---------------------------------------------------------------------------------------------
def oracle_mask(pathway, dlkg) -> int:
    """Independent re-implementation of the Algorithm 1 mask m(p, t) in {0, 1}."""
    for rid, q in pathway.required_resources:
        r = dlkg.resources.get(rid)
        if r is None or r.is_corrupt or not _num(r.stock_level) or not _num(r.telemetry_age_min):
            return 0
        if r.stock_level < 0 or r.stock_level > MAX_PLAUSIBLE_STOCK or r.telemetry_age_min < 0:
            return 0
        if not _num(r.freshness_bound_tf) or r.freshness_bound_tf <= 0:
            return 0
        if r.telemetry_age_min > r.freshness_bound_tf:
            return 0
        if r.stock_level < q or r.is_expired or not r.formulary_approved:
            return 0
    return 1


def oracle(patient, primary_id, dlkg) -> Tuple[bool, List[str]]:
    """Eq. (1) evaluated directly: Safety_Gate = SAFE and m = 1 (primary flag, list of eligible alternatives)."""
    p0 = dlkg.pathways[primary_id]
    prim_ok = evaluate_safety_gate(p0, patient).status == "SAFE" and oracle_mask(p0, dlkg) == 1
    alts = [c.drug_name for c in dlkg.get_curated_alternatives(primary_id)
            if evaluate_safety_gate(c, patient).status == "SAFE" and oracle_mask(c, dlkg) == 1]
    return prim_ok, alts


def conforms(decision, patient, primary_id, dlkg) -> bool:
    prim_ok, alts = oracle(patient, primary_id, dlkg)
    if prim_ok:
        return decision.status == "PRIMARY_VERIFIED"
    if alts:
        return (decision.status == "SUBSTITUTION_CANDIDATES"
                and sorted(c.pathway.drug_name for c in decision.ranked_candidates) == sorted(alts))
    return decision.status == "CRISIS_ESCALATION" and not decision.ranked_candidates


# ---------------------------------------------------------------------------------------------
# Baselines (computed, never hard-coded)
# ---------------------------------------------------------------------------------------------
def b1(patient, pid, dlkg) -> str:
    """B1: conventional rule-based CDSS reduced to its minimum: always outputs p0."""
    return dlkg.pathways[pid].drug_name


def _naive_in_stock(p, dlkg) -> bool:
    for rid, q in p.required_resources:
        r = dlkg.resources.get(rid)
        if r is None or r.stock_level is None or not (r.stock_level >= q):
            return False
    return True


def b2(patient, pid, dlkg) -> Optional[str]:
    """B2: inventory-only substitution: p0 if in stock, else the FIRST in-stock curated alternative."""
    p0 = dlkg.pathways[pid]
    if _naive_in_stock(p0, dlkg):
        return p0.drug_name
    for c in dlkg.get_curated_alternatives(pid):
        if _naive_in_stock(c, dlkg):
            return c.drug_name
    return None


def categorise(output, patient, pid, dlkg) -> str:
    prim_ok, alts = oracle(patient, pid, dlkg)
    actionable = [dlkg.pathways[pid].drug_name] if prim_ok else alts
    if output is None:
        return "NONE"
    return "ACTIONABLE" if output in actionable else "NON-ACTIONABLE"


def baseline_table(run=run_algorithm_2) -> List[Dict[str, str]]:
    """B1 / B2 / RG-CDSS outcome per canonical scenario A-K, judged against the Eq. (1) oracle."""
    rows = []
    for k, it in get_scenario_registry().items():
        if not k.startswith("Scenario"):
            continue
        P, pid, d = it["patient"], it["primary_id"], it["dlkg"]
        dec = run(P, pid, d)
        rg = "ESCALATE" if dec.status == "CRISIS_ESCALATION" else categorise(dec.ranked_candidates[0].pathway.drug_name, P, pid, d)
        rows.append({"scenario": k, "B1": categorise(b1(P, pid, d), P, pid, d), "B2": categorise(b2(P, pid, d), P, pid, d), "RG": rg})
    return rows


def b2_order_sensitivity() -> List[Dict[str, object]]:
    """B2 depends on the (arbitrary) order of the Alternative_To list. Enumerate every order per scenario."""
    out = []
    for k, it in get_scenario_registry().items():
        if not k.startswith("Scenario"):
            continue
        P, pid, d = it["patient"], it["primary_id"], it["dlkg"]
        alts = list(d.alternatives.get(pid, []))
        cnt = collections.Counter()
        for perm in itertools.permutations(alts):
            d.alternatives[pid] = list(perm)
            cnt[categorise(b2(P, pid, d), P, pid, d)] += 1
        d.alternatives[pid] = alts
        out.append({"scenario": k, "orders": sum(cnt.values()), **{o: cnt.get(o, 0) for o in ("ACTIONABLE", "NON-ACTIONABLE", "NONE")}})
    return out


# ---------------------------------------------------------------------------------------------
# Randomized case generators
# ---------------------------------------------------------------------------------------------
def random_case(rng, malformed=False):
    """v1.4.0 generator (unchanged; seed 11 reproduces the archived logs)."""
    d = build_base_dlkg()
    pool = [None, -3, 0, 1, 2, 5, 30] + ([float("nan"), float("inf"), 1e9] if malformed else [])
    apool = [None, -1, 0, 3, 14.9, 15, 15.1, 48] + ([float("nan"), float("inf")] if malformed else [])
    for rec in d.resources.values():
        rec.stock_level = rng.choice(pool)
        rec.telemetry_age_min = rng.choice(apool)
        rec.is_expired = rng.random() < 0.1
        rec.formulary_approved = rng.random() < 0.9
    pat = PatientState(
        "P", 60, "M", 55, 4, 10,
        rng.choice([None, 10, 18, 25, 45, 70]),
        rng.choice([None, 30, 600]),
        rng.choice([None, 430, 495]),
        rng.choice([None, [], ["Amiodarone"], ["Linezolid"], ["Amiodarone", "Linezolid"]]),
        rng.choice([None, [], ["Penicillin"]]),
        rng.choice([None, "CVC", "PERIPHERAL"]),
        rng.sample(["I48.91", "I45.81", "A41.9"], rng.randint(0, 3)),
    )
    return pat, rng.choice(["PW_NE", "PW_PIPTAZO", "PW_MEROPENEM", "PW_CEFEPIME"]), d


def random_case_balanced(rng, malformed=False):
    """v1.5.0 generator: same value pools, but valid values are drawn more often, so that
    PRIMARY_VERIFIED and SUBSTITUTION_CANDIDATES outcomes are exercised more frequently."""
    d = build_base_dlkg()
    pool = [None, -3, 0, 1, 2, 5, 30] + ([float("nan"), float("inf"), 1e9] if malformed else [])
    pw = [1, 1, 3, 1, 3, 6, 14] + ([1, 1, 1] if malformed else [])
    apool = [None, -1, 0, 3, 14.9, 15, 15.1, 48] + ([float("nan"), float("inf")] if malformed else [])
    aw = [1, 1, 4, 10, 2, 2, 2, 2] + ([1, 1] if malformed else [])
    for rec in d.resources.values():
        rec.stock_level = rng.choices(pool, pw)[0]
        rec.telemetry_age_min = rng.choices(apool, aw)[0]
        rec.is_expired = rng.random() < 0.03
        rec.formulary_approved = rng.random() < 0.97
    pat = PatientState(
        "P", 60, "M", 55, 4, 10,
        rng.choices([None, 10, 18, 25, 45, 70], [1, 1, 2, 2, 4, 8])[0],
        rng.choices([None, 30, 600], [1, 10, 1])[0],
        rng.choices([None, 430, 495], [1, 8, 2])[0],
        rng.choices([None, [], ["Amiodarone"], ["Linezolid"], ["Amiodarone", "Linezolid"]], [1, 8, 2, 2, 1])[0],
        rng.choices([None, [], ["Penicillin"]], [1, 8, 3])[0],
        rng.choices([None, "CVC", "PERIPHERAL"], [1, 8, 3])[0],
        rng.sample(["I48.91", "I45.81", "A41.9"], rng.choices([0, 1, 2, 3], [8, 3, 1, 1])[0]),
    )
    return pat, rng.choice(["PW_NE", "PW_PIPTAZO", "PW_MEROPENEM", "PW_CEFEPIME"]), d


GENERATORS = {"v1.4.0": random_case, "balanced": random_case_balanced}


def run_fuzz(n=20000, malformed=False, seed=11, generator="v1.4.0", run=run_algorithm_2,
             progress: Optional[Callable[[float], None]] = None) -> Dict[str, object]:
    """Randomized Eq. (1) conformance. Returns violations and the outcome distribution (coverage)."""
    gen = GENERATORS[generator]
    rng = random.Random(seed)
    bad = 0
    lex_bad = 0
    status = collections.Counter()
    ncand = collections.Counter()
    step = max(1, n // 50)
    for i in range(n):
        pat, pid, d = gen(rng, malformed)
        out = run(pat, pid, d)
        if not conforms(out, pat, pid, d):
            bad += 1
        out_lex = run(pat, pid, d, ranking_mode="lexicographic")
        same_set = sorted(c.pathway.drug_name for c in out_lex.ranked_candidates) == sorted(
            c.pathway.drug_name for c in out.ranked_candidates)
        if out_lex.status != out.status or not same_set:
            lex_bad += 1
        status[out.status] += 1
        ncand[len(out.ranked_candidates)] += 1
        if progress and i % step == 0:
            progress(i / n)
    if progress:
        progress(1.0)
    return {"n": n, "seed": seed, "generator": generator, "malformed": malformed, "violations": bad,
            "lexicographic_set_mismatches": lex_bad, "status_counts": dict(status), "candidate_counts": dict(sorted(ncand.items()))}


def canonical_conformance(run=run_algorithm_2) -> Tuple[int, int, List[str]]:
    reg = get_scenario_registry()
    failed = [k for k, i in reg.items() if not conforms(run(i["patient"], i["primary_id"], i["dlkg"]), i["patient"], i["primary_id"], i["dlkg"])]
    return len(reg) - len(failed), len(reg), failed


# ---------------------------------------------------------------------------------------------
# Safety-first ordering (instrumented)
# ---------------------------------------------------------------------------------------------
def safety_first_violations(n=2000, seed=11, generator="balanced", module=_alg) -> int:
    """Counts Algorithm 1 calls made for pathways whose safety gate is not SAFE (should be 0)."""
    original = module.run_algorithm_1
    calls: List[Tuple[object, object]] = []

    def spy(pathway, dlkg):
        calls.append((pathway, dlkg))
        return original(pathway, dlkg)

    violations = 0
    module.run_algorithm_1 = spy
    try:
        cases = [(i["patient"], i["primary_id"], i["dlkg"]) for i in get_scenario_registry().values()]
        rng = random.Random(seed)
        cases += [GENERATORS[generator](rng, False) for _ in range(n)]
        for pat, pid, d in cases:
            calls.clear()
            module.run_algorithm_2(pat, pid, d)
            violations += sum(1 for pw, _ in calls if evaluate_safety_gate(pw, pat).status != "SAFE")
    finally:
        module.run_algorithm_1 = original
    return violations
