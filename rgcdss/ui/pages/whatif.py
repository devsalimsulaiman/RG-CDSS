"""What-if lab: edit Layer 1 patient state and Layer 2 telemetry; one-click perturbations."""
from __future__ import annotations

import streamlit as st

from rgcdss.algorithms import MAX_PLAUSIBLE_STOCK
from rgcdss.report import apply_resource_edits, resource_dataframe
from rgcdss.ui import components as C
from rgcdss.ui.compat import call_stretch

PERTURBATIONS = [
    ("📉 Stock-out p₀", "Sets the first required resource of p₀ to 0 units."),
    ("⏱️ Stale feeds", "Sets every telemetry age to 45 min (> T_f = 15 min)."),
    ("🔌 Pump outage", "Sets the smart-infusion-pump count to 0."),
    ("❔ No allergy data", "Allergy status becomes unknown (→ UNKNOWN for every pathway)."),
    ("💊 Meds unverified", "Medication reconciliation becomes unknown."),
]


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def _apply_perturbation(state, idx: int) -> None:
    snap = state.snapshot_overrides(state.patient, state.dlkg)
    if idx == 0:
        rid = state.dlkg.pathways[state.primary_id].required_resources[0][0]
        snap["inv"][rid]["stock"] = 0.0
    elif idx == 1:
        for v in snap["inv"].values():
            v["age"] = 45.0
    elif idx == 2 and "RES_PUMP" in snap["inv"]:
        snap["inv"]["RES_PUMP"]["stock"] = 0.0
    elif idx == 3:
        snap["patient"]["allergies"] = None
    elif idx == 4:
        snap["patient"]["active_meds"] = None
    st.session_state["overrides"][state.store_key] = snap
    st.session_state["whatif_epoch"][state.store_key] = st.session_state["whatif_epoch"].get(state.store_key, 0) + 1


def render_inputs(state) -> None:
    patient, dlkg, p0 = state.patient, state.dlkg, state.pristine["patient"]
    epoch = st.session_state["whatif_epoch"].get(state.store_key, 0)
    kp = f"{state.store_key}|e{epoch}"

    st.markdown(C.section("One-click perturbations"), unsafe_allow_html=True)
    cols = st.columns(len(PERTURBATIONS) + 1)
    for i, (label, hint) in enumerate(PERTURBATIONS):
        if call_stretch(cols[i].button, label, key=f"pert_{i}", help=hint):
            _apply_perturbation(state, i)
            st.rerun()
    if call_stretch(cols[-1].button, "↺ Restore", key="pert_reset", help="Discard the what-if edits for this scenario."):
        st.session_state["overrides"][state.store_key] = {"patient": {}, "inv": {}}
        st.session_state["whatif_epoch"][state.store_key] = epoch + 1
        st.rerun()

    st.markdown(C.section("Layer 1 · Patient state"), unsafe_allow_html=True)
    st.caption("Ticking “not available” simulates missing data, which yields UNKNOWN and blocks automated selection. Edits persist across pages.")
    c1, c2, c3 = st.columns(3, gap="large")
    with c1:
        st.markdown("**Haemodynamics & labs**")
        patient.map_mmhg = st.number_input("MAP (mmHg)", 20.0, 140.0, float(_clamp(patient.map_mmhg, 20.0, 140.0)), 1.0, key=f"{kp}|map")
        patient.lactate_mmol_l = st.number_input("Lactate (mmol/L)", 0.0, 25.0, float(_clamp(patient.lactate_mmol_l, 0.0, 25.0)), 0.1, key=f"{kp}|lac")
        if st.checkbox("eGFR not available (UNKNOWN)", value=patient.egfr is None, key=f"{kp}|egfr_na"):
            patient.egfr = None
        else:
            base = patient.egfr if patient.egfr is not None else (p0.egfr if p0.egfr is not None else 60.0)
            patient.egfr = st.number_input("eGFR (mL/min/1.73m²)", 2.0, 140.0, float(_clamp(base, 2.0, 140.0)), 1.0, key=f"{kp}|egfr")
        if st.checkbox("ALT not available (UNKNOWN)", value=patient.alt_u_l is None, key=f"{kp}|alt_na"):
            patient.alt_u_l = None
        else:
            base = patient.alt_u_l if patient.alt_u_l is not None else (p0.alt_u_l if p0.alt_u_l is not None else 30.0)
            patient.alt_u_l = st.number_input("ALT (U/L)", 0.0, 3000.0, float(_clamp(base, 0.0, 3000.0)), 1.0, key=f"{kp}|alt")
        if st.checkbox("QTc not available (UNKNOWN)", value=patient.qtc_ms is None, key=f"{kp}|qtc_na"):
            patient.qtc_ms = None
        else:
            base = patient.qtc_ms if patient.qtc_ms is not None else (p0.qtc_ms if p0.qtc_ms is not None else 430)
            patient.qtc_ms = int(st.number_input("QTc (ms)", 300, 700, int(_clamp(base, 300, 700)), 5, key=f"{kp}|qtc"))
    with c2:
        st.markdown("**Allergies, co-medications, access**")
        allergy_opts = sorted({"Penicillin", "Sulfonamide", "Latex"} | set(p0.allergies or []) | set(patient.allergies or []))
        if st.checkbox("Allergy status undocumented (UNKNOWN)", value=patient.allergies is None, key=f"{kp}|al_na"):
            patient.allergies = None
        else:
            patient.allergies = st.multiselect("Documented allergies (empty = verified none)", allergy_opts,
                                               default=list(patient.allergies or []), key=f"{kp}|al")
        med_opts = sorted({"Amiodarone", "Linezolid", "Heparin", "Vancomycin"} | set(p0.active_meds or []) | set(patient.active_meds or []))
        if st.checkbox("Medication list unverified (UNKNOWN)", value=patient.active_meds is None, key=f"{kp}|med_na"):
            patient.active_meds = None
        else:
            patient.active_meds = st.multiselect("Active medications (empty = verified none)", med_opts,
                                                 default=list(patient.active_meds or []), key=f"{kp}|med")
        iv_opts = ["CVC", "PERIPHERAL", "UNVERIFIED"]
        iv_cur = patient.iv_access if patient.iv_access in ("CVC", "PERIPHERAL") else "UNVERIFIED"
        choice = st.selectbox("IV access", iv_opts, index=iv_opts.index(iv_cur), key=f"{kp}|iv",
                              help="Peripheral access is a non-blocking caution for vasopressors by default.")
        patient.iv_access = None if choice == "UNVERIFIED" else choice
    with c3:
        st.markdown("**Diagnoses & microbiology**")
        icd_labels = {"R65.21": "R65.21 Septic shock", "A41.9": "A41.9 Sepsis, unspecified", "I48.91": "I48.91 Atrial fibrillation",
                      "I45.81": "I45.81 Long QT syndrome", "N17.9": "N17.9 Acute kidney injury"}
        icd_opts = list(dict.fromkeys(list(icd_labels) + list(p0.icd10_codes) + list(patient.icd10_codes)))
        patient.icd10_codes = st.multiselect("Active diagnoses (ICD-10)", icd_opts, default=list(patient.icd10_codes),
                                             format_func=lambda c: icd_labels.get(c, c), key=f"{kp}|icd")
        cult = ["PENDING", "FINALIZED"]
        patient.culture_status = st.selectbox("Culture status", cult, index=cult.index(patient.culture_status), key=f"{kp}|cult")
        if patient.culture_status == "FINALIZED":
            abx = [p.drug_name for p in dlkg.pathways.values() if p.is_empiric_broad_spectrum]
            patient.susceptible_agents = st.multiselect("Susceptible agents (antibiogram)", abx,
                                                        default=[a for a in patient.susceptible_agents if a in abx], key=f"{kp}|susc")
            if not patient.susceptible_agents:
                st.caption("A finalized culture without a recorded susceptibility result yields UNKNOWN for empiric broad-spectrum agents.")
        else:
            patient.susceptible_agents = []

    st.markdown(C.section("Layer 2 · Simulated inventory & device telemetry"), unsafe_allow_html=True)
    st.caption(f"Clear a cell to simulate a missing feed; negative values or values above {MAX_PLAUSIBLE_STOCK:,} simulate corrupt payloads; "
               "an age above T_f simulates a stale feed.")
    base_key, ep_key = f"inv_base|{kp}", f"inv_epoch|{kp}"
    if st.session_state.get("_prev_page") != "whatif" or base_key not in st.session_state:
        st.session_state[ep_key] = st.session_state.get(ep_key, 0) + 1
        st.session_state[base_key] = resource_dataframe(dlkg)
    edited = call_stretch(st.data_editor, st.session_state[base_key], hide_index=True, num_rows="fixed",
                          disabled=["ID", "Resource", "Freshness bound T_f (min)"], column_config={"ID": None},
                          key=f"{kp}|inv|{st.session_state[ep_key]}")
    apply_resource_edits(dlkg, edited)
    st.session_state["overrides"][state.store_key] = state.snapshot_overrides(patient, dlkg)


def render_summary(ctx) -> None:
    d = ctx.decision
    top = ""
    if d.ranked_candidates:
        c = d.ranked_candidates[0]
        top = f" — top option {c.pathway.drug_name} (score {c.score:.3f})"
    kind = {"PRIMARY_VERIFIED": "ok", "SUBSTITUTION_CANDIDATES": "warn", "CRISIS_ESCALATION": "bad"}[d.status]
    st.markdown('<div class="ctx-row" role="status" aria-live="polite">'
                + C.chip("Live result:", kind, f"{ctx.meta['icon']} {d.status}{top}")
                + (C.chip("✏️ edited from preset", "warn") if ctx.modified else "") + "</div>", unsafe_allow_html=True)
    st.caption("Open **Decision** in the side menu for the full explanation; your edits are kept.")
