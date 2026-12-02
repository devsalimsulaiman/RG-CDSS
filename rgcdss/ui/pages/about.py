"""About & limits page: method, limitations, reproducibility and citation."""
from __future__ import annotations

import streamlit as st

from rgcdss.ui import components as C

DOI = "10.5281/zenodo.24749341"  # version 1.6.0 (version 1.5.0: 10.5281/zenodo.24706347)


def render(ctx) -> None:
    left, right = st.columns([1.3, 1], gap="large")
    with left:
        st.markdown(C.section("What this prototype demonstrates"), unsafe_allow_html=True)
        st.markdown(
            "When a first-line therapy cannot be given, a conventional decision-support tool may still recommend it, and a stock-only tool "
            "may suggest a substitute that is unsafe for *this* patient. The prototype implements and exercises a deterministic alternative:\n\n"
            "1. **Safety first.** Every candidate is screened against the patient (interactions, allergies, organ function, QTc, line access, "
            "antibiogram). Missing, invalid or implausible inputs yield `UNKNOWN`, which is never treated as safe.\n"
            "2. **Then executability.** Only safe candidates are checked against inventory and device telemetry: values must be finite, "
            "in range, fresh, sufficient, unexpired and on formulary.\n"
            "3. **Rank or abstain.** Survivors are ranked transparently (Eq. 3). If none survive, the system abstains and prepares an "
            "escalation notice.\n"
            "4. **Audit everything.** Each decision produces a FHIR-style bundle recording what was blocked and why.")
        st.markdown(C.section("Limits you should know about"), unsafe_allow_html=True)
        st.warning(
            "All patients, inventories, thresholds, interaction rules, tier values and substitution edges are synthetic or illustrative. "
            "Vasopressin and epinephrine are guideline add-on agents; the substitution edges and tier values (G_rank, in tiers_config.json) "
            "are the authors' placeholders for a local shortage-contingency policy, not derived from any guideline. The verification "
            "harness shares the safety rule table with the implementation, so it cannot detect a wrong or missing clinical rule. "
            "The tool has not been clinically validated, is not a medical device and must not be used for patient care.")
    with right:
        st.markdown(C.section("Reproducibility"), unsafe_allow_html=True)
        st.code("python -m pip install -r requirements-lock.txt\npython -m pytest\npython verify_extras.py --json results/run.json\n"
                "python -m streamlit run app.py", language="bash")
        st.markdown(f"Software version **{ctx.version}** · seeds 11 (v1.4.0 generator) and 2026 (balanced generator) · "
                    "archived v1.4.0 latency logs in `results/`.")
        st.markdown(C.section("How to cite"), unsafe_allow_html=True)
        st.markdown(f"Sulaiman SL, Che Lah NS, Haron NS, Garba A, Sulaiman AB, Mamman H, Adamu S. *DL-KG & Resource-Gated Sepsis CDSS (RG-CDSS): reference "
                    f"implementation*, version {ctx.version}. Zenodo; 2026. [doi:{DOI}](https://doi.org/{DOI}).")
        st.caption("Companion manuscript: A Dual-Layer Knowledge Graph and HL7 FHIR-Aligned Architecture for Resource-Aware Sepsis "
                   "Decision Support (formal specification, reference implementation and conformance verification).")
