"""FHIR audit page: AuditEvent, Provenance, DetectedIssue and CommunicationRequest for the current decision."""
from __future__ import annotations

import json

import streamlit as st

from rgcdss.fhir import build_fhir_bundle
from rgcdss.ui import components as C


def render(ctx) -> None:
    st.markdown('<div class="defbox"><b>FHIR R4, base-validated.</b> A <i>collection</i> Bundle with one AuditEvent, one Provenance, '
                "one DetectedIssue per blocked pathway and a CommunicationRequest on escalation. Resource shapes follow HL7 FHIR R4, "
                "and since v1.6.0 the bundle passes the HL7 FHIR Validator against base R4 (0 errors; no terminology server, "
                "no implementation-guide profiles).</div>", unsafe_allow_html=True)
    bundle = build_fhir_bundle(ctx.decision)
    by_type = {}
    for e in bundle["entry"]:
        by_type.setdefault(e["resource"]["resourceType"], []).append(e["resource"])
    cols = st.columns(max(1, len(by_type)))
    for col, (rtype, items) in zip(cols, by_type.items()):
        col.markdown(C.kpi(rtype, str(len(items)), "resource(s) in bundle"), unsafe_allow_html=True)
    tabs = st.tabs(["Bundle"] + list(by_type))
    with tabs[0]:
        st.code(json.dumps(bundle, indent=2), language="json")
    for tab, rtype in zip(tabs[1:], by_type):
        with tab:
            for item in by_type[rtype]:
                st.json(item, expanded=True)
    st.download_button("⬇️ Download bundle (.json)", json.dumps(bundle, indent=2), file_name="rgcdss_bundle.json",
                       mime="application/json", key="fhir_dl")
