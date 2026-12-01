"""
test_report.py
--------------
Unit tests for the presentation helpers in report.py (pure Python; no Streamlit required).
"""

from rgcdss.report import (
    STATUS_META,
    apply_resource_edits,
    build_decision_report_md,
    patient_snapshot,
    pipeline_counts,
    plain_reason,
    read_version,
    resource_dataframe,
)
from rgcdss.algorithms import run_algorithm_1, run_algorithm_2
from rgcdss.scenarios import get_scenario_registry


def _run(name, **kw):
    item = get_scenario_registry()[name]
    return item, run_algorithm_2(item["patient"], item["primary_id"], item["dlkg"], **kw)


def test_status_meta_covers_every_decision_state():
    for name, item in get_scenario_registry().items():
        assert item["expected_status"] in STATUS_META


def test_pipeline_counts_substitution_scenario():
    item, dec = _run("Scenario B")
    n_alt = len(item["dlkg"].alternatives[item["primary_id"]])
    c = pipeline_counts(dec, n_alt)
    assert c["considered"] == 1 + n_alt
    assert c["safety_cleared"] == c["considered"] - c["safety_blocked"]
    assert c["feasible"] == len(dec.ranked_candidates)
    assert c["feasible"] == c["safety_cleared"] - c["resource_blocked"]


def test_pipeline_counts_primary_verified_does_not_evaluate_alternatives():
    item, dec = _run("Scenario K")
    c = pipeline_counts(dec, 3)
    assert dec.status == "PRIMARY_VERIFIED"
    assert c["evaluated_alternatives"] == 0 and c["feasible"] == 1


def test_plain_reason_maps_codes_and_passes_safety_text_through():
    assert "freshness" in plain_reason("STALE_TELEMETRY_EXCEEDS_Tf").lower()
    assert plain_reason("[Gate A - DDI] something") == "[Gate A - DDI] something"


def test_patient_snapshot_flags_unknown_fields():
    item = get_scenario_registry()["Scenario H"]  # allergy status undocumented
    flags = {label: unk for label, _v, unk in patient_snapshot(item["patient"])}
    assert flags["Allergies"] is True


def test_blank_inventory_cell_becomes_missing_telemetry_and_masks_pathway():
    item = get_scenario_registry()["Scenario K"]
    dlkg = item["dlkg"]
    df = resource_dataframe(dlkg)
    df.loc[df["ID"] == "RES_NE", "Stock"] = float("nan")
    apply_resource_edits(dlkg, df)
    assert dlkg.resources["RES_NE"].stock_level is None
    assert run_algorithm_1(dlkg.pathways[item["primary_id"]], dlkg).mask_m == 0


def test_decision_report_contains_disclaimer_outcome_and_rejections():
    item, dec = _run("Scenario B")
    md = build_decision_report_md(
        title=item["title"], patient=item["patient"], decision=dec,
        weights=(0.5, 0.3, 0.2), ranking_mode="weighted", modified=False, version=read_version(),
    )
    assert "NON-CLINICAL" in md and dec.status in md and "Dopamine" in md
