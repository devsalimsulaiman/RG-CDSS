"""
rgcdss/report.py
----------------
Presentation helpers for the RG-CDSS reference prototype. Everything in this module is pure
Python (no Streamlit import) so that it can be unit-tested and reused outside the GUI.

DISCLAIMER: non-clinical demonstration code using synthetic data and illustrative rules.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from .schema import DualLayerKnowledgeGraph, PatientState
from .algorithms import DecisionOutput

# ----------------------------------------------------------------------------------------
# Version
# ----------------------------------------------------------------------------------------


def read_version() -> str:
    """Reads the VERSION file shipped with the project (falls back to 'dev')."""
    try:
        return (Path(__file__).resolve().parent.parent / "VERSION").read_text(encoding="utf-8").strip() or "dev"
    except OSError:
        return "dev"


# ----------------------------------------------------------------------------------------
# Status vocabulary (icon + text: never colour alone)
# ----------------------------------------------------------------------------------------

STATUS_META: Dict[str, Dict[str, str]] = {
    "PRIMARY_VERIFIED": {
        "icon": "✅",
        "label": "Primary pathway verified",
        "css": "status-safe",
        "headline": "The primary order passed every safety gate and every operational check.",
        "next_step": (
            "No substitution is needed. In a real workflow the clinician would still review and "
            "sign the order."
        ),
    },
    "SUBSTITUTION_CANDIDATES": {
        "icon": "🔁",
        "label": "Substitution candidates ranked",
        "css": "status-sub",
        "headline": "The primary order cannot be used, but safe and executable alternatives exist.",
        "next_step": (
            "Nothing is selected automatically. A clinician reviews the ranked options and the "
            "rejection log, then decides (mandatory sign-off)."
        ),
    },
    "CRISIS_ESCALATION": {
        "icon": "🚨",
        "label": "Abstain and escalate",
        "css": "status-crisis",
        "headline": "No pathway is both clinically safe and operationally executable (C_valid = ∅).",
        "next_step": (
            "The system abstains from selecting a drug and prepares an escalation notice for the "
            "ICU attending and clinical pharmacy (simulation only: nothing is sent)."
        ),
    },
}

RESOURCE_REASON_TEXT: Dict[str, str] = {
    "MISSING_OR_CORRUPT_TELEMETRY": "Inventory data missing, non-finite, negative or out of range",
    "STALE_TELEMETRY_EXCEEDS_Tf": "Inventory feed older than its freshness bound T_f",
    "INSUFFICIENT_OR_RESTRICTED_RESOURCE": "Not enough stock, expired batch or not on formulary",
    "PRIMARY_OPERATIONAL_UNAVAILABLE": "Primary pathway operationally unavailable",
    "BLOCKED_OPERATIONAL_UNAVAILABLE": "Pathway operationally unavailable",
}

OUTCOME_ICON: Dict[str, str] = {
    "ACTIONABLE": "✅ Actionable",
    "NON-ACTIONABLE": "🛑 Non-actionable",
    "ESCALATE (ABSTAIN)": "🚨 Escalate (abstain)",
    "NONE": "⚪ No output",
}


def plain_reason(reason: str) -> str:
    """Maps an Algorithm-1 status code to plain language; leaves safety-gate text unchanged."""
    return RESOURCE_REASON_TEXT.get(reason, reason)


def stage_family(stage: str) -> str:
    """'safety' for Layer-1 gate rejections, 'resource' for Layer-2 (Algorithm 1) rejections."""
    return "safety" if stage.startswith("Layer 1") else "resource"


# ----------------------------------------------------------------------------------------
# Pipeline ("funnel") counts
# ----------------------------------------------------------------------------------------


def pipeline_counts(decision: DecisionOutput, n_alternatives: int) -> Dict[str, int]:
    """
    Counts how many candidates survive each stage of Algorithm 2.
    considered -> cleared safety gate -> operationally feasible (= ranked).
    When the primary pathway is verified directly, the alternatives are never evaluated.
    """
    if decision.status == "PRIMARY_VERIFIED":
        return {"considered": 1, "safety_cleared": 1, "feasible": 1, "safety_blocked": 0, "resource_blocked": 0, "evaluated_alternatives": 0}
    considered = 1 + n_alternatives
    safety_blocked = sum(1 for r in decision.rejection_log if stage_family(r["stage"]) == "safety")
    resource_blocked = sum(1 for r in decision.rejection_log if stage_family(r["stage"]) == "resource")
    return {
        "considered": considered,
        "safety_cleared": considered - safety_blocked,
        "feasible": len(decision.ranked_candidates),
        "safety_blocked": safety_blocked,
        "resource_blocked": resource_blocked,
        "evaluated_alternatives": n_alternatives,
    }


# ----------------------------------------------------------------------------------------
# Patient snapshot
# ----------------------------------------------------------------------------------------


def _fmt(v: Optional[float], unit: str = "", digits: int = 0) -> str:
    return "MISSING" if v is None else f"{v:.{digits}f}{unit}"


def patient_snapshot(p: PatientState) -> List[Tuple[str, str, bool]]:
    """Returns (label, value, is_unknown) tuples for compact display chips."""
    allergies = "UNDOCUMENTED" if p.allergies is None else ("none recorded" if not p.allergies else ", ".join(p.allergies))
    meds = "UNVERIFIED" if p.active_meds is None else ("none" if not p.active_meds else ", ".join(p.active_meds))
    return [
        ("MAP", f"{p.map_mmhg:.0f} mmHg", False),
        ("Lactate", f"{p.lactate_mmol_l:.1f} mmol/L", False),
        ("SOFA", str(p.sofa_score), False),
        ("eGFR", _fmt(p.egfr, " mL/min/1.73m²"), p.egfr is None),
        ("ALT", _fmt(p.alt_u_l, " U/L"), p.alt_u_l is None),
        ("QTc", _fmt(p.qtc_ms, " ms"), p.qtc_ms is None),
        ("IV access", p.iv_access or "UNVERIFIED", p.iv_access is None),
        ("Allergies", allergies, p.allergies is None),
        ("Active meds", meds, p.active_meds is None),
        ("Dx (ICD-10)", ", ".join(p.icd10_codes) if p.icd10_codes else "none", False),
    ]


# ----------------------------------------------------------------------------------------
# Layer-2 resource table <-> DataFrame (for the what-if inventory editor)
# ----------------------------------------------------------------------------------------


def resource_dataframe(dlkg: DualLayerKnowledgeGraph) -> pd.DataFrame:
    rows = []
    for rid, rec in dlkg.resources.items():
        rows.append({
            "ID": rid,
            "Resource": rec.resource_name,
            "Stock": rec.stock_level,
            "Telemetry age (min)": rec.telemetry_age_min,
            "Freshness bound T_f (min)": rec.freshness_bound_tf,
            "Expired": bool(rec.is_expired),
            "On formulary": bool(rec.formulary_approved),
        })
    return pd.DataFrame(rows)


def _clean_number(v: Any) -> Optional[float]:
    """Blank / NaN cells become None (missing telemetry); everything else becomes float."""
    if v is None:
        return None
    try:
        if pd.isna(v):
            return None
        return float(v)
    except (TypeError, ValueError):
        return None


def apply_resource_edits(dlkg: DualLayerKnowledgeGraph, edited: pd.DataFrame) -> None:
    """Writes an edited resource table back into the DL-KG (in place)."""
    for _, row in edited.iterrows():
        rec = dlkg.resources.get(row["ID"])
        if rec is None:
            continue
        rec.stock_level = _clean_number(row["Stock"])
        rec.telemetry_age_min = _clean_number(row["Telemetry age (min)"])
        rec.is_expired = bool(row["Expired"])
        rec.formulary_approved = bool(row["On formulary"])


# ----------------------------------------------------------------------------------------
# Decision report (Markdown)
# ----------------------------------------------------------------------------------------


def build_decision_report_md(
    *,
    title: str,
    patient: PatientState,
    decision: DecisionOutput,
    weights: Tuple[float, float, float],
    ranking_mode: str,
    modified: bool,
    version: str,
) -> str:
    meta = STATUS_META[decision.status]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines: List[str] = []
    lines.append("# RG-CDSS simulation report")
    lines.append("")
    lines.append("> **NON-CLINICAL REFERENCE PROTOTYPE.** Synthetic data and illustrative rules. "
                 "Not a medical device and not validated for clinical use.")
    lines.append("")
    lines.append(f"- **Scenario:** {title}{' (modified with what-if overrides)' if modified else ''}")
    lines.append(f"- **Generated:** {now}   |   **Software version:** {version}")
    lines.append(f"- **Ranking mode:** {ranking_mode}   |   **Weights (w1, w2, w3):** "
                 f"{weights[0]:.2f}, {weights[1]:.2f}, {weights[2]:.2f}")
    lines.append("")
    lines.append("## Outcome")
    lines.append(f"**{meta['icon']} {decision.status}** — {meta['headline']}")
    lines.append("")
    lines.append(f"_{meta['next_step']}_")
    lines.append("")
    lines.append("## Patient snapshot (Layer 1)")
    for label, value, unknown in patient_snapshot(patient):
        lines.append(f"- {label}: {value}{'  ⚠ UNKNOWN' if unknown else ''}")
    lines.append("")
    lines.append(f"## Primary pathway p0: {decision.primary_pathway.drug_name}")
    lines.append(f"- Safety gate: **{decision.primary_safety.status}**")
    if decision.primary_safety.reasons and decision.primary_safety.status != "SAFE":
        for r in decision.primary_safety.reasons:
            lines.append(f"  - {r}")
    lines.append("")
    if decision.ranked_candidates:
        lines.append("## Ranked candidates")
        lines.append("| Rank | Medication | Score | G_rank | S_margin | F_norm | Notes |")
        lines.append("|---|---|---|---|---|---|---|")
        for c in decision.ranked_candidates:
            notes = "; ".join(c.safety_eval.tags) if c.safety_eval.tags else ""
            lines.append(
                f"| {c.rank} | {c.pathway.drug_name} | {c.score:.3f} | {c.g_rank:.2f} | "
                f"{c.s_margin:.2f} | {c.f_norm:.3f} | {notes} |"
            )
        lines.append("")
    if decision.rejection_log:
        lines.append("## Rejection log (L_rej)")
        for r in decision.rejection_log:
            lines.append(f"- **{r['drug_name']}** — {r['stage']}: {plain_reason(r['reason'])}")
        lines.append("")
    if decision.escalation_notice:
        lines.append("## Escalation notice (simulation only)")
        lines.append(f"- {decision.escalation_notice['action_required']}")
        lines.append("")
    lines.append("## Reminder")
    lines.append("Clinician sign-off is mandatory. Rankings, thresholds and substitution edges are "
                 "illustrative and must be validated by institutional P&T and antimicrobial "
                 "stewardship committees before any real use.")
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------------------------------
# Misc
# ----------------------------------------------------------------------------------------


def is_finite_number(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
