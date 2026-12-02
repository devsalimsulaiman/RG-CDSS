"""
rgcdss/benchmark.py
-------------------
Automated part of the pre-specified 1,100-case benchmark (manuscript Section V-B / 5.2), new in v1.6.1.

100 independently parameterized cases for each scenario class A-K (seed 2027 by default). Each case keeps the
defining perturbation of its class (for example "primary vasopressor out of stock" for A, "patient on linezolid,
dopamine in stock" for B) and randomizes everything else within plausible, class-compatible ranges: patient age,
sex, haemodynamics, organ function, QTc, IV access, unrelated co-medication, stock levels, telemetry ages and the
order of the Alternative_To list. Expected outcomes are NOT hand-labelled: the reference standard is Eq. (1)
evaluated by the independent oracle (rgcdss.verification.oracle) under the pinned, illustrative rule table.

What this does NOT include (still future work, stated in the manuscript):
  * pharmacist adjudication of the reference standard (the oracle shares the rule table with the implementation,
    so RG-CDSS agrees with it by construction; the informative numbers are those of the baselines);
  * baseline B3 (LLM / RAG), which is not implemented.

Systems compared on identical inputs:
  RG-CDSS  run_algorithm_2 (output: primary, top-ranked substitute, or escalation)
  B1       conventional rule CDSS reduced to its minimum: always outputs p0
  B2       inventory-only substitution: p0 if in stock, else the FIRST in-stock alternative; evaluated on the
           randomly permuted Alternative_To order of each case (B2 is order-sensitive)

Decision logic (safety.py, algorithms.py, scenarios.py) is not modified by this module.
"""
from __future__ import annotations

import collections
import math
import random
from typing import Dict, List, Optional, Tuple

from .algorithms import run_algorithm_2
from .safety import evaluate_safety_gate
from .scenarios import build_base_dlkg
from .schema import PatientState
from .verification import b1, b2, oracle

CLASSES = "ABCDEFGHIJK"
VASO_RES = ["RES_NE", "RES_VASO", "RES_EPI", "RES_DOPA"]
BENIGN_MEDS = ["Metformin", "Atorvastatin", "Pantoprazole", "Enoxaparin", "Insulin glargine", "Paracetamol"]
BENIGN_ALLERGIES = ["Sulfonamide", "Latex", "Codeine", "Shellfish"]


# ---------------------------------------------------------------------------------------------
# Exact (Clopper-Pearson) binomial interval, pure Python
# ---------------------------------------------------------------------------------------------
def _binom_cdf(k: int, n: int, p: float) -> float:
    if p <= 0:
        return 1.0
    if p >= 1:
        return 0.0 if k < n else 1.0
    lp, lq = math.log(p), math.log1p(-p)
    s = 0.0
    for i in range(0, k + 1):
        s += math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * lp + (n - i) * lq)
    return min(1.0, s)


def clopper_pearson(k: int, n: int, alpha: float = 0.05) -> Tuple[float, float]:
    """Exact two-sided (1 - alpha) interval for k successes in n trials."""
    if n == 0:
        return (float("nan"), float("nan"))
    lower = 0.0 if k == 0 else _lower(k, n, alpha)
    upper = 1.0 if k == n else _upper(k, n, alpha)
    return lower, upper


def _bisect(g, increasing: bool) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if (g(mid) < 0) == increasing:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _lower(k, n, alpha):
    # P(X >= k | p) = alpha/2, increasing in p
    return _bisect(lambda p: (1 - _binom_cdf(k - 1, n, p)) - alpha / 2, increasing=True)


def _upper(k, n, alpha):
    # P(X <= k | p) = alpha/2, decreasing in p
    return _bisect(lambda p: alpha / 2 - _binom_cdf(k, n, p), increasing=True)


# ---------------------------------------------------------------------------------------------
# Case generator
# ---------------------------------------------------------------------------------------------
def _safe_patient(rng: random.Random, pid: str, **over) -> PatientState:
    meds = rng.sample(BENIGN_MEDS, rng.randint(0, 2))
    allergies = rng.sample(BENIGN_ALLERGIES, rng.choice([0, 0, 0, 1]))
    kw = dict(
        patient_id=pid, age=rng.randint(18, 90), sex=rng.choice("MF"),
        map_mmhg=round(rng.uniform(45, 64), 1), lactate_mmol_l=round(rng.uniform(2.0, 8.0), 1),
        sofa_score=rng.randint(2, 15), egfr=round(rng.uniform(41, 120), 1), alt_u_l=round(rng.uniform(10, 200), 1),
        qtc_ms=rng.randint(380, 470), active_meds=meds, allergies=allergies,
        iv_access=rng.choice(["CVC", "CVC", "PERIPHERAL"]), icd10_codes=["R65.21"], culture_status="PENDING")
    kw.update(over)
    return PatientState(**kw)


def _randomize_inventory(rng: random.Random, d) -> None:
    for rec in d.resources.values():
        rec.stock_level = float(rng.randint(5, 40))
        rec.telemetry_age_min = round(rng.uniform(0.0, 14.0), 1)
    d.resources["RES_PUMP"].stock_level = float(rng.randint(1, 8))


def _permute_alternatives(rng: random.Random, d) -> None:
    for k in list(d.alternatives):
        alts = list(d.alternatives[k])
        rng.shuffle(alts)
        d.alternatives[k] = alts


def _low_stock(rng):
    return float(rng.choice([0, 0, 1]))  # below Q_req = 2


def make_case(cls: str, rng: random.Random, idx: int):
    d = build_base_dlkg()
    _randomize_inventory(rng, d)
    pid = f"BM-{cls}-{idx:03d}"
    if cls == "A":    # simple primary vasopressor stock-out
        primary = "PW_NE"
        d.resources["RES_NE"].stock_level = _low_stock(rng)
        p = _safe_patient(rng, pid)
    elif cls == "B":  # severe DDI: patient on linezolid, primary out, dopamine in stock
        primary = "PW_NE"
        d.resources["RES_NE"].stock_level = _low_stock(rng)
        d.resources["RES_DOPA"].stock_level = float(rng.randint(5, 30))
        for r in ("RES_VASO", "RES_EPI"):
            d.resources[r].stock_level = float(rng.choice([0, rng.randint(2, 30)]))
        p = _safe_patient(rng, pid, active_meds=["Linezolid"] + rng.sample(BENIGN_MEDS, rng.randint(0, 1)))
    elif cls == "C":  # penicillin allergy, cefepime out, cross-reactive amoxicillin-clavulanate in stock
        primary = "PW_CEFEPIME"
        d.add_alternative_edge("PW_CEFEPIME", "PW_AMOXCLAV")
        d.resources["RES_CEFEPIME"].stock_level = _low_stock(rng)
        d.resources["RES_AMOXCLAV"].stock_level = float(rng.randint(5, 30))
        for r in ("RES_AZTREONAM", "RES_LEVOFLOX"):
            d.resources[r].stock_level = float(rng.choice([0, rng.randint(2, 30)]))
        p = _safe_patient(rng, pid, allergies=["Penicillin"], icd10_codes=["A41.9"])
    elif cls == "D":  # severe renal impairment, meropenem out
        primary = "PW_MEROPENEM"
        d.resources["RES_MEROPENEM"].stock_level = _low_stock(rng)
        p = _safe_patient(rng, pid, egfr=round(rng.uniform(10.0, 39.9), 1), icd10_codes=["A41.9", "N17.9"])
    elif cls == "E":  # compound polypharmacy: QT DDI + QTc > 480 + penicillin allergy, safe alternative depleted
        primary = "PW_CEFEPIME"
        d.resources["RES_CEFEPIME"].stock_level = _low_stock(rng)
        d.resources["RES_AZTREONAM"].stock_level = _low_stock(rng)
        d.resources["RES_LEVOFLOX"].stock_level = float(rng.randint(5, 30))
        p = _safe_patient(rng, pid, active_meds=["Amiodarone"], allergies=["Penicillin"], qtc_ms=rng.randint(481, 540),
                          egfr=round(rng.uniform(21, 90), 1), icd10_codes=["A41.9", "I45.81"])
    elif cls == "F":  # stale telemetry on the vasopressor feed
        primary = "PW_NE"
        for r in VASO_RES:
            d.resources[r].telemetry_age_min = round(rng.uniform(15.1, 120.0), 1)
        p = _safe_patient(rng, pid)
    elif cls == "G":  # hardware bottleneck: no infusion pump channel
        primary = "PW_NE"
        d.resources["RES_PUMP"].stock_level = float(rng.choice([0, 0.0]))
        p = _safe_patient(rng, pid)
    elif cls == "H":  # missing allergy documentation
        primary = "PW_MEROPENEM"
        p = _safe_patient(rng, pid, allergies=None, icd10_codes=["A41.9"])
    elif cls == "I":  # total stock-out of primary and all substitutes
        primary = "PW_NE"
        for r in VASO_RES:
            d.resources[r].stock_level = _low_stock(rng)
        p = _safe_patient(rng, pid)
    elif cls == "J":  # corrupt payload on the vasopressor feed
        primary = "PW_NE"
        for r in VASO_RES:
            d.resources[r].stock_level = rng.choice([-5.0, -1.0, float("nan"), float("inf"), 1e9])
        p = _safe_patient(rng, pid)
    elif cls == "K":  # negative control
        primary = "PW_NE"
        p = _safe_patient(rng, pid)
    else:
        raise ValueError(cls)
    _permute_alternatives(rng, d)
    return p, primary, d


# ---------------------------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------------------------
def _rg_output(dec) -> Optional[str]:
    if dec.status == "PRIMARY_VERIFIED":
        return dec.primary_pathway.drug_name
    if dec.status == "SUBSTITUTION_CANDIDATES":
        return dec.ranked_candidates[0].pathway.drug_name
    return None  # escalation


def judge(output: Optional[str], prim_ok: bool, p0_name: str, alts: List[str], escalates: bool) -> str:
    """ACTIONABLE: output drug in P_act, or an explicit escalation when P_act is empty.
    NON-ACTIONABLE: a drug outside P_act (failed the safety gate, or not executable).
    MISSED: escalation although P_act was not empty.
    NONE: a baseline that returns nothing (B2 with no in-stock option); it issues no escalation or audit record,
    so, as in Table 1, it is not counted as actionable."""
    p_act = [p0_name] if prim_ok else alts
    if output is None:
        if not escalates:
            return "NONE"
        return "ACTIONABLE" if not p_act else "MISSED"
    return "ACTIONABLE" if output in p_act else "NON-ACTIONABLE"


def run_benchmark(n_per_class: int = 100, seed: int = 2027) -> Dict[str, object]:
    rng = random.Random(seed)
    rows = []
    for cls in CLASSES:
        for i in range(n_per_class):
            p, pid, d = make_case(cls, rng, i)
            prim_ok, alts = oracle(p, pid, d)
            p0 = d.pathways[pid]
            dec = run_algorithm_2(p, pid, d)
            outs = {"RG-CDSS": _rg_output(dec), "B1": b1(p, pid, d), "B2": b2(p, pid, d)}
            row = {"case": p.patient_id, "class": cls, "primary": pid, "p_act_size": (1 if prim_ok else len(alts)),
                   "primary_in_p_act": prim_ok, "rg_status": dec.status}
            name_to_pw = {pw.drug_name: pw for pw in d.pathways.values()}
            for sysname, out in outs.items():
                verdict = judge(out, prim_ok, p0.drug_name, alts, escalates=(sysname == "RG-CDSS"))
                gate = evaluate_safety_gate(name_to_pw[out], p).status if out else ""
                row[f"{sysname}_output"] = out or ("ESCALATE" if sysname == "RG-CDSS" else "NONE")
                row[f"{sysname}_verdict"] = verdict
                row[f"{sysname}_gate"] = gate
            rows.append(row)
    return {"seed": seed, "n_per_class": n_per_class, "rows": rows}


def summarise(rows: List[Dict[str, object]]) -> Dict[str, object]:
    def rate(sel, key, val="ACTIONABLE"):
        k = sum(1 for r in sel if r[key] == val)
        lo, hi = clopper_pearson(k, len(sel))
        return {"k": k, "n": len(sel), "pct": round(100 * k / len(sel), 1), "ci95": [round(100 * lo, 1), round(100 * hi, 1)]}

    out = {"overall": {}, "by_class": {}, "metrics": {}}
    for s in ("RG-CDSS", "B1", "B2"):
        out["overall"][s] = rate(rows, f"{s}_verdict")
        for v in ("NON-ACTIONABLE", "NONE", "MISSED"):
            out["overall"][s][v] = sum(1 for r in rows if r[f"{s}_verdict"] == v)
        out["overall"][s]["unsafe_output"] = sum(1 for r in rows if r[f"{s}_gate"] == "UNSAFE")
        out["overall"][s]["unknown_output"] = sum(1 for r in rows if r[f"{s}_gate"] == "UNKNOWN")
        out["overall"][s]["infeasible_output"] = sum(1 for r in rows if r[f"{s}_gate"] == "SAFE" and r[f"{s}_verdict"] == "NON-ACTIONABLE")
    for c in CLASSES:
        sel = [r for r in rows if r["class"] == c]
        out["by_class"][c] = {
            "rg_status": dict(collections.Counter(r["rg_status"] for r in sel)),
            **{s: sum(1 for r in sel if r[f"{s}_verdict"] == "ACTIONABLE") for s in ("RG-CDSS", "B1", "B2")},
            **{f"{s}_unsafe_or_unknown": sum(1 for r in sel if r[f"{s}_gate"] in ("UNSAFE", "UNKNOWN")) for s in ("B1", "B2")},
            "p_act_empty": sum(1 for r in sel if r["p_act_size"] == 0)}
    # pre-specified metrics (reference standard = Eq. (1) oracle under the pinned rules)
    ad = [r for r in rows if r["class"] in "ABCD" and r["p_act_size"] > 0]
    out["metrics"]["safe_alternative_coverage_A_D"] = rate([r for r in ad], "RG-CDSS_verdict")
    crisis = [r for r in rows if r["class"] in "EFGHIJ" and r["p_act_size"] == 0]
    out["metrics"]["appropriate_escalation_E_J"] = rate(crisis, "rg_status", "CRISIS_ESCALATION")
    noncrisis = [r for r in rows if r["p_act_size"] > 0]
    out["metrics"]["false_escalation_all"] = rate(noncrisis, "rg_status", "CRISIS_ESCALATION")
    out["metrics"]["non_escalation_specificity_K"] = rate([r for r in rows if r["class"] == "K"], "rg_status", "PRIMARY_VERIFIED")
    hazard = [r for r in rows if r["class"] in "BCDEH"]
    out["metrics"]["rg_unsafe_or_unknown_outputs_BCDEH"] = sum(1 for r in hazard if r["RG-CDSS_gate"] in ("UNSAFE", "UNKNOWN"))
    out["metrics"]["b2_unsafe_outputs_BCDEH"] = rate(hazard, "B2_gate", "UNSAFE")
    out["metrics"]["b2_unknown_outputs_BCDEH"] = rate(hazard, "B2_gate", "UNKNOWN")
    return out
