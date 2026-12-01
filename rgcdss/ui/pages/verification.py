"""Verification lab: re-run the conformance harness, coverage, mutation analysis and latency protocol in the browser."""
from __future__ import annotations

import json
import statistics
from datetime import datetime, timezone

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from rgcdss import __version__
from rgcdss.algorithms import run_algorithm_2
from rgcdss.latency import environment_info, environment_sentence, measure, summarise
from rgcdss.mutation import CHECKS, mutation_analysis
from rgcdss.scenarios import get_scenario_registry
from rgcdss.ui import components as C
from rgcdss.ui.compat import call_stretch, show_df, show_plot
from rgcdss.ui.theme import PALETTE
from rgcdss.verification import canonical_conformance, run_fuzz, safety_first_violations

STATES = ["PRIMARY_VERIFIED", "SUBSTITUTION_CANDIDATES", "CRISIS_ESCALATION"]
STATE_COLOURS = [PALETTE["green"], "#B7791F", PALETTE["red"]]
FONT = dict(family="Inter, Segoe UI, Arial, sans-serif", size=13, color=PALETTE["text"])


def _store():
    return st.session_state.setdefault("verif", {})


def render(ctx) -> None:
    res = _store()
    st.markdown('<div class="defbox"><b>What this page does.</b> It re-runs the checks behind Section V of the manuscript on <i>this</i> '
                "computer. The oracle re-implements the Algorithm 1 mask independently but <b>reuses the safety rule table</b>, so it tests "
                "control flow, telemetry-integrity handling and Eq. (1) set membership, not the clinical correctness of the rules. "
                "For numbers to report, run <code>python verify_extras.py</code> (full sample sizes) and archive its output.</div>",
                unsafe_allow_html=True)

    tab_conf, tab_mut, tab_lat = st.tabs(["① Conformance & coverage", "② Mutation analysis", "③ Latency protocol"])

    # ---------------------------------------------------------------- conformance
    with tab_conf:
        a, b, c = st.columns([1, 1, 1])
        n = a.select_slider("Randomized cases per run", options=[500, 1000, 2000, 5000, 10000, 20000], value=2000, key="v_n")
        gen = b.radio("Case generator", ["v1.4.0", "balanced"], horizontal=True, key="v_gen",
                      help="v1.4.0 reproduces the archived logs (seed 11); 'balanced' draws mostly valid inputs so that every decision state is exercised.")
        seed = int(c.number_input("Seed", 0, 10**6, 11 if gen == "v1.4.0" else 2026, key=f"v_seed_{gen}"))
        if call_stretch(st.button, "▶ Run conformance checks", type="primary", key="v_run_conf"):
            bar = st.progress(0.0, text="Canonical cases…")
            ok, total, failed = canonical_conformance()
            out = {"canonical": (ok, total, failed)}
            for i, malformed in enumerate((False, True)):
                label = "malformed" if malformed else "finite"
                out[label] = run_fuzz(n, malformed, seed, gen, progress=lambda f, i=i, label=label: bar.progress(
                    min(1.0, 0.05 + 0.4 * (i + f)), text=f"Randomized cases ({label} telemetry)… {int(100 * f)}%"))
            bar.progress(0.9, text="Safety-first ordering (instrumented)…")
            out["safety_first"] = safety_first_violations(min(n, 2000), seed, gen)
            bar.progress(1.0, text="Done")
            out["meta"] = {"n": n, "generator": gen, "seed": seed}
            res["conf"] = out
            st.toast("Conformance checks finished", icon="✅")
        out = res.get("conf")
        if out:
            ok, total, failed = out["canonical"]
            viol = out["finite"]["violations"] + out["malformed"]["violations"] + \
                out["finite"]["lexicographic_set_mismatches"] + out["malformed"]["lexicographic_set_mismatches"]
            k = st.columns(4)
            k[0].markdown(C.kpi("Canonical cases", f"{ok}/{total}", "conform to Eq. (1)"), unsafe_allow_html=True)
            k[1].markdown(C.kpi("Randomized cases", f"{2 * out['meta']['n']:,}", f"{out['meta']['generator']} generator, seed {out['meta']['seed']}"), unsafe_allow_html=True)
            k[2].markdown(C.kpi("Conformance violations", f"{viol}", "status or candidate-set mismatch"), unsafe_allow_html=True)
            k[3].markdown(C.kpi("Safety-first violations", f"{out['safety_first']}", "stock lookup before SAFE"), unsafe_allow_html=True)
            fig = go.Figure()
            for s, colr in zip(STATES, STATE_COLOURS):
                ys = ["finite telemetry", "malformed telemetry"]
                xs = [out["finite"]["status_counts"].get(s, 0), out["malformed"]["status_counts"].get(s, 0)]
                fig.add_trace(go.Bar(y=ys, x=xs, name=s, orientation="h", marker_color=colr, text=xs, textposition="inside"))
            fig.update_layout(barmode="stack", height=230, margin=dict(l=10, r=10, t=10, b=10), font=FONT,
                              legend=dict(orientation="h", y=-0.35), xaxis_title="Cases", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor=PALETTE["surface"])
            st.markdown(C.section("Coverage: decision state reached by the randomized cases"), unsafe_allow_html=True)
            show_plot(fig)
            st.caption("A conformance result is only as informative as the branches it reaches. With the v1.4.0 generator most cases end in "
                       "escalation, because missing or invalid values are drawn often; the balanced generator exercises all three states.")

    # ---------------------------------------------------------------- mutation analysis
    with tab_mut:
        st.caption("Each mutant injects one deliberate fault into a copy of the decision code. A good harness should fail (\"kill\") every mutant. "
                   "This tests the tests; it says nothing about clinical validity.")
        nm = st.select_slider("Randomized cases per check", options=[200, 500, 1000, 2000], value=500, key="v_nm")
        if call_stretch(st.button, "▶ Run mutation analysis", type="primary", key="v_run_mut"):
            bar = st.progress(0.0, text="Preparing mutants…")
            rows = mutation_analysis(nm, progress=lambda f, mid: bar.progress(f, text=f"Mutant {mid}…" if mid != "done" else "Done"))
            res["mut"] = {"rows": rows, "n": nm}
            st.toast(f"Mutation analysis: {sum(r['killed'] for r in rows)}/{len(rows)} mutants killed", icon="🧬")
        mut = res.get("mut")
        if mut:
            rows = mut["rows"]
            killed = sum(r["killed"] for r in rows)
            st.markdown(C.kpi("Mutants killed", f"{killed}/{len(rows)}", f"n = {mut['n']} randomized cases per check"), unsafe_allow_html=True)
            show_df(pd.DataFrame([{"Mutant": r["id"], "Injected fault": r["fault"], "Result": "✅ killed" if r["killed"] else "⚠️ survived",
                                   "Detected by": ", ".join(r["killed_by"]) or "—"} for r in rows]))
            st.caption("Checks: " + " · ".join(f"{k} = {v}" for k, v in CHECKS.items()))

    # ---------------------------------------------------------------- latency
    with tab_lat:
        st.markdown('<div class="defbox"><b>Metric: per-decision computation time.</b> Wall-clock time of one in-memory call of '
                    "<code>run_algorithm_2()</code> on the worked walkthrough: safety gate for every evaluated pathway, Algorithm 1, scoring, "
                    "ranking and rejection log. <b>Not included:</b> user-interface rendering, FHIR serialization, disk and network I/O, "
                    "EHR/PIS queries. Single thread, <code>time.perf_counter_ns()</code>. Machine-specific; not an end-to-end or deployment latency.</div>",
                    unsafe_allow_html=True)
        a, b = st.columns(2)
        reps = a.select_slider("Timed repetitions", options=[500, 1000, 2000, 5000], value=2000, key="v_reps")
        warm = b.select_slider("Discarded warm-up calls", options=[0, 100, 500], value=0, key="v_warm",
                               help="The manuscript's headline value (Section V) uses 2,000 repetitions without warm-up.")
        if call_stretch(st.button, "▶ Measure", type="primary", key="v_run_lat"):
            it = get_scenario_registry()["Walkthrough (Sec. IV-D)"]
            fn = lambda: run_algorithm_2(it["patient"], it["primary_id"], it["dlkg"])  # noqa: E731
            with st.spinner("Timing…"):
                ts = measure(fn, reps=reps, warmup=warm)
            res["lat"] = {"times": ts, "summary": summarise(ts), "reps": reps, "warmup": warm, "env": environment_info()}
        lat = res.get("lat")
        if lat:
            s = lat["summary"]
            k = st.columns(4)
            k[0].markdown(C.kpi("Median", f"{s['median']:.3f} ms", f"n = {s['n']:,}"), unsafe_allow_html=True)
            k[1].markdown(C.kpi("95th percentile", f"{s['p95']:.3f} ms", "nearest-rank"), unsafe_allow_html=True)
            k[2].markdown(C.kpi("Maximum", f"{s['max']:.3f} ms", "sensitive to OS scheduling"), unsafe_allow_html=True)
            k[3].markdown(C.kpi("Mean ± SD", f"{s['mean']:.3f} ± {s['sd']:.3f}", "ms"), unsafe_allow_html=True)
            ts = lat["times"]
            cap = sorted(ts)[int(0.99 * (len(ts) - 1))]
            fig = go.Figure(go.Histogram(x=[t for t in ts if t <= cap], nbinsx=60, marker_color=PALETTE["teal"]))
            fig.add_vline(x=s["median"], line_dash="dash", line_color=PALETTE["ink"], annotation_text="median")
            fig.update_layout(height=260, margin=dict(l=10, r=10, t=20, b=10), font=FONT, xaxis_title="ms per decision (≤ 99th percentile shown)",
                              yaxis_title="calls", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor=PALETTE["surface"])
            show_plot(fig)
            st.caption("Environment: " + environment_sentence(lat["env"]))

    # ---------------------------------------------------------------- export
    if res:
        export = {"software_version": __version__, "exported_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  "note": "Interactive re-run from the Verification lab; use verify_extras.py output for reported values."}
        if "conf" in res:
            export["conformance"] = {k: v for k, v in res["conf"].items()}
        if "mut" in res:
            export["mutation"] = res["mut"]
        if "lat" in res:
            export["latency"] = {k: v for k, v in res["lat"].items() if k != "times"} | {"median_of_times": statistics.median(res["lat"]["times"])}
        st.download_button("⬇️ Download these results (.json)", json.dumps(export, indent=2, default=str),
                           file_name="rgcdss_verification_run.json", mime="application/json", key="v_dl")
