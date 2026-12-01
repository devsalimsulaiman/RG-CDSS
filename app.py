"""
app.py  --  Streamlit interface of the RG-CDSS reference prototype (v1.5.0).

    python -m streamlit run app.py

NON-CLINICAL RESEARCH PROTOTYPE. Synthetic patients and inventory, illustrative institution-configurable
rules, simulation only. Not a medical device and not validated for clinical use.

Structure
  rgcdss/            decision logic (schema, safety gate, Algorithms 1-2, FHIR-style audit, scenarios,
                     verification harness, mutation analysis, latency protocol) -- no Streamlit import
  rgcdss/ui/         theme (design tokens + CSS), HTML components, one module per page
  app.py (this file) session state, side menu, settings dialog, what-if state and the page router
"""
from __future__ import annotations

import copy
from types import SimpleNamespace

import streamlit as st

from rgcdss import __version__ as VERSION
from rgcdss.algorithms import run_algorithm_2
from rgcdss.report import STATUS_META, pipeline_counts
from rgcdss.safety import PERIPHERAL_VASOPRESSOR_POLICY
from rgcdss.scenarios import get_scenario_registry
from rgcdss.tiers import tier_config_summary
from rgcdss.ui import components as C
from rgcdss.ui.compat import call_stretch
from rgcdss.ui.pages import about, conformance, decision, fhir, graph, verification, whatif
from rgcdss.ui.theme import CSS

st.set_page_config(page_title="RG-CDSS · Resource-gated sepsis decision support (research prototype)",
                   page_icon="🩺", layout="wide", initial_sidebar_state="expanded")
st.markdown(CSS, unsafe_allow_html=True)

# ---------------------------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------------------------
PAGES = [
    ("decision", "🩺", "Decision", "Outcome, decision pipeline, ranked options and blocked pathways for the selected scenario.", decision),
    ("whatif", "🧪", "What-if lab", "Change patient data and inventory telemetry and watch the decision respond.", whatif),
    ("graph", "🕸️", "Knowledge graph", "Safety-first, cross-layer view of care pathways and the resources they require.", graph),
    ("conformance", "📊", "Scenarios A–K", "Computed Eq. (1) conformance and baseline comparison on the canonical scenarios.", conformance),
    ("verification", "✅", "Verification lab", "Re-run the conformance harness, coverage, mutation analysis and the latency protocol.", verification),
    ("fhir", "🔗", "FHIR audit", "FHIR-style R4 audit and provenance bundle for the current decision.", fhir),
    ("about", "ℹ️", "About & limits", "Method, limitations, reproducibility and citation.", about),
]
PAGE_IDS = [p[0] for p in PAGES]
PAGE_BY_ID = {p[0]: p for p in PAGES}


def _qp_get(name: str):
    try:
        value = st.query_params.get(name)
    except Exception:  # noqa: BLE001
        return None
    return value[0] if isinstance(value, (list, tuple)) and value else value


def _go(page_id: str) -> None:
    st.session_state["page"] = page_id
    try:
        st.query_params["page"] = page_id
    except Exception:  # noqa: BLE001
        pass


if "page" not in st.session_state:
    initial = _qp_get("page")
    st.session_state["page"] = initial if initial in PAGE_IDS else "decision"
page = st.session_state["page"] if st.session_state["page"] in PAGE_IDS else "decision"

st.session_state.setdefault("reset_n", 0)
st.session_state.setdefault("overrides", {})
st.session_state.setdefault("whatif_epoch", {})

registry = get_scenario_registry()
scenario_names = list(registry.keys())


def scenario_label(key: str) -> str:
    if key.startswith("Walkthrough"):
        return "★ Worked walkthrough · septic-shock vasopressor shortage"
    return registry[key]["title"].replace("Scenario ", "", 1).replace(": ", " · ", 1)


WEIGHT_PROFILES = {
    "Default (0.50 / 0.30 / 0.20)": (0.50, 0.30, 0.20),
    "Tier-focused (0.70 / 0.20 / 0.10)": (0.70, 0.20, 0.10),
    "Freshness-focused (0.20 / 0.20 / 0.60)": (0.20, 0.20, 0.60),
    "Custom": None,
}
DEFAULT_SETTINGS = {"scenario": scenario_names[0], "mode": "weighted", "profile": "Default (0.50 / 0.30 / 0.20)", "w1": 0.50, "w2": 0.30}
settings = {**DEFAULT_SETTINGS, **st.session_state.get("settings", {})}
if settings["scenario"] not in registry:
    settings["scenario"] = scenario_names[0]
if settings["mode"] not in ("weighted", "lexicographic"):
    settings["mode"] = "weighted"
if settings["profile"] not in WEIGHT_PROFILES:
    settings["profile"] = DEFAULT_SETTINGS["profile"]
st.session_state["settings"] = settings


def resolve_weights(cfg: dict):
    preset = WEIGHT_PROFILES[cfg["profile"]]
    if preset is not None:
        return preset
    w1_ = min(max(float(cfg["w1"]), 0.0), 1.0)
    w2_ = min(max(float(cfg["w2"]), 0.0), round(1.0 - w1_, 2))
    return (w1_, w2_, round(max(0.0, 1.0 - w1_ - w2_), 2))


selected = settings["scenario"]
ranking_mode = settings["mode"]
w1, w2, w3 = resolve_weights(settings)
preset = registry[selected]
pristine = get_scenario_registry()[selected]


# ---------------------------------------------------------------------------------------------
# Settings dialog (scenario, ranking, safeguards); values are committed only by "Apply & close"
# ---------------------------------------------------------------------------------------------
def _settings_body() -> None:
    cur = st.session_state["settings"]
    st.markdown("##### 1 · Scenario")
    sel = st.selectbox("Scenario", scenario_names, index=scenario_names.index(cur["scenario"]), format_func=scenario_label,
                       label_visibility="collapsed", key="dlg_scenario",
                       help="The worked walkthrough (Sec. IV-D) and canonical scenarios A–K (Table I).")
    st.caption(registry[sel]["description"])
    exp_ = STATUS_META[registry[sel]["expected_status"]]
    st.markdown(C.chip("Expected by specification:", "info", f'{exp_["icon"]} {registry[sel]["expected_status"]}'), unsafe_allow_html=True)

    st.markdown("##### 2 · Ranking")
    mode_label = st.radio("Ranking mode", ["Weighted score (Eq. 3)", "Lexicographic (P&T tier first)"],
                          index=0 if cur["mode"] == "weighted" else 1, key="dlg_mode", horizontal=True,
                          help="Both modes return the same candidate set; only the order can differ.")
    names = list(WEIGHT_PROFILES.keys())
    profile = st.selectbox("Weight profile", names, index=names.index(cur["profile"]), key="dlg_profile")
    d_w1, d_w2 = float(cur["w1"]), float(cur["w2"])
    if WEIGHT_PROFILES[profile] is not None:
        pw1, pw2, pw3 = WEIGHT_PROFILES[profile]
    else:
        d_w1 = st.slider("w₁ · P&T tier (G_rank)", 0.0, 1.0, float(cur["w1"]), 0.05, key="dlg_w1")
        w2_max = round(1.0 - d_w1, 2)
        if w2_max <= 0.0:
            d_w2 = 0.0
            st.caption("w₂ is fixed at 0 because w₁ = 1.")
        else:
            if st.session_state.get("dlg_w2", 0.0) > w2_max:
                st.session_state["dlg_w2"] = w2_max
            d_w2 = st.slider("w₂ · Safety margin (S_margin)", 0.0, w2_max, min(float(cur["w2"]), w2_max), 0.05, key="dlg_w2")
        pw1, pw2, pw3 = d_w1, d_w2, round(max(0.0, 1.0 - d_w1 - d_w2), 2)
    st.caption(f"Score(c) = {pw1:.2f}·G_rank + {pw2:.2f}·S_margin + {pw3:.2f}·F_norm  (weights sum to 1)")
    tiers = tier_config_summary()
    st.caption(f"**Tier values (G_rank) are the authors' placeholders**, loaded from `{tiers['source']}`; "
               "they are not derived from any guideline and must be set by a local P&T committee before any real use.")

    st.markdown("##### 3 · Safeguards")
    if st.button("↺ Reset all what-if edits", key="dlg_reset", help="Restore every scenario exactly as defined in the manuscript."):
        st.session_state["overrides"].clear()
        st.session_state["reset_n"] += 1
        st.rerun()
    with st.expander("Architectural invariants (always on)"):
        st.markdown("- The safety gate runs **before** any stock lookup\n- `UNKNOWN` is never treated as `SAFE`\n"
                    "- Missing, non-finite, negative, out-of-range or stale feeds are masked\n"
                    "- Abstain and escalate when `C_valid = ∅`\n- Clinician sign-off is mandatory")
    st.caption(f"Peripheral-vasopressor policy: **{PERIPHERAL_VASOPRESSOR_POLICY}** (non-blocking caution by default).")
    st.divider()
    b_apply, b_cancel = st.columns(2)
    if b_apply.button("Apply & close", type="primary", key="dlg_apply"):
        st.session_state["settings"] = {"scenario": sel, "mode": "weighted" if mode_label.startswith("Weighted") else "lexicographic",
                                        "profile": profile, "w1": float(d_w1), "w2": float(d_w2)}
        st.rerun()
    if b_cancel.button("Cancel", key="dlg_cancel"):
        st.rerun()


_dialog = getattr(st, "dialog", None) or getattr(st, "experimental_dialog", None)
open_settings = _dialog("⚙️ Scenario & settings", width="large")(_settings_body) if _dialog else None

# ---------------------------------------------------------------------------------------------
# Side menu: brand, pages, settings entry, context summary
# ---------------------------------------------------------------------------------------------
with st.sidebar:
    st.markdown(
        '<div class="brand"><div class="brand-mark" aria-hidden="true">🩺</div><div>'
        '<div class="brand-title">RG-CDSS</div>'
        f'<div class="brand-sub">Dual-layer knowledge graph · resource-gated sepsis decision support · v{VERSION}</div></div></div>',
        unsafe_allow_html=True)
    st.markdown('<div class="side-label">Pages</div>', unsafe_allow_html=True)
    for pid, icon, label, hint, _mod in PAGES:
        call_stretch(st.button, f"{icon}  {label}", key=f"nav_{pid}", type="primary" if pid == page else "secondary",
                     on_click=_go, args=(pid,), help=hint)
    st.markdown('<div class="side-sep"></div>', unsafe_allow_html=True)
    if open_settings is not None:
        if call_stretch(st.button, "⚙️  Scenario & settings", key="open_settings",
                        help="Choose the scenario, ranking mode and weights; reset what-if edits."):
            open_settings()
    else:  # very old Streamlit
        with st.expander("⚙️ Scenario & settings"):
            _settings_body()
    mode_txt = "lexicographic" if ranking_mode == "lexicographic" else "weighted"
    st.markdown(f'<div class="side-ctx"><b>Scenario</b><br>{scenario_label(selected)}<br><b>Ranking</b> {mode_txt} · '
                f'<b>w</b> {w1:.2f}/{w2:.2f}/{w3:.2f}</div>', unsafe_allow_html=True)
    st.markdown('<div class="side-foot">Research prototype · simulation only · not for clinical use.</div>', unsafe_allow_html=True)

# ---------------------------------------------------------------------------------------------
# Scenario state: pristine -> stored what-if overrides -> (what-if page widgets) -> decision
# ---------------------------------------------------------------------------------------------
patient, dlkg, primary_id = preset["patient"], preset["dlkg"], preset["primary_id"]
store_key = f"{selected}|{st.session_state['reset_n']}"
ov = st.session_state["overrides"].setdefault(store_key, {"patient": {}, "inv": {}})
PATIENT_FIELDS = ["map_mmhg", "lactate_mmol_l", "egfr", "alt_u_l", "qtc_ms", "allergies", "active_meds",
                  "iv_access", "icd10_codes", "culture_status", "susceptible_agents"]


def apply_overrides(pat, kg, store) -> None:
    for fld, val in store["patient"].items():
        setattr(pat, fld, copy.deepcopy(val))
    for rid, rec_ov in store["inv"].items():
        rec = kg.resources.get(rid)
        if rec is not None:
            rec.stock_level, rec.telemetry_age_min = rec_ov["stock"], rec_ov["age"]
            rec.is_expired, rec.formulary_approved = rec_ov["expired"], rec_ov["formulary"]


def snapshot_overrides(pat, kg) -> dict:
    return {"patient": {f: copy.deepcopy(getattr(pat, f)) for f in PATIENT_FIELDS},
            "inv": {rid: {"stock": r.stock_level, "age": r.telemetry_age_min, "expired": r.is_expired, "formulary": r.formulary_approved}
                    for rid, r in kg.resources.items()}}


apply_overrides(patient, dlkg, ov)

_, cur_icon, cur_label, cur_hint, cur_mod = PAGE_BY_ID[page]
st.markdown(C.research_ribbon(), unsafe_allow_html=True)
st.markdown(C.page_header(cur_icon, cur_label, cur_hint, VERSION), unsafe_allow_html=True)
ctx_slot = st.container()

state = SimpleNamespace(
    patient=patient, dlkg=dlkg, primary_id=primary_id, preset=preset, pristine=pristine, selected=selected,
    store_key=store_key, snapshot_overrides=snapshot_overrides, version=VERSION, scenario_label=scenario_label,
)

live_strip = None
if page == "whatif":
    live_strip = st.container()
    whatif.render_inputs(state)

try:
    decision_out = run_algorithm_2(patient, primary_id, dlkg, weights=(w1, w2, w3), ranking_mode=ranking_mode)
except ValueError as exc:
    st.error(f"Invalid settings: {exc}")
    st.stop()

modified = (patient != pristine["patient"]) or any(dlkg.resources[k] != pristine["dlkg"].resources[k] for k in dlkg.resources)
meta = STATUS_META[decision_out.status]
counts = pipeline_counts(decision_out, len(dlkg.alternatives.get(primary_id, [])))

with ctx_slot:
    st.markdown(
        '<div class="ctx-row">' + C.chip("Scenario:", "info", scenario_label(selected))
        + C.chip("Ranking:", "", "lexicographic (tier first)" if ranking_mode == "lexicographic" else "weighted score")
        + C.chip("Weights:", "", f"{w1:.2f} / {w2:.2f} / {w3:.2f}")
        + (C.chip("✏️ what-if edits applied", "warn") if modified else "") + "</div>",
        unsafe_allow_html=True)

ctx = SimpleNamespace(**vars(state), decision=decision_out, meta=meta, counts=counts, modified=modified,
                      w1=w1, w2=w2, w3=w3, ranking_mode=ranking_mode, registry=registry)

if page == "whatif":
    with live_strip:
        whatif.render_summary(ctx)
else:
    cur_mod.render(ctx)

st.session_state["_prev_page"] = page
