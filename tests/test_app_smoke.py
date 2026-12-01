"""
End-to-end smoke tests of the Streamlit UI with Streamlit's AppTest harness (skipped if Streamlit is absent).
Settings live in a modal dialog, so the tests set them through st.session_state["settings"], exactly as
"Apply & close" does.
"""
from pathlib import Path

import pytest

st_testing = pytest.importorskip("streamlit.testing.v1")

from rgcdss.scenarios import get_scenario_registry  # noqa: E402

APP = str(Path(__file__).resolve().parent.parent / "app.py")
PAGE_KEYS = ["decision", "whatif", "graph", "conformance", "verification", "fhir", "about"]


def _errors(at):
    return [getattr(e, "value", str(e)) for e in at.exception]


def _new(scenario=None, page=None):
    at = st_testing.AppTest.from_file(APP, default_timeout=120)
    if scenario is not None:
        at.session_state["settings"] = {"scenario": scenario, "mode": "weighted", "profile": "Default (0.50 / 0.30 / 0.20)", "w1": 0.5, "w2": 0.3}
    if page is not None:
        at.session_state["page"] = page
    return at.run()


def test_app_starts_without_exceptions():
    assert len(_new().exception) == 0


def test_side_menu_contains_only_pages_and_the_settings_entry():
    at = _new()
    assert len(at.sidebar.selectbox) == 0 and len(at.sidebar.radio) == 0 and len(at.sidebar.slider) == 0
    for key in [f"nav_{p}" for p in PAGE_KEYS] + ["open_settings"]:
        assert at.sidebar.button(key=key) is not None


@pytest.mark.parametrize("scenario", list(get_scenario_registry().keys()))
def test_every_scenario_renders_on_decision_page(scenario):
    at = _new(scenario=scenario)
    assert len(at.exception) == 0, _errors(at)
    expected = get_scenario_registry()[scenario]["expected_status"]
    assert any(expected in m.value for m in at.markdown)


@pytest.mark.parametrize("page", PAGE_KEYS)
def test_every_page_renders(page):
    at = _new()
    at.sidebar.button(key=f"nav_{page}").click().run()
    assert at.session_state["page"] == page
    assert len(at.exception) == 0, _errors(at)


def test_whatif_edit_is_kept_when_switching_pages():
    at = _new(scenario="Scenario K", page="whatif")
    [c for c in at.checkbox if "Allergy status undocumented" in c.label][0].check().run()
    at.sidebar.button(key="nav_decision").click().run()
    assert len(at.exception) == 0, _errors(at)
    assert any("CRISIS_ESCALATION" in m.value for m in at.markdown)


def test_one_click_perturbation_pump_outage_escalates():
    at = _new(scenario="Scenario K", page="whatif")
    at.button(key="pert_2").click().run()
    assert len(at.exception) == 0, _errors(at)
    assert any("CRISIS_ESCALATION" in m.value for m in at.markdown)
    at.button(key="pert_reset").click().run()
    assert any("PRIMARY_VERIFIED" in m.value for m in at.markdown)


def test_verification_lab_runs_conformance_checks():
    at = _new(page="verification")
    at.select_slider(key="v_n").set_value(500).run()
    at.button(key="v_run_conf").click().run()
    assert len(at.exception) == 0, _errors(at)
    assert any("12/12" in m.value for m in at.markdown)
