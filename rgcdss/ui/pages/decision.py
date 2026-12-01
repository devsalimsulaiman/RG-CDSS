"""Decision page: outcome, decision pipeline, ranked options, blocked pathways, downloads."""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from rgcdss.fhir import build_fhir_bundle
from rgcdss.report import build_decision_report_md, patient_snapshot, plain_reason, stage_family
from rgcdss.ui import components as C
from rgcdss.ui.compat import show_df


def render(ctx) -> None:
    d, meta = ctx.decision, ctx.meta
    st.markdown(f"#### {ctx.preset['title']}")
    if ctx.modified:
        st.markdown(C.chip("✏️ Modified in the What-if lab — differs from the manuscript scenario", "warn"), unsafe_allow_html=True)
    st.markdown(C.status_card(d.status, meta), unsafe_allow_html=True)
    st.markdown(C.pipeline(ctx.counts, len(d.ranked_candidates), d.status == "PRIMARY_VERIFIED"), unsafe_allow_html=True)
    if d.status == "PRIMARY_VERIFIED":
        st.caption("The primary order was verified directly, so substitutes were not evaluated (no unnecessary substitution alert).")

    st.markdown(C.section("Patient snapshot · Layer 1"), unsafe_allow_html=True)
    chips = [C.chip(f"{'❔ ' if unk else ''}{label}:", "unknown" if unk else "", value) for label, value, unk in patient_snapshot(ctx.patient)]
    st.markdown('<div class="ctx-row">' + "".join(chips) + "</div>", unsafe_allow_html=True)
    st.caption(f"Primary order p₀: **{d.primary_pathway.drug_name}** · safety gate: **{d.primary_safety.status}**. "
               "❔ marks missing or unverified data, which yields UNKNOWN and blocks automated selection.")

    left, right = st.columns([1.25, 1.0], gap="large")
    with left:
        st.markdown(C.section("Verified primary pathway" if d.status == "PRIMARY_VERIFIED" else "Safe and executable options · ranked"),
                    unsafe_allow_html=True)
        if d.ranked_candidates:
            html = []
            for c in d.ranked_candidates:
                loc = c.resource_eval.audit_log[0].location if c.resource_eval.audit_log else "—"
                parts = [(f"Tier w₁·G_rank ({c.g_rank:.2f}, placeholder)", ctx.w1 * c.g_rank, "tier"),
                         (f"Safety w₂·S_margin ({c.s_margin:.2f})", ctx.w2 * c.s_margin, "safety"),
                         (f"Freshness w₃·F_norm ({c.f_norm:.3f})", ctx.w3 * c.f_norm, "fresh")]
                html.append(C.option_card(c.rank, c.pathway.drug_name, c.pathway.regimen_text, c.score, parts, loc, c.safety_eval.tags))
            st.markdown("".join(html), unsafe_allow_html=True)
            if ctx.ranking_mode == "lexicographic":
                st.caption("Lexicographic mode: candidates are ordered by P&T tier first; the score only breaks ties.")
            else:
                st.caption("Bar length = weighted contribution to Eq. (3). Tier values are the authors' placeholders, not clinical recommendations.")
        else:
            st.markdown(C.chip("No pathway is both SAFE and executable · C_valid = ∅", "bad"), unsafe_allow_html=True)
            if d.escalation_notice:
                with st.expander("Escalation notice (simulation only — nothing is sent)", expanded=True):
                    st.json(d.escalation_notice)

    with right:
        st.markdown(C.section("Blocked pathways and why"), unsafe_allow_html=True)
        if d.rejection_log:
            cards = []
            for r in d.rejection_log:
                fam = stage_family(r["stage"])
                reasons = [x.strip() for x in plain_reason(r["reason"]).split(";") if x.strip()]
                cards.append(C.blocked_card(r["drug_name"], r["stage"], reasons, r["reason"] if fam == "resource" else None))
            st.markdown("".join(cards), unsafe_allow_html=True)
        else:
            st.markdown(C.chip("✅ Nothing was blocked", "ok"), unsafe_allow_html=True)
        with st.expander("Layer 2 resource trace (Algorithm 1)"):
            rows = []
            evals = ([(d.primary_pathway.drug_name, d.primary_resource)] if d.primary_resource else []) + \
                    [(c.pathway.drug_name, c.resource_eval) for c in d.ranked_candidates if c.pathway.pathway_id != d.primary_pathway.pathway_id]
            for name, ev in evals:
                for a in ev.audit_log:
                    rows.append({"Pathway": name, "Resource": a.resource_name, "Result": a.status,
                                 "Stock / need": f"{a.stock_level} / {a.q_req:g}", "Age / bound (min)": f"{a.telemetry_age_min} / {a.freshness_bound_tf:g}"})
            if rows:
                show_df(pd.DataFrame(rows))
            else:
                st.caption("No resource checks were reached (blocked earlier by the safety gate).")

    st.divider()
    report_md = build_decision_report_md(title=ctx.preset["title"], patient=ctx.patient, decision=d,
                                         weights=(ctx.w1, ctx.w2, ctx.w3), ranking_mode=ctx.ranking_mode,
                                         modified=ctx.modified, version=ctx.version)
    safe_name = ctx.selected.split(" ")[0].replace("/", "")
    c1, c2, c3 = st.columns([1, 1, 2.2])
    c1.download_button("⬇️ Decision report (.md)", report_md, file_name=f"rgcdss_report_{safe_name}_{d.status}.md", mime="text/markdown")
    c2.download_button("⬇️ FHIR-style bundle (.json)", json.dumps(build_fhir_bundle(d), indent=2),
                       file_name="rgcdss_bundle.json", mime="application/json", key="dec_bundle_dl")
    c3.caption("Simulation artefacts for specification verification only.")
