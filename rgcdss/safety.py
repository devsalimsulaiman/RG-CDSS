"""
rgcdss/safety.py
----------------
Implements the Patient-Specific Tri-State Clinical Safety Gates (Section III-C):
  Safety_Gate(p, X_pat) -> ('SAFE' | 'UNSAFE' | 'UNKNOWN', s_margin, tags, reasons)

NOTE: The rule tables below are illustrative, institution-configurable specifications
for specification verification (to be validated and version-controlled by local
antimicrobial stewardship and pharmacy & therapeutics committees prior to clinical use).
"""

from dataclasses import dataclass
import math
from typing import List
from .schema import CarePathway, PatientState


@dataclass
class SafetyEvaluation:
    pathway_id: str
    drug_name: str
    status: str                  # 'SAFE', 'UNSAFE', or 'UNKNOWN'
    s_margin: float              # S_margin(c) in [0, 1]
    tags: List[str]
    reasons: List[str]


# Illustrative institution-configurable high-severity DDI pairs
MAJOR_DDI_RULES = {
    ("dopamine", "amiodarone"): "Major tachyarrhythmia interaction: Dopamine + Amiodarone in atrial fibrillation",
    ("dopamine", "linezolid"): "Contraindicated MAOI interaction: Linezolid inhibits monoamine oxidase, risking hypertensive crisis with Dopamine",
    ("levofloxacin", "amiodarone"): "Major QT-prolongation interaction: Levofloxacin + Amiodarone increases Torsades de Pointes risk",
}

# Illustrative institution-configurable cross-allergy rules
CROSS_ALLERGY_RULES = {
    "penicillin": {
        "piperacillin-tazobactam": "Direct penicillin class anaphylaxis contraindication",
        "amoxicillin-clavulanate": "Direct penicillin class allergy rule (illustrative; phenotype requires clinical review)",
    }
}

# Illustrative disease / ICD-10 contraindications
DISEASE_CONTRAINDICATIONS = {
    "dopamine": {
        "I48.91": "Contraindicated in uncontrolled atrial fibrillation / tachyarrhythmia (ICD-10 I48.91)",
    },
    "levofloxacin": {
        "I45.81": "Contraindicated in documented Long QT Syndrome (ICD-10 I45.81)",
    },
}

# Institution-configurable QTc safety ceiling (ms) for QT-prolonging agents
MAX_SAFE_QTC_MS = 480

# Vasopressor administration via peripheral access.
# The Surviving Sepsis Campaign 2026 adult guideline *suggests* starting vasopressors peripherally
# rather than delaying until central venous access is secured (conditional recommendation, very low
# certainty of evidence). The default policy therefore treats peripheral access as a NON-BLOCKING
# caution (it lowers gamma_caution). An institution may configure "block" to hard-block instead.
#   "caution" -> peripheral access allowed with a caution tag and gamma_caution = 0.7   (default)
#   "block"   -> peripheral access is UNSAFE (legacy behaviour of the v8-v10 reference code)
PERIPHERAL_VASOPRESSOR_POLICY = "caution"


def _finite_in_range(value, lower: float, upper: float) -> bool:
    """Return False for missing, non-numeric, non-finite or implausible patient measurements."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return False
    return math.isfinite(number) and lower <= number <= upper


def evaluate_safety_gate(pathway: CarePathway, patient: PatientState) -> SafetyEvaluation:
    """
    Evaluates a candidate pathway against Layer 1 patient records across the five
    mandatory clinical safety gates. Missing critical inputs yield UNKNOWN (never SAFE).
    """
    drug_key = pathway.drug_name.lower()
    reasons: List[str] = []
    tags: List[str] = []
    unknown_triggers: List[str] = []

    # -------------------------------------------------------------------------
    # Missing critical safety inputs -> UNKNOWN (never treated as SAFE)
    # -------------------------------------------------------------------------
    if patient.allergies is None:
        unknown_triggers.append("AllergyIntolerance status is undocumented/unverified (UNKNOWN)")

    if patient.active_meds is None:
        unknown_triggers.append("Active medication reconciliation list is unverified/missing (UNKNOWN)")

    if pathway.min_egfr > 0:
        if patient.egfr is None:
            unknown_triggers.append(f"Recent eGFR panel missing for renally cleared agent ({pathway.drug_name})")
        elif not _finite_in_range(patient.egfr, 0.0, 250.0):
            unknown_triggers.append(f"eGFR value is invalid or outside the configured plausibility range ({pathway.drug_name})")

    if pathway.max_alt < 9999:
        if patient.alt_u_l is None:
            unknown_triggers.append(f"Recent hepatic transaminase (ALT) panel missing ({pathway.drug_name})")
        elif not _finite_in_range(patient.alt_u_l, 0.0, 10000.0):
            unknown_triggers.append(f"ALT value is invalid or outside the configured plausibility range ({pathway.drug_name})")

    if pathway.requires_vasopressor_access_check:
        if patient.iv_access not in ("CVC", "PERIPHERAL"):
            unknown_triggers.append(f"Intravenous access status is missing or unverified for vasopressor ({pathway.drug_name})")

    if pathway.qt_prolonging:
        if patient.qtc_ms is None:
            unknown_triggers.append(f"Baseline ECG QTc interval missing for QT-prolonging agent ({pathway.drug_name})")
        elif not _finite_in_range(patient.qtc_ms, 200.0, 1000.0):
            unknown_triggers.append(f"QTc value is invalid or outside the configured plausibility range ({pathway.drug_name})")

    if pathway.is_empiric_broad_spectrum and patient.culture_status == "FINALIZED" and not patient.susceptible_agents:
        unknown_triggers.append(
            f"Finalized culture has no verified susceptibility/antibiogram result for {pathway.drug_name} (UNKNOWN)"
        )

    if unknown_triggers:
        return SafetyEvaluation(
            pathway_id=pathway.pathway_id,
            drug_name=pathway.drug_name,
            status="UNKNOWN",
            s_margin=0.0,
            tags=["REQUIRES_CLINICIAN_VERIFICATION"],
            reasons=unknown_triggers,
        )

    # -------------------------------------------------------------------------
    # Gate (a): Severe Drug-Drug Interactions (DDIs)
    # -------------------------------------------------------------------------
    for active_med in (patient.active_meds or []):
        med_key = active_med.lower()
        if (drug_key, med_key) in MAJOR_DDI_RULES:
            reasons.append(f"[Gate A - DDI] {MAJOR_DDI_RULES[(drug_key, med_key)]}")
        elif (med_key, drug_key) in MAJOR_DDI_RULES:
            reasons.append(f"[Gate A - DDI] {MAJOR_DDI_RULES[(med_key, drug_key)]}")

    # -------------------------------------------------------------------------
    # Gate (b): Cross-Allergy & Intolerance Screening
    # -------------------------------------------------------------------------
    for allergy in (patient.allergies or []):
        allergy_key = allergy.lower()
        if allergy_key == drug_key:
            reasons.append(f"[Gate B - Allergy] Documented direct allergy to {pathway.drug_name}")
        if allergy_key in CROSS_ALLERGY_RULES and drug_key in CROSS_ALLERGY_RULES[allergy_key]:
            reasons.append(f"[Gate B - Cross-Allergy] {CROSS_ALLERGY_RULES[allergy_key][drug_key]}")

    # -------------------------------------------------------------------------
    # Gate (c): Organ-Function & Dosing Boundaries (eGFR & ALT)
    # -------------------------------------------------------------------------
    delta_organ = 1.0
    if pathway.min_egfr > 0 and patient.egfr is not None:
        if patient.egfr < pathway.min_egfr:
            reasons.append(
                f"[Gate C - Renal Limit] eGFR {patient.egfr:.1f} < minimum threshold {pathway.min_egfr:.1f} mL/min/1.73m²"
            )
        else:
            delta_organ = min(1.0, (patient.egfr - pathway.min_egfr) / 30.0)
            delta_organ = max(0.1, delta_organ)

    if patient.alt_u_l is not None and patient.alt_u_l > pathway.max_alt:
        reasons.append(
            f"[Gate C - Hepatic Limit] ALT {patient.alt_u_l:.1f} > maximum threshold {pathway.max_alt:.1f} U/L"
        )

    # -------------------------------------------------------------------------
    # Gate (d): Disease, ECG QTc & Administration / IV Access Contraindications
    # -------------------------------------------------------------------------
    peripheral_caution = False
    if pathway.requires_vasopressor_access_check and patient.iv_access != "CVC":
        if PERIPHERAL_VASOPRESSOR_POLICY == "block":
            reasons.append(
                f"[Gate D - Administration] Central venous catheter (CVC) required by local policy; current access is {patient.iv_access}"
            )
        else:
            peripheral_caution = True
            tags.append(
                "Caution: peripheral vasopressor start (SSC 2026 conditional suggestion); "
                "use the largest feasible proximal vein, monitor the site closely, plan for central access"
            )

    if pathway.qt_prolonging and patient.qtc_ms is not None and patient.qtc_ms > MAX_SAFE_QTC_MS:
        reasons.append(
            f"[Gate D - ECG QTc Limit] QTc {patient.qtc_ms} ms > safety threshold {MAX_SAFE_QTC_MS} ms for {pathway.drug_name}"
        )

    if drug_key in DISEASE_CONTRAINDICATIONS:
        for icd in patient.icd10_codes:
            if icd in DISEASE_CONTRAINDICATIONS[drug_key]:
                reasons.append(f"[Gate D - Disease Contraindication] {DISEASE_CONTRAINDICATIONS[drug_key][icd]}")

    # -------------------------------------------------------------------------
    # Gate (e): Antimicrobial Spectrum & Antibiogram Concordance
    # -------------------------------------------------------------------------
    if pathway.is_empiric_broad_spectrum:
        if patient.culture_status == "PENDING":
            tags.append("empiric pending culture")
        elif patient.culture_status == "FINALIZED" and patient.susceptible_agents:
            if drug_key not in [a.lower() for a in patient.susceptible_agents]:
                reasons.append(
                    f"[Gate E - Antibiogram] Pathogen resistant/non-susceptible to {pathway.drug_name} on finalized culture"
                )

    if reasons:
        return SafetyEvaluation(
            pathway_id=pathway.pathway_id,
            drug_name=pathway.drug_name,
            status="UNSAFE",
            s_margin=0.0,
            tags=tags,
            reasons=reasons,
        )

    # -------------------------------------------------------------------------
    # Non-blocking moderate caution multiplier gamma_caution in {0.7, 1.0}
    # -------------------------------------------------------------------------
    gamma_caution = 1.0
    if drug_key == "epinephrine" and ("I48.91" in patient.icd10_codes or patient.lactate_mmol_l >= 4.0):
        gamma_caution = 0.70
        tags.append("Moderate caution: beta-adrenergic tachyarrhythmia / lactate elevation")
    if peripheral_caution:
        gamma_caution = min(gamma_caution, 0.70)

    s_margin = round(delta_organ * gamma_caution, 4)

    return SafetyEvaluation(
        pathway_id=pathway.pathway_id,
        drug_name=pathway.drug_name,
        status="SAFE",
        s_margin=s_margin,
        tags=tags,
        reasons=["Passed all 5 clinical safety gates"],
    )
