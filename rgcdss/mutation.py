"""
rgcdss/mutation.py
------------------
Mutation analysis of the verification harness (v1.5.0).

Each mutant injects ONE deliberate fault into a copy of rgcdss/algorithms.py or rgcdss/safety.py
(the installed package is never modified). The full set of checks is then run against the mutant.
A mutant is "killed" when at least one check fails. A surviving mutant shows a fault that the harness
cannot see; an "equivalent" mutant changes the code but not any observable output.

Checks
  C1  Eq. (1) conformance on the 12 canonical cases
  C2  randomized conformance, v1.4.0 generator, finite telemetry (seed 11)
  C3  randomized conformance, v1.4.0 generator, malformed telemetry (seed 11)
  C4  randomized conformance, balanced generator, finite + malformed telemetry (seed 2026)
  C5  instrumented safety-first ordering check (no stock lookup for a non-SAFE pathway)
  C6  worked-walkthrough ranking and exact scores (Vasopressin 0.947 #1, Epinephrine 0.657 #2)
  C7  lexicographic ranking orders by tier (unit test from test_invariants.py)
  C8  audit reasons of Table I: Scenario J is rejected by the integrity guard (MISSING_OR_CORRUPT_TELEMETRY)
      and Scenario F by the freshness check (STALE_TELEMETRY_EXCEEDS_Tf)

Note: the safety-gate mutants are judged against the UNMUTATED rule table, i.e. they measure whether
the harness notices a change in the gate logic, not whether the rules are clinically correct.
"""
from __future__ import annotations

import sys
import types
from pathlib import Path
from typing import Callable, Dict, List, Optional

from . import verification as V
from .scenarios import get_scenario_registry

_PKG = Path(__file__).resolve().parent

MUTANTS: List[Dict[str, str]] = [
    # --- Algorithm 1 (Layer 2 resource mask) -------------------------------------------------
    {"id": "A1", "file": "algorithms.py", "what": "Freshness check removed (stale feeds accepted)",
     "old": "if rec.telemetry_age_min > rec.freshness_bound_tf:", "new": "if False:"},
    {"id": "A2", "file": "algorithms.py", "what": "Freshness boundary off by one (age = T_f treated as stale)",
     "old": "if rec.telemetry_age_min > rec.freshness_bound_tf:", "new": "if rec.telemetry_age_min >= rec.freshness_bound_tf:"},
    {"id": "A3", "file": "algorithms.py", "what": "Finite-number guard on stock removed (NaN accepted)",
     "old": "or not _is_valid_number(rec.stock_level)", "new": "or rec.stock_level is None"},
    {"id": "A4", "file": "algorithms.py", "what": "Negative-stock guard removed",
     "old": "or rec.stock_level < 0\n", "new": "\n"},
    {"id": "A5", "file": "algorithms.py", "what": "Plausibility cap (MAX_PLAUSIBLE_STOCK) removed",
     "old": "or rec.stock_level > MAX_PLAUSIBLE_STOCK", "new": ""},
    {"id": "A6", "file": "algorithms.py", "what": "Batch-expiry check removed",
     "old": "or rec.is_expired ", "new": ""},
    {"id": "A7", "file": "algorithms.py", "what": "Formulary check removed",
     "old": "or not rec.formulary_approved:", "new": ":"},
    # --- Algorithm 2 (safety-first substitution, ranking, escalation) -------------------------
    {"id": "A8", "file": "algorithms.py", "what": "UNKNOWN candidates treated as SAFE",
     "old": 'if s_c.status != "SAFE":', "new": 'if s_c.status == "UNSAFE":'},
    {"id": "A9", "file": "algorithms.py", "what": "Primary returned without its resource check",
     "old": "if res0.mask_m == 1:", "new": "if True:"},
    {"id": "A10", "file": "algorithms.py", "what": "No abstention: empty candidate set returned as substitution",
     "old": "    if c_valid:\n", "new": "    if True:\n"},
    {"id": "A11", "file": "algorithms.py", "what": "Stock looked up BEFORE the safety gate (ordering fault)",
     "old": "s_c = evaluate_safety_gate(cand, patient)", "new": "_pre = run_algorithm_1(cand, dlkg); s_c = evaluate_safety_gate(cand, patient)"},
    {"id": "A12", "file": "algorithms.py", "what": "Weighted ranking order inverted",
     "old": "c_valid.sort(key=lambda x: (x.score, x.g_rank, x.f_norm, _icu(x)), reverse=True)",
     "new": "c_valid.sort(key=lambda x: (x.score, x.g_rank, x.f_norm, _icu(x)), reverse=False)"},
    {"id": "A13", "file": "algorithms.py", "what": "Eq. (3) weights w2 and w3 swapped",
     "old": "score_c = round(w1 * cand.guideline_rank_g + w2 * s_c.s_margin + w3 * res_c.f_norm, 3)",
     "new": "score_c = round(w1 * cand.guideline_rank_g + w3 * s_c.s_margin + w2 * res_c.f_norm, 3)"},
    # --- Safety gate (Layer 1) ----------------------------------------------------------------
    {"id": "S1", "file": "safety.py", "what": "Major DDI gate disabled",
     "old": "if (drug_key, med_key) in MAJOR_DDI_RULES:", "new": "if False:"},
    {"id": "S2", "file": "safety.py", "what": "Undocumented allergy status no longer yields UNKNOWN",
     "old": "if patient.allergies is None:", "new": "if False:"},
    {"id": "S3", "file": "safety.py", "what": "Cross-allergy rule disabled",
     "old": "if allergy_key in CROSS_ALLERGY_RULES and drug_key in CROSS_ALLERGY_RULES[allergy_key]:", "new": "if False:"},
    {"id": "S4", "file": "safety.py", "what": "Renal (eGFR) limit disabled",
     "old": "if patient.egfr < pathway.min_egfr:", "new": "if False:"},
    {"id": "S5", "file": "safety.py", "what": "QTc ceiling raised by 100 ms",
     "old": "patient.qtc_ms > MAX_SAFE_QTC_MS", "new": "patient.qtc_ms > MAX_SAFE_QTC_MS + 100"},
]

CHECKS = {
    "C1": "Canonical cases (12)",
    "C2": "Random, v1.4.0 generator, finite",
    "C3": "Random, v1.4.0 generator, malformed",
    "C4": "Random, balanced generator",
    "C5": "Safety-first ordering (instrumented)",
    "C6": "Walkthrough ranking and scores",
    "C7": "Lexicographic tier ordering",
    "C8": "Audit reason codes (Scenarios F, J)",
}


def _load(name: str, source: str, overrides: Optional[Dict[str, object]] = None) -> types.ModuleType:
    mod = types.ModuleType(f"rgcdss._mutant_{name}")
    mod.__package__ = "rgcdss"
    mod.__file__ = str(_PKG / f"_mutant_{name}.py")
    sys.modules[mod.__name__] = mod  # dataclasses resolve annotations through sys.modules
    exec(compile(source, mod.__file__, "exec"), mod.__dict__)  # noqa: S102 - local, author-controlled source
    for k, v in (overrides or {}).items():
        setattr(mod, k, v)
    return mod


def build_mutant(m: Dict[str, str]) -> types.ModuleType:
    """Returns an algorithms-like module object containing the injected fault."""
    src_alg = (_PKG / "algorithms.py").read_text(encoding="utf-8")
    if m["file"] == "algorithms.py":
        assert src_alg.count(m["old"]) >= 1, f"mutation target not found for {m['id']}"
        return _load(m["id"], src_alg.replace(m["old"], m["new"], 1))
    src_saf = (_PKG / "safety.py").read_text(encoding="utf-8")
    assert src_saf.count(m["old"]) >= 1, f"mutation target not found for {m['id']}"
    saf = _load(m["id"] + "_safety", src_saf.replace(m["old"], m["new"], 1))
    return _load(m["id"], src_alg, {"evaluate_safety_gate": saf.evaluate_safety_gate})


def _walkthrough_ok(mod) -> bool:
    it = get_scenario_registry()["Walkthrough (Sec. IV-D)"]
    d = mod.run_algorithm_2(it["patient"], it["primary_id"], it["dlkg"])
    if d.status != "SUBSTITUTION_CANDIDATES" or len(d.ranked_candidates) != 2:
        return False
    r1, r2 = d.ranked_candidates
    return (r1.pathway.drug_name, r2.pathway.drug_name) == ("Vasopressin", "Epinephrine") and \
        abs(r1.score - 0.947) < 1e-3 and abs(r2.score - 0.657) < 1e-3


def _lexicographic_ok(mod) -> bool:
    it = get_scenario_registry()["Scenario A"]
    dlkg, pat, pid = it["dlkg"], it["patient"], it["primary_id"]
    dlkg.resources["RES_VASO"].telemetry_age_min = 14.0
    dlkg.resources["RES_EPI"].telemetry_age_min = 0.0
    w = (0.1, 0.1, 0.8)
    a = mod.run_algorithm_2(pat, pid, dlkg, weights=w, ranking_mode="weighted")
    b = mod.run_algorithm_2(pat, pid, dlkg, weights=w, ranking_mode="lexicographic")
    return bool(a.ranked_candidates) and bool(b.ranked_candidates) and \
        a.ranked_candidates[0].pathway.drug_name == "Epinephrine" and b.ranked_candidates[0].pathway.drug_name == "Vasopressin"


def _reasons_ok(mod) -> bool:
    reg = get_scenario_registry()
    for key, code in (("Scenario J", "MISSING_OR_CORRUPT_TELEMETRY"), ("Scenario F", "STALE_TELEMETRY_EXCEEDS_Tf")):
        it = reg[key]
        d = mod.run_algorithm_2(it["patient"], it["primary_id"], it["dlkg"])
        if not d.rejection_log or any(r["reason"] != code for r in d.rejection_log):
            return False
    return True


def run_checks(mod, n: int = 2000) -> Dict[str, bool]:
    """True = check passed. Exceptions count as a failed check."""
    def safe(fn: Callable[[], bool]) -> bool:
        try:
            return bool(fn())
        except Exception:  # noqa: BLE001 - a crashing mutant is a killed mutant
            return False

    run = mod.run_algorithm_2
    return {
        "C1": safe(lambda: not V.canonical_conformance(run)[2]),
        "C2": safe(lambda: V.run_fuzz(n, False, 11, "v1.4.0", run)["violations"] == 0),
        "C3": safe(lambda: V.run_fuzz(n, True, 11, "v1.4.0", run)["violations"] == 0),
        "C4": safe(lambda: V.run_fuzz(n, False, 2026, "balanced", run)["violations"] == 0
                   and V.run_fuzz(n, True, 2026, "balanced", run)["violations"] == 0),
        "C5": safe(lambda: V.safety_first_violations(min(n, 2000), 11, "balanced", module=mod) == 0),
        "C6": safe(lambda: _walkthrough_ok(mod)),
        "C7": safe(lambda: _lexicographic_ok(mod)),
        "C8": safe(lambda: _reasons_ok(mod)),
    }


def mutation_analysis(n: int = 2000, progress: Optional[Callable[[float, str], None]] = None) -> List[Dict[str, object]]:
    rows = []
    for i, m in enumerate(MUTANTS):
        if progress:
            progress(i / len(MUTANTS), m["id"])
        res = run_checks(build_mutant(m), n)
        failed = [c for c, ok in res.items() if not ok]
        rows.append({"id": m["id"], "fault": m["what"], "killed": bool(failed), "killed_by": failed})
    if progress:
        progress(1.0, "done")
    return rows


def unmutated_baseline(n: int = 2000) -> Dict[str, bool]:
    """Sanity check: every check must pass on the unmodified implementation."""
    from . import algorithms
    return run_checks(algorithms, n)
