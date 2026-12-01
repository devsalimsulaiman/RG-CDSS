"""Knowledge-graph page: safety-first cross-layer view (pathways on top, Layer 2 resources below)."""
from __future__ import annotations

import textwrap

import plotly.graph_objects as go
import streamlit as st

from rgcdss.algorithms import run_algorithm_1
from rgcdss.report import plain_reason
from rgcdss.safety import evaluate_safety_gate
from rgcdss.ui.compat import show_plot
from rgcdss.ui.theme import PALETTE


def render(ctx) -> None:
    patient, dlkg, primary_id = ctx.patient, ctx.dlkg, ctx.primary_id
    st.markdown(
        '<span class="muted">Top row: Layer 1 care pathways (colour = safety / executability). Bottom row: Layer 2 assets. '
        "Edges are <code>Requires_Resource</code> links. Edges of pathways blocked by the safety gate are never evaluated "
        "(safety-first), which is why they are dotted grey.</span>",
        unsafe_allow_html=True,
    )
    pw_ids = [primary_id] + dlkg.alternatives.get(primary_id, [])
    res_ids = []
    for pid in pw_ids:
        for rid, _q in dlkg.pathways[pid].required_resources:
            if rid not in res_ids:
                res_ids.append(rid)

    safety_by_pw = {pid: evaluate_safety_gate(dlkg.pathways[pid], patient) for pid in pw_ids}
    alg1_by_pw = {pid: run_algorithm_1(dlkg.pathways[pid], dlkg) for pid in pw_ids if safety_by_pw[pid].status == "SAFE"}

    def _xpos(i: int, n: int) -> float:
        return 0.5 if n <= 1 else i / (n - 1)

    pos = {pid: (_xpos(i, len(pw_ids)), 1.0) for i, pid in enumerate(pw_ids)}
    pos.update({rid: (_xpos(i, len(res_ids)), 0.0) for i, rid in enumerate(res_ids)})

    edge_groups = {"verified": ([], [], [], []), "blocked": ([], [], [], []), "not_eval": ([], [], [], [])}
    res_state = {rid: set() for rid in res_ids}
    for pid in pw_ids:
        pw = dlkg.pathways[pid]
        audit = {a.resource_id: a for a in alg1_by_pw[pid].audit_log} if pid in alg1_by_pw else {}
        for rid, q in pw.required_resources:
            if pid not in alg1_by_pw:
                grp, note = "not_eval", f"not evaluated (pathway {safety_by_pw[pid].status} at the safety gate)"
            elif rid not in audit:
                grp, note = "not_eval", "not evaluated (an earlier dependency already failed)"
            elif audit[rid].status == "VERIFIED":
                grp, note = "verified", "VERIFIED"
            else:
                grp, note = "blocked", plain_reason(audit[rid].status)
            res_state[rid].add(grp)
            rec = dlkg.resources[rid]
            xs, ys, mids, hover = edge_groups[grp]
            x0, y0 = pos[pid]
            x1, y1 = pos[rid]
            xs.extend([x0, x1, None])
            ys.extend([y0, y1, None])
            mids.append(((x0 + x1) / 2, (y0 + y1) / 2))
            hover.append(
                f"<b>{pw.drug_name} → {rec.resource_name}</b><br>Q_req = {q:g} · stock = {rec.stock_level} · "
                f"age = {rec.telemetry_age_min} / {rec.freshness_bound_tf:g} min<br>{note}"
            )

    fig_kg = go.Figure()
    styles = {
        "verified": ("Requires_Resource · verified (m = 1)", dict(width=2.6, color=PALETTE["green"])),
        "blocked": ("Requires_Resource · blocked (m = 0)", dict(width=2.6, color=PALETTE["red"], dash="dash")),
        "not_eval": ("Requires_Resource · not evaluated", dict(width=1.4, color=PALETTE["grey"], dash="dot")),
    }
    for grp, (xs, ys, mids, hover) in edge_groups.items():
        if not xs:
            continue
        label, line = styles[grp]
        fig_kg.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=line, hoverinfo="none", name=label))
        fig_kg.add_trace(go.Scatter(
            x=[m[0] for m in mids], y=[m[1] for m in mids], mode="markers",
            marker=dict(size=12, color=line["color"], opacity=0.0), hovertext=hover, hoverinfo="text", showlegend=False,
        ))

    node_cats = {
        "ok": ("Safe and executable", PALETTE["green"]),
        "inf": ("Safe, not executable", "#B7791F"),
        "unsafe": ("Blocked: UNSAFE", PALETTE["red"]),
        "unknown": ("Blocked: UNKNOWN", PALETTE["violet"]),
    }
    cat_of = {}
    for pid in pw_ids:
        s = safety_by_pw[pid].status
        if s == "UNSAFE":
            cat_of[pid] = "unsafe"
        elif s == "UNKNOWN":
            cat_of[pid] = "unknown"
        else:
            cat_of[pid] = "ok" if alg1_by_pw[pid].mask_m == 1 else "inf"
    for cat, (label, colour) in node_cats.items():
        ids = [pid for pid in pw_ids if cat_of[pid] == cat]
        if not ids:
            continue
        hover_nodes = []
        for i in ids:
            h = (f"<b>{dlkg.pathways[i].drug_name}</b><br>{dlkg.pathways[i].regimen_text}<br>Safety: {safety_by_pw[i].status}"
                 f"<br>G_rank = {dlkg.pathways[i].guideline_rank_g:.2f} (placeholder)")
            if safety_by_pw[i].status != "SAFE":
                h += "<br><i>" + "; ".join(safety_by_pw[i].reasons)[:220] + "</i>"
            hover_nodes.append(h)
        fig_kg.add_trace(go.Scatter(
            x=[pos[i][0] for i in ids], y=[pos[i][1] for i in ids], mode="markers+text",
            text=[("★ " if i == primary_id else "") + dlkg.pathways[i].drug_name for i in ids], textposition="top center",
            hovertext=hover_nodes, hoverinfo="text",
            marker=dict(size=30, color=colour, line=dict(width=2, color="white")), name=f"Layer 1 · {label}",
        ))

    res_colour = {"verified": PALETTE["teal"], "blocked": PALETTE["red"], "none": PALETTE["grey"]}
    for rid in res_ids:
        states = res_state[rid]
        kind = "blocked" if "blocked" in states else "verified" if "verified" in states else "none"
        rec = dlkg.resources[rid]
        fig_kg.add_trace(go.Scatter(
            x=[pos[rid][0]], y=[pos[rid][1]], mode="markers+text",
            text=["<br>".join(textwrap.wrap(rec.resource_name, 14)) + f"<br><b>stock {rec.stock_level}</b>"], textposition="bottom center",
            hovertext=[f"<b>{rec.resource_name}</b><br>Stock: {rec.stock_level} · age {rec.telemetry_age_min} / T_f {rec.freshness_bound_tf:g} min"
                       f"<br>Expired: {rec.is_expired} · Formulary: {rec.formulary_approved}<br>Location: {rec.location}"],
            hoverinfo="text", marker=dict(size=26, symbol="square", color=res_colour[kind], line=dict(width=2, color="white")), showlegend=False,
        ))
    fig_kg.update_layout(
        font=dict(family="Inter, Segoe UI, Arial, sans-serif", size=13, color=PALETTE["text"]),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor=PALETTE["surface"],
        hovermode="closest", height=600, margin=dict(l=20, r=20, t=30, b=90),
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False, range=[-0.18, 1.18]),
        yaxis=dict(showgrid=False, zeroline=False, tickvals=[0.0, 1.0],
                   ticktext=["<b>Layer 2</b><br>operational", "<b>Layer 1</b><br>bio-clinical"], range=[-0.75, 1.35]),
        legend=dict(orientation="h", y=-0.12, x=0.5, xanchor="center"),
    )
    show_plot(fig_kg)
    st.caption("★ marks the primary order p₀. Circles = Layer 1 care pathways, squares = Layer 2 resources (teal = verified, red = blocked, grey = not evaluated). "
               "Hover over nodes and edge midpoints for quantities, feed age and reasons. Use the camera icon to export a PNG for figures.")
