"""
rgcdss/algorithms.py
--------------------
Implements the decision procedures of Section IV of the manuscript:
  - Algorithm 1: Resource-Gated Pathway Eligibility & Freshness Verification
    (with finite-number and plausibility range guards rejecting NaN, +/-inf,
    negative values, and out-of-range payloads > MAX_PLAUSIBLE_STOCK).
  - Algorithm 2: Safety-First Pathway Verification, Substitution Retrieval & Crisis Escalation
  - Eq. (3): Deterministic Composite Multi-Criteria Scoring:
        Score(c) = w_1 * G_rank(c) + w_2 * S_margin(c) + w_3 * F_norm(c)
  - Ranking modes: "weighted" (default; sort by Score first) and "lexicographic"
    (P&T tier first: sort by G_rank, then Score, F_norm, ICU location).
"""

from dataclasses import dataclass, field
import math
from typing import Dict, List, Optional, Tuple
import numpy as np

from .schema import CarePathway, DualLayerKnowledgeGraph, PatientState
from .safety import SafetyEvaluation, evaluate_safety_gate

# Institution-configurable upper plausibility bound for a single stock count
MAX_PLAUSIBLE_STOCK = 10_000


def _is_valid_number(x) -> bool:
    """True only for real, finite numbers (rejects None, NaN, +/-inf, bool, strings)."""
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


@dataclass
class ResourceAuditItem:
    resource_id: str
    resource_name: str
    status: str                  # 'VERIFIED', 'MISSING_OR_CORRUPT_TELEMETRY', 'STALE_TELEMETRY_EXCEEDS_Tf', 'INSUFFICIENT_OR_RESTRICTED_RESOURCE'
    telemetry_age_min: Optional[float]
    freshness_bound_tf: float
    stock_level: Optional[float]
    q_req: float
    location: str
    f_norm_component: float


@dataclass
class Algorithm1Result:
    pathway_id: str
    mask_m: int                  # m(p, t) in {0, 1}
    f_norm: float                # Worst-case normalized freshness in [0, 1]
    audit_log: List[ResourceAuditItem]


@dataclass
class RankedCandidate:
    rank: int
    pathway: CarePathway
    safety_eval: SafetyEvaluation
    resource_eval: Algorithm1Result
    score: float
    g_rank: float
    s_margin: float
    f_norm: float


@dataclass
class DecisionOutput:
    status: str                  # 'PRIMARY_VERIFIED', 'SUBSTITUTION_CANDIDATES', or 'CRISIS_ESCALATION'
    patient_id: str
    primary_pathway: CarePathway
    primary_safety: SafetyEvaluation
    primary_resource: Optional[Algorithm1Result]
    ranked_candidates: List[RankedCandidate] = field(default_factory=list)
    rejection_log: List[Dict[str, str]] = field(default_factory=list)
    escalation_notice: Optional[Dict[str, object]] = None
    ranking_mode: str = "weighted"


def run_algorithm_1(
    pathway: CarePathway,
    dlkg: DualLayerKnowledgeGraph,
) -> Algorithm1Result:
    """
    Algorithm 1: Resource-Gated Pathway Eligibility & Freshness Verification.
    Verifies finite/in-range telemetry integrity, freshness F_r(t) <= T_f(r),
    stock sufficiency Stock_Level(o_r) >= Q_req(r, p), non-expiration, and formulary clearance.
    """
    mask_m = 1
    audit_log: List[ResourceAuditItem] = []
    freshness_ratios: List[float] = []

    for res_id, q_req in pathway.required_resources:
        rec = dlkg.resources.get(res_id)

        # Algorithm 1, line 4: missing, non-finite, corrupt or out-of-range telemetry check
        if (
            rec is None
            or rec.is_corrupt
            or not _is_valid_number(rec.stock_level)
            or not _is_valid_number(rec.telemetry_age_min)
            or not _is_valid_number(rec.freshness_bound_tf)
            or rec.freshness_bound_tf <= 0
            or rec.stock_level < 0
            or rec.stock_level > MAX_PLAUSIBLE_STOCK
            or rec.telemetry_age_min < 0
        ):
            mask_m = 0
            audit_log.append(
                ResourceAuditItem(
                    resource_id=res_id,
                    resource_name=rec.resource_name if rec else res_id,
                    status="MISSING_OR_CORRUPT_TELEMETRY",
                    telemetry_age_min=rec.telemetry_age_min if rec else None,
                    freshness_bound_tf=rec.freshness_bound_tf if (rec and _is_valid_number(rec.freshness_bound_tf)) else 15.0,
                    stock_level=rec.stock_level if rec else None,
                    q_req=q_req,
                    location=rec.location if rec else "UNKNOWN",
                    f_norm_component=0.0,
                )
            )
            break

        # Algorithm 1, line 5: freshness bound check F_r(t) > T_f(r)
        if rec.telemetry_age_min > rec.freshness_bound_tf:
            mask_m = 0
            audit_log.append(
                ResourceAuditItem(
                    resource_id=res_id,
                    resource_name=rec.resource_name,
                    status="STALE_TELEMETRY_EXCEEDS_Tf",
                    telemetry_age_min=rec.telemetry_age_min,
                    freshness_bound_tf=rec.freshness_bound_tf,
                    stock_level=rec.stock_level,
                    q_req=q_req,
                    location=rec.location,
                    f_norm_component=0.0,
                )
            )
            break

        # Algorithm 1, lines 6-7: stock sufficiency, expiry and formulary check (one combined status code)
        if rec.stock_level < q_req or rec.is_expired or not rec.formulary_approved:
            mask_m = 0
            audit_log.append(
                ResourceAuditItem(
                    resource_id=res_id,
                    resource_name=rec.resource_name,
                    status="INSUFFICIENT_OR_RESTRICTED_RESOURCE",
                    telemetry_age_min=rec.telemetry_age_min,
                    freshness_bound_tf=rec.freshness_bound_tf,
                    stock_level=rec.stock_level,
                    q_req=q_req,
                    location=rec.location,
                    f_norm_component=0.0,
                )
            )
            break

        # Algorithm 1, line 8: verified dependency
        f_comp = max(0.0, min(1.0, 1.0 - (rec.telemetry_age_min / rec.freshness_bound_tf)))
        freshness_ratios.append(f_comp)
        audit_log.append(
            ResourceAuditItem(
                resource_id=res_id,
                resource_name=rec.resource_name,
                status="VERIFIED",
                telemetry_age_min=rec.telemetry_age_min,
                freshness_bound_tf=rec.freshness_bound_tf,
                stock_level=rec.stock_level,
                q_req=q_req,
                location=rec.location,
                f_norm_component=round(f_comp, 4),
            )
        )

    f_norm = round(min(freshness_ratios), 4) if (mask_m == 1 and freshness_ratios) else 0.0
    return Algorithm1Result(
        pathway_id=pathway.pathway_id,
        mask_m=mask_m,
        f_norm=f_norm,
        audit_log=audit_log,
    )


def run_algorithm_2(
    patient: PatientState,
    primary_id: str,
    dlkg: DualLayerKnowledgeGraph,
    weights: Tuple[float, float, float] = (0.5, 0.3, 0.2),
    ranking_mode: str = "weighted",
) -> DecisionOutput:
    """
    Algorithm 2: Safety-First Pathway Verification, Substitution Retrieval & Crisis Escalation.

    ranking_mode:
      "weighted"      -> sort by (Score, G_rank, F_norm, ICU location)         [default, Eq. (3)]
      "lexicographic" -> sort by (G_rank, Score, F_norm, ICU location), so that a fresher feed
                         can never lift a lower P&T tier above a higher one.
    The SET of returned candidates is identical in both modes (only the order differs).
    """
    if ranking_mode not in ("weighted", "lexicographic"):
        raise ValueError("ranking_mode must be 'weighted' or 'lexicographic'.")
    w1, w2, w3 = weights
    if not np.isclose(w1 + w2 + w3, 1.0) or min(w1, w2, w3) < 0:
        raise ValueError("Composite scoring weights (w1, w2, w3) must be non-negative and sum to 1.0.")

    p0 = dlkg.pathways[primary_id]
    rejection_log: List[Dict[str, str]] = []

    # Step 1: Evaluate Primary Pathway Safety Gate FIRST
    s0 = evaluate_safety_gate(p0, patient)
    res0: Optional[Algorithm1Result] = None

    if s0.status == "SAFE":
        res0 = run_algorithm_1(p0, dlkg)
        if res0.mask_m == 1:
            score0 = round(w1 * p0.guideline_rank_g + w2 * s0.s_margin + w3 * res0.f_norm, 3)
            primary_candidate = RankedCandidate(
                rank=1,
                pathway=p0,
                safety_eval=s0,
                resource_eval=res0,
                score=score0,
                g_rank=p0.guideline_rank_g,
                s_margin=s0.s_margin,
                f_norm=res0.f_norm,
            )
            return DecisionOutput(
                status="PRIMARY_VERIFIED",
                patient_id=patient.patient_id,
                primary_pathway=p0,
                primary_safety=s0,
                primary_resource=res0,
                ranked_candidates=[primary_candidate],
                rejection_log=[],
            )
        else:
            fail_reason = res0.audit_log[-1].status if res0.audit_log else "PRIMARY_OPERATIONAL_UNAVAILABLE"
            rejection_log.append({
                "pathway_id": p0.pathway_id,
                "drug_name": p0.drug_name,
                "stage": "Layer 2 Operational Gate (Alg. 1)",
                "reason": fail_reason,
            })
    else:
        rejection_log.append({
            "pathway_id": p0.pathway_id,
            "drug_name": p0.drug_name,
            "stage": f"Layer 1 Safety Gate ({s0.status})",
            "reason": "; ".join(s0.reasons),
        })

    # Step 2: Query Curated Alternatives & Apply Safety-First Filtering BEFORE Stock Lookup
    c_raw = dlkg.get_curated_alternatives(primary_id)
    c_valid: List[RankedCandidate] = []

    for cand in c_raw:
        s_c = evaluate_safety_gate(cand, patient)
        if s_c.status != "SAFE":
            rejection_log.append({
                "pathway_id": cand.pathway_id,
                "drug_name": cand.drug_name,
                "stage": f"Layer 1 Safety Gate ({s_c.status})",
                "reason": "; ".join(s_c.reasons),
            })
            continue

        # Only safety-cleared candidates proceed to Layer 2 operational verification
        res_c = run_algorithm_1(cand, dlkg)
        if res_c.mask_m == 1:
            score_c = round(w1 * cand.guideline_rank_g + w2 * s_c.s_margin + w3 * res_c.f_norm, 3)
            c_valid.append(
                RankedCandidate(
                    rank=0,
                    pathway=cand,
                    safety_eval=s_c,
                    resource_eval=res_c,
                    score=score_c,
                    g_rank=cand.guideline_rank_g,
                    s_margin=s_c.s_margin,
                    f_norm=res_c.f_norm,
                )
            )
        else:
            fail_reason = res_c.audit_log[-1].status if res_c.audit_log else "BLOCKED_OPERATIONAL_UNAVAILABLE"
            rejection_log.append({
                "pathway_id": cand.pathway_id,
                "drug_name": cand.drug_name,
                "stage": "Layer 2 Operational Gate (Alg. 1)",
                "reason": fail_reason,
            })

    # Step 3: Deterministic Ranking or Mandatory Crisis Escalation (Property 2)
    if c_valid:
        def _icu(x: RankedCandidate) -> int:
            loc = x.resource_eval.audit_log[0].location if x.resource_eval.audit_log else ""
            return 1 if "ICU" in loc else 0

        if ranking_mode == "lexicographic":
            c_valid.sort(key=lambda x: (x.g_rank, x.score, x.f_norm, _icu(x)), reverse=True)
        else:
            c_valid.sort(key=lambda x: (x.score, x.g_rank, x.f_norm, _icu(x)), reverse=True)
        for idx, item in enumerate(c_valid, start=1):
            item.rank = idx

        return DecisionOutput(
            status="SUBSTITUTION_CANDIDATES",
            patient_id=patient.patient_id,
            primary_pathway=p0,
            primary_safety=s0,
            primary_resource=res0,
            ranked_candidates=c_valid,
            rejection_log=rejection_log,
            ranking_mode=ranking_mode,
        )

    # Abstain and escalate when C_valid == empty
    escalation_notice = {
        "alert_type": "ESCALATION_RECOMMENDATION_GENERATED (SIMULATION_ONLY)",
        "patient_id": patient.patient_id,
        "primary_pathway": p0.drug_name,
        "action_required": "System abstained from automated recommendation (C_valid = empty). Escalation notice prepared for multidisciplinary ICU & clinical pharmacy review.",
        "rejection_summary": rejection_log,
    }
    return DecisionOutput(
        status="CRISIS_ESCALATION",
        patient_id=patient.patient_id,
        primary_pathway=p0,
        primary_safety=s0,
        primary_resource=res0,
        ranked_candidates=[],
        rejection_log=rejection_log,
        escalation_notice=escalation_notice,
        ranking_mode=ranking_mode,
    )
