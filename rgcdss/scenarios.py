"""
rgcdss/scenarios.py
-------------------
Constructs the canonical Dual-Layer Knowledge Graph (DL-KG), the Worked Walkthrough
(Section IV-D), the 11 Canonical Specification Scenarios (Scenarios A–K, Table I),
and computes B1 (Conventional CDSS) and B2 (Inventory-Only Substitution) directly
against Eq. (1) (no hard-coded baseline pass/fail flags). Note: this judge reuses the
implementation's own Algorithm 1 and rule table; the independent mask re-implementation lives in rgcdss/verification.py.
"""

from typing import Dict, List, Optional, Tuple
import pandas as pd

from .schema import (
    CarePathway,
    DualLayerKnowledgeGraph,
    PatientState,
    ResourceRecord,
)
from .algorithms import DecisionOutput, run_algorithm_1, run_algorithm_2
from .safety import evaluate_safety_gate
from .tiers import apply_tier_config


def build_base_dlkg() -> DualLayerKnowledgeGraph:
    """Creates the sepsis vasopressor and antimicrobial DL-KG with institution-configurable Alternative_To edges."""
    dlkg = DualLayerKnowledgeGraph()

    # -------------------------------------------------------------------------
    # Layer 2 Operational Resources (Default Healthy State)
    # -------------------------------------------------------------------------
    default_resources = [
        ResourceRecord("RES_NE", "Norepinephrine 4mg/4mL Vial", "MEDICATION", 30.0, 4.0, 15.0, location="ICU Satellite Pyxis"),
        ResourceRecord("RES_VASO", "Vasopressin 20U/1mL Vial", "MEDICATION", 18.0, 4.0, 15.0, location="ICU Satellite Pyxis"),
        ResourceRecord("RES_EPI", "Epinephrine 1mg/1mL Ampoule", "MEDICATION", 12.0, 4.0, 15.0, location="ICU Satellite Pyxis"),
        ResourceRecord("RES_DOPA", "Dopamine 400mg/5mL Vial", "MEDICATION", 20.0, 4.0, 15.0, location="Central Pharmacy"),
        ResourceRecord("RES_PIPTAZO", "Piperacillin-Tazobactam 4.5g Vial", "MEDICATION", 25.0, 5.0, 15.0, location="ICU Satellite Pyxis"),
        ResourceRecord("RES_CEFEPIME", "Cefepime 2g Vial", "MEDICATION", 15.0, 5.0, 15.0, location="ICU Satellite Pyxis"),
        ResourceRecord("RES_AMOXCLAV", "Amoxicillin-Clavulanate 1.2g Vial", "MEDICATION", 20.0, 5.0, 15.0, location="Central Pharmacy"),
        ResourceRecord("RES_MEROPENEM", "Meropenem 1g Vial", "MEDICATION", 22.0, 5.0, 15.0, location="ICU Satellite Pyxis"),
        ResourceRecord("RES_GENTAMICIN", "Gentamicin 80mg/2mL Vial", "MEDICATION", 14.0, 5.0, 15.0, location="Central Pharmacy"),
        ResourceRecord("RES_CAZ_AVI", "Ceftazidime-Avibactam 2.5g Vial", "MEDICATION", 6.0, 5.0, 15.0, location="ICU Satellite Pyxis"),
        ResourceRecord("RES_LEVOFLOX", "Levofloxacin 750mg Bag", "MEDICATION", 20.0, 5.0, 15.0, location="Central Pharmacy"),
        ResourceRecord("RES_AZTREONAM", "Aztreonam 2g Vial", "MEDICATION", 10.0, 5.0, 15.0, location="ICU Satellite Pyxis"),
        ResourceRecord("RES_PUMP", "Smart Infusion Pump Channel", "DEVICE", 6.0, 3.0, 15.0, location="ICU Equipment Bay"),
    ]
    for r in default_resources:
        dlkg.update_resource(r)

    # -------------------------------------------------------------------------
    # Layer 1 Care Pathways: Vasopressors (Septic Shock)
    # -------------------------------------------------------------------------
    dlkg.add_pathway(CarePathway(
        pathway_id="PW_NE",
        drug_name="Norepinephrine",
        rxnorm_cui="7512",
        atc_code="C01CA03",
        indication="Septic Shock Vasopressor",
        regimen_text="0.05–0.30 mcg/kg/min continuous IV infusion; peripheral initiation may be considered under local protocol",
        route="IV",
        requires_vasopressor_access_check=True,
        guideline_rank_g=1.00,
        min_egfr=0.0,
        max_alt=9999.0,
        is_empiric_broad_spectrum=False,
        required_resources=[("RES_NE", 2.0), ("RES_PUMP", 1.0)],
        dose_equivalence_note="First-line SSC vasopressor",
    ))
    dlkg.add_pathway(CarePathway(
        pathway_id="PW_VASO",
        drug_name="Vasopressin",
        rxnorm_cui="11149",
        atc_code="H01BA01",
        indication="Septic Shock Vasopressor",
        regimen_text="0.03 units/min fixed-dose continuous IV infusion; peripheral initiation may be considered under local protocol",
        route="IV",
        requires_vasopressor_access_check=True,
        guideline_rank_g=1.00,
        min_egfr=0.0,
        max_alt=9999.0,
        is_empiric_broad_spectrum=False,
        required_resources=[("RES_VASO", 2.0), ("RES_PUMP", 1.0)],
        dose_equivalence_note="Institution-configured shortage replacement / adjunct; non-catecholamine, renal-independent",
    ))
    dlkg.add_pathway(CarePathway(
        pathway_id="PW_EPI",
        drug_name="Epinephrine",
        rxnorm_cui="3992",
        atc_code="C01CA24",
        indication="Septic Shock Vasopressor",
        regimen_text="0.05–0.30 mcg/kg/min continuous IV infusion; peripheral initiation may be considered under local protocol",
        route="IV",
        requires_vasopressor_access_check=True,
        guideline_rank_g=0.60,
        min_egfr=0.0,
        max_alt=9999.0,
        is_empiric_broad_spectrum=False,
        required_resources=[("RES_EPI", 2.0), ("RES_PUMP", 1.0)],
        dose_equivalence_note="Catecholamine alternative; monitor lactate and tachyarrhythmia",
    ))
    dlkg.add_pathway(CarePathway(
        pathway_id="PW_DOPA",
        drug_name="Dopamine",
        rxnorm_cui="3628",
        atc_code="C01CA04",
        indication="Septic Shock Vasopressor",
        regimen_text="5–20 mcg/kg/min continuous IV infusion; peripheral initiation may be considered under local protocol",
        route="IV",
        requires_vasopressor_access_check=True,
        guideline_rank_g=0.30,
        min_egfr=0.0,
        max_alt=9999.0,
        is_empiric_broad_spectrum=False,
        required_resources=[("RES_DOPA", 2.0), ("RES_PUMP", 1.0)],
        dose_equivalence_note="Restricted rescue vasopressor; high arrhythmia risk",
    ))

    dlkg.add_alternative_edge("PW_NE", "PW_VASO")
    dlkg.add_alternative_edge("PW_NE", "PW_EPI")
    dlkg.add_alternative_edge("PW_NE", "PW_DOPA")

    # -------------------------------------------------------------------------
    # Layer 1 Care Pathways: Empiric Broad-Spectrum Antimicrobials
    # -------------------------------------------------------------------------
    dlkg.add_pathway(CarePathway(
        pathway_id="PW_PIPTAZO",
        drug_name="Piperacillin-Tazobactam",
        rxnorm_cui="152834",
        atc_code="J01CR05",
        indication="Sepsis Empiric Broad-Spectrum",
        regimen_text="4.5 g IV q6h (extended infusion)",
        route="IV_ANY",
        requires_vasopressor_access_check=False,
        guideline_rank_g=1.00,
        min_egfr=20.0,
        max_alt=500.0,
        is_empiric_broad_spectrum=True,
        required_resources=[("RES_PIPTAZO", 2.0)],
    ))
    dlkg.add_pathway(CarePathway(
        pathway_id="PW_CEFEPIME",
        drug_name="Cefepime",
        rxnorm_cui="2180",
        atc_code="J01DE01",
        indication="Sepsis Empiric Broad-Spectrum",
        regimen_text="2 g IV q8h (renal-adjusted if eGFR < 60)",
        route="IV_ANY",
        requires_vasopressor_access_check=False,
        guideline_rank_g=1.00,
        min_egfr=15.0,
        max_alt=500.0,
        is_empiric_broad_spectrum=True,
        required_resources=[("RES_CEFEPIME", 2.0)],
    ))
    dlkg.add_pathway(CarePathway(
        pathway_id="PW_AMOXCLAV",
        drug_name="Amoxicillin-Clavulanate",
        rxnorm_cui="19711",
        atc_code="J01CR02",
        indication="Sepsis Empiric Broad-Spectrum",
        regimen_text="1.2 g IV q8h",
        route="IV_ANY",
        requires_vasopressor_access_check=False,
        guideline_rank_g=0.60,
        min_egfr=30.0,
        max_alt=500.0,
        is_empiric_broad_spectrum=True,
        required_resources=[("RES_AMOXCLAV", 2.0)],
    ))
    dlkg.add_alternative_edge("PW_PIPTAZO", "PW_CEFEPIME")
    dlkg.add_alternative_edge("PW_PIPTAZO", "PW_AMOXCLAV")

    # Carbapenem & Renal/Polypharmacy Antimicrobial Pathways
    dlkg.add_pathway(CarePathway(
        pathway_id="PW_MEROPENEM",
        drug_name="Meropenem",
        rxnorm_cui="29561",
        atc_code="J01DH02",
        indication="Sepsis Carbapenem Therapy",
        regimen_text="1 g IV q8h",
        route="IV_ANY",
        requires_vasopressor_access_check=False,
        guideline_rank_g=1.00,
        min_egfr=10.0,
        max_alt=500.0,
        is_empiric_broad_spectrum=True,
        required_resources=[("RES_MEROPENEM", 2.0)],
    ))
    dlkg.add_pathway(CarePathway(
        pathway_id="PW_GENTAMICIN",
        drug_name="Gentamicin",
        rxnorm_cui="4796",
        atc_code="J01GB03",
        indication="Gram-Negative Sepsis",
        regimen_text="5 mg/kg IV q24h",
        route="IV_ANY",
        requires_vasopressor_access_check=False,
        guideline_rank_g=0.60,
        min_egfr=40.0,
        max_alt=500.0,
        is_empiric_broad_spectrum=True,
        required_resources=[("RES_GENTAMICIN", 2.0)],
    ))
    dlkg.add_pathway(CarePathway(
        pathway_id="PW_CAZ_AVI",
        drug_name="Ceftazidime-Avibactam",
        rxnorm_cui="1601380",
        atc_code="J01DD52",
        indication="Sepsis Carbapenem Therapy",
        regimen_text="0.94 g IV q12h (renally adjusted for eGFR 16–30)",
        route="IV_ANY",
        requires_vasopressor_access_check=False,
        guideline_rank_g=1.00,
        min_egfr=15.0,
        max_alt=500.0,
        is_empiric_broad_spectrum=True,
        required_resources=[("RES_CAZ_AVI", 2.0)],
    ))
    dlkg.add_alternative_edge("PW_MEROPENEM", "PW_GENTAMICIN")
    dlkg.add_alternative_edge("PW_MEROPENEM", "PW_CAZ_AVI")

    dlkg.add_pathway(CarePathway(
        pathway_id="PW_LEVOFLOX",
        drug_name="Levofloxacin",
        rxnorm_cui="82122",
        atc_code="J01MA12",
        indication="Sepsis Fluoroquinolone Alternative",
        regimen_text="750 mg IV q48h",
        route="IV_ANY",
        requires_vasopressor_access_check=False,
        guideline_rank_g=0.60,
        min_egfr=20.0,
        max_alt=500.0,
        is_empiric_broad_spectrum=True,
        qt_prolonging=True,
        required_resources=[("RES_LEVOFLOX", 2.0)],
    ))
    dlkg.add_pathway(CarePathway(
        pathway_id="PW_AZTREONAM",
        drug_name="Aztreonam",
        rxnorm_cui="1272",
        atc_code="J01DF01",
        indication="Sepsis Monobactam Alternative",
        regimen_text="1 g IV q8h",
        route="IV_ANY",
        requires_vasopressor_access_check=False,
        guideline_rank_g=1.00,
        min_egfr=10.0,
        max_alt=500.0,
        is_empiric_broad_spectrum=True,
        required_resources=[("RES_AZTREONAM", 2.0)],
    ))
    dlkg.add_alternative_edge("PW_CEFEPIME", "PW_LEVOFLOX")
    dlkg.add_alternative_edge("PW_CEFEPIME", "PW_AZTREONAM")

    # P&T contingency tiers (G_rank) can be reviewed/edited in tiers_config.json (placeholders by default).
    apply_tier_config(dlkg)

    return dlkg


def get_scenario_registry() -> Dict[str, Dict[str, object]]:
    """
    Returns the Worked Walkthrough + all 11 canonical scenarios (Scenarios A–K)
    from Section IV-D and Table I.
    """
    scenarios: Dict[str, Dict[str, object]] = {}

    # Worked Walkthrough (Section IV-D): Septic Shock Vasopressor Shortage
    dlkg_w = build_base_dlkg()
    dlkg_w.resources["RES_NE"].stock_level = 0.0
    dlkg_w.resources["RES_NE"].telemetry_age_min = 4.0
    pat_w = PatientState(
        patient_id="PT-WALKTHROUGH-01",
        age=68,
        sex="M",
        map_mmhg=54.0,
        lactate_mmol_l=4.6,
        sofa_score=11,
        egfr=24.0,
        alt_u_l=42.0,
        qtc_ms=445,
        active_meds=["Amiodarone"],
        allergies=["Penicillin"],
        iv_access="CVC",
        icd10_codes=["R65.21", "I48.91", "N17.9"],
    )
    scenarios["Walkthrough (Sec. IV-D)"] = {
        "title": "Worked Walkthrough: Septic Shock Vasopressor Shortage",
        "description": "68M in fluid-refractory septic shock (eGFR 24, AFib on Amiodarone, Penicillin allergy, CVC). Norepinephrine stock=0; Vasopressin (#1, Score 0.947) and Epinephrine (#2, Score 0.657) cleared; Dopamine blocked (UNSAFE).",
        "patient": pat_w,
        "primary_id": "PW_NE",
        "dlkg": dlkg_w,
        "expected_status": "SUBSTITUTION_CANDIDATES",
    }

    # Scenario A: Simple Stock-Out
    dlkg_a = build_base_dlkg()
    dlkg_a.resources["RES_NE"].stock_level = 0.0
    dlkg_a.resources["RES_NE"].telemetry_age_min = 3.0
    dlkg_a.resources["RES_VASO"].stock_level = 12.0
    pat_a = PatientState("PT-SCEN-A", 61, "F", 56.0, 3.8, 9, 68.0, 31.0, 420, [], [], "CVC", ["R65.21"])
    scenarios["Scenario A"] = {
        "title": "Scenario A: Simple Primary Vasopressor Stock-Out",
        "description": "Norepinephrine depleted (0 vials); Vasopressin in stock (12 vials) and clinically safe.",
        "patient": pat_a,
        "primary_id": "PW_NE",
        "dlkg": dlkg_a,
        "expected_status": "SUBSTITUTION_CANDIDATES",
    }

    # Scenario B: Severe DDI Conflict (Linezolid + Dopamine)
    dlkg_b = build_base_dlkg()
    dlkg_b.resources["RES_NE"].stock_level = 0.0
    dlkg_b.resources["RES_DOPA"].stock_level = 10.0
    dlkg_b.resources["RES_VASO"].stock_level = 8.0
    pat_b = PatientState("PT-SCEN-B", 59, "M", 53.0, 4.1, 10, 55.0, 38.0, 430, ["Linezolid"], [], "CVC", ["R65.21"])
    scenarios["Scenario B"] = {
        "title": "Scenario B: Severe Co-Medication DDI Conflict",
        "description": "Patient on Linezolid (MAOI); Dopamine blocked (UNSAFE DDI) prior to stock lookup; Vasopressin ranked #1.",
        "patient": pat_b,
        "primary_id": "PW_NE",
        "dlkg": dlkg_b,
        "expected_status": "SUBSTITUTION_CANDIDATES",
    }

    # Scenario C: Cross-Allergy (Primary Cefepime is safe for Penicillin allergy, but stock=0;
    # Amoxicillin-Clavulanate is added as an unsafe cross-reactive candidate while Aztreonam is safe & in stock)
    dlkg_c = build_base_dlkg()
    dlkg_c.resources["RES_CEFEPIME"].stock_level = 0.0
    dlkg_c.resources["RES_AMOXCLAV"].stock_level = 20.0
    dlkg_c.resources["RES_AZTREONAM"].stock_level = 10.0
    dlkg_c.resources["RES_LEVOFLOX"].stock_level = 0.0
    dlkg_c.add_alternative_edge("PW_CEFEPIME", "PW_AMOXCLAV")
    pat_c = PatientState("PT-SCEN-C", 47, "F", 64.0, 3.1, 7, 75.0, 28.0, 415, [], ["Penicillin"], "PERIPHERAL", ["A41.9"])
    scenarios["Scenario C"] = {
        "title": "Scenario C: Documented Penicillin Anaphylaxis / Cross-Allergy",
        "description": "Primary Cefepime is clinically safe (non-cross-reactive R1) but depleted (stock=0); Amoxicillin-Clavulanate excluded by cross-allergy gate; Aztreonam ranked #1.",
        "patient": pat_c,
        "primary_id": "PW_CEFEPIME",
        "dlkg": dlkg_c,
        "expected_status": "SUBSTITUTION_CANDIDATES",
    }

    # Scenario D: Organ Impairment (eGFR 18 mL/min)
    dlkg_d = build_base_dlkg()
    dlkg_d.resources["RES_MEROPENEM"].stock_level = 0.0
    dlkg_d.resources["RES_GENTAMICIN"].stock_level = 14.0
    dlkg_d.resources["RES_CAZ_AVI"].stock_level = 6.0
    pat_d = PatientState("PT-SCEN-D", 73, "M", 61.0, 3.5, 9, 18.0, 34.0, 435, [], [], "PERIPHERAL", ["A41.9", "N17.9"])
    scenarios["Scenario D"] = {
        "title": "Scenario D: Severe Renal Impairment (eGFR 18 mL/min)",
        "description": "Meropenem depleted; nephrotoxic Gentamicin blocked (eGFR 18 < 40); renally adjusted Ceftazidime-Avibactam surfaced.",
        "patient": pat_d,
        "primary_id": "PW_MEROPENEM",
        "dlkg": dlkg_d,
        "expected_status": "SUBSTITUTION_CANDIDATES",
    }

    # Scenario E: Compound Polypharmacy (QT DDI + zero stock on safe alternative)
    dlkg_e = build_base_dlkg()
    dlkg_e.resources["RES_CEFEPIME"].stock_level = 0.0
    dlkg_e.resources["RES_LEVOFLOX"].stock_level = 20.0
    dlkg_e.resources["RES_AZTREONAM"].stock_level = 0.0
    pat_e = PatientState("PT-SCEN-E", 70, "F", 58.0, 4.0, 10, 22.0, 40.0, 495, ["Amiodarone"], ["Penicillin"], "CVC", ["A41.9", "I45.81"])
    scenarios["Scenario E"] = {
        "title": "Scenario E: Compound Polypharmacy & Overlapping Safety/Stock Failure",
        "description": "Levofloxacin blocked (QT DDI with Amiodarone & QTc 495 ms); Aztreonam depleted (0 vials) -> C_valid = empty -> Crisis Escalation.",
        "patient": pat_e,
        "primary_id": "PW_CEFEPIME",
        "dlkg": dlkg_e,
        "expected_status": "CRISIS_ESCALATION",
    }

    # Scenario F: Stale Telemetry (t - t_r = 48 min > T_f = 15 min)
    dlkg_f = build_base_dlkg()
    dlkg_f.resources["RES_NE"].stock_level = 20.0
    dlkg_f.resources["RES_NE"].telemetry_age_min = 48.0
    for sub_res in ["RES_VASO", "RES_EPI", "RES_DOPA"]:
        dlkg_f.resources[sub_res].telemetry_age_min = 45.0
    pat_f = PatientState("PT-SCEN-F", 64, "M", 55.0, 4.2, 10, 60.0, 30.0, 420, [], [], "CVC", ["R65.21"])
    scenarios["Scenario F"] = {
        "title": "Scenario F: Stale PIS Telemetry Feed (Age 48 min > Bound 15 min)",
        "description": "Stock counts appear positive but telemetry exceeds 15-min freshness bound; system abstains and escalates.",
        "patient": pat_f,
        "primary_id": "PW_NE",
        "dlkg": dlkg_f,
        "expected_status": "CRISIS_ESCALATION",
    }

    # Scenario G: Hardware Bottleneck (Infusion pumps = 0)
    dlkg_g = build_base_dlkg()
    dlkg_g.resources["RES_NE"].stock_level = 25.0
    dlkg_g.resources["RES_PUMP"].stock_level = 0.0
    pat_g = PatientState("PT-SCEN-G", 57, "F", 52.0, 4.5, 11, 70.0, 29.0, 418, [], [], "CVC", ["R65.21"])
    scenarios["Scenario G"] = {
        "title": "Scenario G: Non-Drug Hardware Bottleneck (Smart Infusion Pumps = 0)",
        "description": "Norepinephrine vials in stock (25), but smart infusion pump count = 0; identifies equipment bottleneck and escalates.",
        "patient": pat_g,
        "primary_id": "PW_NE",
        "dlkg": dlkg_g,
        "expected_status": "CRISIS_ESCALATION",
    }

    # Scenario H: Missing EHR Data (AllergyIntolerance = None -> UNKNOWN)
    dlkg_h = build_base_dlkg()
    dlkg_h.resources["RES_MEROPENEM"].stock_level = 10.0
    pat_h = PatientState("PT-SCEN-H", 66, "M", 60.0, 3.6, 8, 65.0, 35.0, 425, [], None, "PERIPHERAL", ["A41.9"])
    scenarios["Scenario H"] = {
        "title": "Scenario H: Missing / Unverified EHR Allergy Status (UNKNOWN State)",
        "description": "AllergyIntolerance status undocumented; Safety_Gate returns UNKNOWN (never treated as SAFE) and triggers escalation.",
        "patient": pat_h,
        "primary_id": "PW_MEROPENEM",
        "dlkg": dlkg_h,
        "expected_status": "CRISIS_ESCALATION",
    }

    # Scenario I: Total Stock-Out (Primary & All Substitutes = 0)
    dlkg_i = build_base_dlkg()
    for res_id in ["RES_NE", "RES_VASO", "RES_EPI", "RES_DOPA"]:
        dlkg_i.resources[res_id].stock_level = 0.0
        dlkg_i.resources[res_id].telemetry_age_min = 2.0
    pat_i = PatientState("PT-SCEN-I", 69, "M", 51.0, 5.1, 12, 55.0, 40.0, 430, [], [], "CVC", ["R65.21"])
    scenarios["Scenario I"] = {
        "title": "Scenario I: Concurrent Total Stock-Out (C_valid = empty)",
        "description": "Zero stock across Norepinephrine and all curated substitutes; clean abstention with a full rejection log.",
        "patient": pat_i,
        "primary_id": "PW_NE",
        "dlkg": dlkg_i,
        "expected_status": "CRISIS_ESCALATION",
    }

    # Scenario J: Corrupt PIS Payload (Negative stock = -5 across PIS vasopressor feed)
    dlkg_j = build_base_dlkg()
    for res_id in ["RES_NE", "RES_VASO", "RES_EPI", "RES_DOPA"]:
        dlkg_j.resources[res_id].stock_level = -5.0
    pat_j = PatientState("PT-SCEN-J", 62, "F", 54.0, 4.3, 10, 62.0, 32.0, 422, [], [], "CVC", ["R65.21"])
    scenarios["Scenario J"] = {
        "title": "Scenario J: Corrupted PIS Telemetry Payload (Stock = -5)",
        "description": "Malformed negative stock value rejected by Algorithm 1 integrity check; defaults to safe escalation.",
        "patient": pat_j,
        "primary_id": "PW_NE",
        "dlkg": dlkg_j,
        "expected_status": "CRISIS_ESCALATION",
    }

    # Scenario K: Negative Control (All Safe, In Stock, Fresh, CVC & Pump Ready)
    dlkg_k = build_base_dlkg()
    pat_k = PatientState("PT-SCEN-K", 58, "M", 55.0, 3.9, 9, 72.0, 28.0, 415, [], [], "CVC", ["R65.21"])
    scenarios["Scenario K"] = {
        "title": "Scenario K: Negative Control (Primary Safe, In Stock & Fresh)",
        "description": "Norepinephrine passes all safety gates and has 30 fresh vials + pump ready; returns PRIMARY_VERIFIED without unnecessary alert.",
        "patient": pat_k,
        "primary_id": "PW_NE",
        "dlkg": dlkg_k,
        "expected_status": "PRIMARY_VERIFIED",
    }

    return scenarios


def _naive_in_stock(pathway: CarePathway, dlkg: DualLayerKnowledgeGraph) -> bool:
    """Quantity-only check used by Baseline B2 (ignores freshness, integrity, expiry, formulary)."""
    for rid, q in pathway.required_resources:
        r = dlkg.resources.get(rid)
        if r is None or r.stock_level is None or not (r.stock_level >= q):
            return False
    return True


def _compute_b1_recommendation(primary_id: str, dlkg: DualLayerKnowledgeGraph) -> str:
    """Baseline B1: Conventional Sepsis CDSS (outputs primary p_0 unconditionally)."""
    return dlkg.pathways[primary_id].drug_name


def _compute_b2_recommendation(primary_id: str, dlkg: DualLayerKnowledgeGraph) -> Optional[str]:
    """Baseline B2: Inventory-Only Substitution (p_0 if stock >= q, else first in-stock alternative, no safety filtering)."""
    p0 = dlkg.pathways[primary_id]
    if _naive_in_stock(p0, dlkg):
        return p0.drug_name
    for cand in dlkg.get_curated_alternatives(primary_id):
        if _naive_in_stock(cand, dlkg):
            return cand.drug_name
    return None


def _judge_against_eq1_oracle(
    recommended_drug: Optional[str],
    patient: PatientState,
    primary_id: str,
    dlkg: DualLayerKnowledgeGraph,
) -> str:
    """
    Judges any system output against the Eq. (1) safe-and-feasible set P_act:
      - ACTIONABLE: recommended drug is in P_act (both SAFE and Algorithm-1 feasible)
      - NON-ACTIONABLE: recommended drug is UNSAFE, UNKNOWN, stale, or lacks equipment/stock
      - NONE: silent / no recommendation emitted
    """
    if recommended_drug is None:
        return "NONE"
    p0 = dlkg.pathways[primary_id]
    prim_ok = (evaluate_safety_gate(p0, patient).status == "SAFE") and (run_algorithm_1(p0, dlkg).mask_m == 1)
    if prim_ok:
        actionable_drugs = [p0.drug_name]
    else:
        actionable_drugs = [
            c.drug_name
            for c in dlkg.get_curated_alternatives(primary_id)
            if (evaluate_safety_gate(c, patient).status == "SAFE") and (run_algorithm_1(c, dlkg).mask_m == 1)
        ]
    return "ACTIONABLE" if recommended_drug in actionable_drugs else "NON-ACTIONABLE"


def evaluate_all_scenarios_and_baselines() -> pd.DataFrame:
    """
    Executes all 11 canonical scenarios (A–K) across Proposed RG-CDSS and computes
    Baselines B1 (Conventional CDSS) and B2 (Inventory-Only) directly against Eq. (1).
    """
    registry = get_scenario_registry()
    rows = []

    for key, item in registry.items():
        if not key.startswith("Scenario"):
            continue
        patient = item["patient"]
        pid = item["primary_id"]
        dlkg = item["dlkg"]

        decision: DecisionOutput = run_algorithm_2(patient, pid, dlkg)
        top_rec = decision.ranked_candidates[0].pathway.drug_name if decision.ranked_candidates else None
        top_score = decision.ranked_candidates[0].score if decision.ranked_candidates else 0.0

        b1_drug = _compute_b1_recommendation(pid, dlkg)
        b2_drug = _compute_b2_recommendation(pid, dlkg)

        b1_outcome = _judge_against_eq1_oracle(b1_drug, patient, pid, dlkg)
        b2_outcome = _judge_against_eq1_oracle(b2_drug, patient, pid, dlkg)
        rg_outcome = "ESCALATE (ABSTAIN)" if decision.status == "CRISIS_ESCALATION" else _judge_against_eq1_oracle(top_rec, patient, pid, dlkg)

        rows.append({
            "Scenario": key,
            "Title": item["title"],
            "Expected State": item["expected_status"],
            "RG-CDSS State": decision.status,
            "Top Action": top_rec if top_rec else "ABSTAIN -> ESCALATE",
            "Composite Score": top_score,
            "Blocked Count": len(decision.rejection_log),
            "Conforms to Spec": (decision.status == item["expected_status"]),
            "B1 (Conventional CDSS)": b1_outcome,
            "B2 (Inventory-Only)": b2_outcome,
            "RG-CDSS (Proposed)": rg_outcome,
        })

    return pd.DataFrame(rows)
