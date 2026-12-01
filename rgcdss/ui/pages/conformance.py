"""Scenarios A-K page: computed Eq. (1) conformance and B1/B2 baseline comparison (Table I)."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from rgcdss.report import OUTCOME_ICON
from rgcdss.scenarios import evaluate_all_scenarios_and_baselines
from rgcdss.ui import components as C
from rgcdss.ui.compat import show_df, show_plot
from rgcdss.ui.theme import CHART_COLOURS, PALETTE
from rgcdss.verification import b2_order_sensitivity


@st.cache_data(show_spinner=False)
def _bench() -> pd.DataFrame:
    return evaluate_all_scenarios_and_baselines()


@st.cache_data(show_spinner=False)
def _sens() -> pd.DataFrame:
    return pd.DataFrame(b2_order_sensitivity())


def render(ctx) -> None:
    st.markdown('<div class="defbox"><b>How to read this page.</b> Each of the 11 scenarios is a single hand-built instance. Outputs are judged '
                "against Eq. (1), the safe-and-feasible set P<sub>act</sub>, with default weights. The counts illustrate failure modes of "
                "simple baselines; they are <b>not</b> performance estimates. B1 is deliberately minimal (always outputs p₀). "
                "Baseline B3 (LLM/RAG) is not implemented.</div>", unsafe_allow_html=True)
    df = _bench()
    n = len(df)
    cols = ["B1 (Conventional CDSS)", "B2 (Inventory-Only)", "RG-CDSS (Proposed)"]
    non_act = {c: int((df[c] == "NON-ACTIONABLE").sum()) for c in cols}
    k = st.columns(4)
    k[0].markdown(C.kpi("RG-CDSS matches specification", f"{int(df['Conforms to Spec'].sum())} / {n}", "expected decision state"), unsafe_allow_html=True)
    k[1].markdown(C.kpi("RG-CDSS non-actionable", f"{non_act[cols[2]]} / {n}", "unsafe, unknown, stale or unavailable"), unsafe_allow_html=True)
    k[2].markdown(C.kpi("B2 inventory-only non-actionable", f"{non_act[cols[1]]} / {n}", "order-sensitive, see below"), unsafe_allow_html=True)
    k[3].markdown(C.kpi("B1 conventional non-actionable", f"{non_act[cols[0]]} / {n}", "always outputs p₀"), unsafe_allow_html=True)

    rows = []
    for col in cols:
        vc = df[col].value_counts()
        for cat, key in (("ACTIONABLE", "ACTIONABLE"), ("ESCALATE (ABSTAIN)", "ESCALATE"), ("NONE", "NONE"), ("NON-ACTIONABLE", "NON-ACTIONABLE")):
            rows.append({"System": col, "Outcome": OUTCOME_ICON[cat], "Scenarios": int(vc.get(cat, 0)), "key": key})
    plot_df = pd.DataFrame(rows)
    fig = px.bar(plot_df, y="System", x="Scenarios", color="Outcome", text="Scenarios", orientation="h",
                 color_discrete_map={OUTCOME_ICON[c]: CHART_COLOURS[k] for c, k in (("ACTIONABLE", "ACTIONABLE"), ("ESCALATE (ABSTAIN)", "ESCALATE"),
                                                                                 ("NONE", "NONE"), ("NON-ACTIONABLE", "NON-ACTIONABLE"))})
    fig.update_traces(textposition="inside", insidetextanchor="middle")
    fig.update_layout(xaxis=dict(range=[0, n], dtick=1, title="Scenarios (A–K)"), yaxis=dict(title="", autorange="reversed"), height=300,
                      margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h", y=-0.3, x=0), barmode="stack",
                      font=dict(family="Inter, Segoe UI, Arial, sans-serif", size=13, color=PALETTE["text"]),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor=PALETTE["surface"])
    st.markdown(C.section("Outcome per system over Scenarios A–K"), unsafe_allow_html=True)
    show_plot(fig)

    st.markdown(C.section("Scenario table (Table I of the manuscript)"), unsafe_allow_html=True)
    t = df[["Scenario", "Title", "Expected State", "RG-CDSS State", "Top Action", "Composite Score"] + cols + ["Conforms to Spec"]].copy()
    for col in cols:
        t[col] = t[col].map(lambda v: OUTCOME_ICON.get(v, v))
    t["Conforms to Spec"] = t["Conforms to Spec"].map(lambda b: "✅ yes" if b else "❌ no")
    show_df(t)
    st.download_button("⬇️ Download table (.csv)", df.to_csv(index=False).encode("utf-8"), file_name="rgcdss_scenarios_A-K.csv",
                       mime="text/csv", key="conf_csv_dl")

    st.markdown(C.section("Sensitivity of baseline B2 to the order of the Alternative_To list"), unsafe_allow_html=True)
    s = _sens()
    s = s[s["orders"] > 1]
    st.caption("B2 returns the first in-stock alternative, so its outcome depends on an arbitrary list order. Every order is enumerated below. "
               "The B2 count reported in Table I uses the shipped order.")
    show_df(s.rename(columns={"scenario": "Scenario", "orders": "Orders enumerated", "ACTIONABLE": "Actionable",
                              "NON-ACTIONABLE": "Non-actionable", "NONE": "No output"}))
