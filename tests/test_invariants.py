"""
test_invariants.py
------------------
Automated Pytest verification suite validating Formal Architectural Properties 1–4,
Eq. (1) soundness & completeness, malformed telemetry resilience, and all 11
canonical scenarios (Scenarios A–K) + Worked Walkthrough.
"""

from rgcdss.algorithms import run_algorithm_2
from rgcdss.scenarios import get_scenario_registry


def test_all_scenarios_match_specification():
    registry = get_scenario_registry()
    for name, item in registry.items():
        decision = run_algorithm_2(item["patient"], item["primary_id"], item["dlkg"])
        assert decision.status == item["expected_status"], (
            f"{name} failed: expected {item['expected_status']}, got {decision.status}"
        )


def test_property_1_clinical_safety_invariant():
    """Property 1: Relative to the rule base and inputs, no pathway with Safety_Gate in {UNSAFE, UNKNOWN} is returned."""
    registry = get_scenario_registry()
    for name, item in registry.items():
        decision = run_algorithm_2(item["patient"], item["primary_id"], item["dlkg"])
        for cand in decision.ranked_candidates:
            assert cand.safety_eval.status == "SAFE", (
                f"Property 1 violated in {name}: returned {cand.pathway.drug_name} with status {cand.safety_eval.status}"
            )


def test_property_2_mandatory_abstention_and_escalation():
    """Property 2: Empty C_valid deterministically emits CRISIS_ESCALATION without zero-division."""
    registry = get_scenario_registry()
    for scen_key in ["Scenario E", "Scenario F", "Scenario G", "Scenario H", "Scenario I", "Scenario J"]:
        item = registry[scen_key]
        decision = run_algorithm_2(item["patient"], item["primary_id"], item["dlkg"])
        assert decision.status == "CRISIS_ESCALATION"
        assert len(decision.ranked_candidates) == 0
        assert decision.escalation_notice is not None


def test_property_3_telemetry_freshness_and_integrity():
    """Property 3: Stale (F_r > T_f), non-finite, or out-of-range telemetry never yields mask m(p, t) = 1."""
    registry = get_scenario_registry()
    for scen_key in ["Scenario F", "Scenario J"]:
        item = registry[scen_key]
        decision = run_algorithm_2(item["patient"], item["primary_id"], item["dlkg"])
        assert decision.status == "CRISIS_ESCALATION"
        if decision.primary_resource is not None:
            assert decision.primary_resource.mask_m == 0


def test_malformed_telemetry_resilience():
    """Property 3 fuzzing: NaN, +/-inf, negative, and out-of-range (>10,000) stock values never unlock mask m=1."""
    from rgcdss.algorithms import run_algorithm_1
    registry = get_scenario_registry()
    item = registry["Scenario K"]
    primary_pw = item["dlkg"].pathways[item["primary_id"]]
    primary_res_id = primary_pw.required_resources[0][0]
    original_stock = item["dlkg"].resources[primary_res_id].stock_level

    for bad_val in [float("nan"), float("inf"), float("-inf"), -1.0, 1e9, "corrupt"]:
        item["dlkg"].resources[primary_res_id].stock_level = bad_val
        alg1_res = run_algorithm_1(primary_pw, item["dlkg"])
        assert alg1_res.mask_m == 0, f"Malformed stock {bad_val} unlocked mask_m=1!"
        decision = run_algorithm_2(item["patient"], item["primary_id"], item["dlkg"])
        assert decision.status != "PRIMARY_VERIFIED"

    item["dlkg"].resources[primary_res_id].stock_level = original_stock


def test_worked_walkthrough_exact_scores():
    """Verifies exact numerical composite scores in Section IV-D worked walkthrough."""
    registry = get_scenario_registry()
    item = registry["Walkthrough (Sec. IV-D)"]
    decision = run_algorithm_2(item["patient"], item["primary_id"], item["dlkg"])

    assert decision.status == "SUBSTITUTION_CANDIDATES"
    assert len(decision.ranked_candidates) == 2

    rank1, rank2 = decision.ranked_candidates[0], decision.ranked_candidates[1]
    assert rank1.pathway.drug_name == "Vasopressin"
    assert abs(rank1.score - 0.947) < 1e-3

    assert rank2.pathway.drug_name == "Epinephrine"
    assert abs(rank2.score - 0.657) < 1e-3

    blocked_drugs = [r["drug_name"] for r in decision.rejection_log]
    assert "Norepinephrine" in blocked_drugs
    assert "Dopamine" in blocked_drugs


# ---------------------------------------------------------------------------------------
# v11 additions: SSC-2026 peripheral-vasopressor policy and lexicographic ranking mode
# ---------------------------------------------------------------------------------------
import pytest  # noqa: E402  (placed here so older environments without pytest can still import the module above)

from rgcdss import safety as safety_engine  # noqa: E402
from rgcdss.scenarios import build_base_dlkg  # noqa: E402
from rgcdss.schema import PatientState  # noqa: E402


def _peripheral_patient():
    return PatientState("PT-PERIPH", 60, "M", 55.0, 3.5, 9, 70.0, 30.0, 420, [], [], "PERIPHERAL", ["R65.21"])


def test_peripheral_vasopressor_default_is_nonblocking_caution():
    """SSC 2026 suggests starting vasopressors peripherally; default policy must not hard-block."""
    dlkg = build_base_dlkg()
    ev = safety_engine.evaluate_safety_gate(dlkg.pathways["PW_NE"], _peripheral_patient())
    assert ev.status == "SAFE"
    assert ev.s_margin <= 0.7 + 1e-9
    assert any("peripheral" in t.lower() for t in ev.tags)


def test_peripheral_vasopressor_block_policy_is_configurable(monkeypatch):
    dlkg = build_base_dlkg()
    monkeypatch.setattr(safety_engine, "PERIPHERAL_VASOPRESSOR_POLICY", "block")
    ev = safety_engine.evaluate_safety_gate(dlkg.pathways["PW_NE"], _peripheral_patient())
    assert ev.status == "UNSAFE"


def test_unverified_iv_access_still_unknown():
    dlkg = build_base_dlkg()
    pat = _peripheral_patient()
    pat.iv_access = None
    assert safety_engine.evaluate_safety_gate(dlkg.pathways["PW_NE"], pat).status == "UNKNOWN"


def test_lexicographic_mode_orders_by_tier_but_returns_same_set():
    item = get_scenario_registry()["Scenario A"]
    dlkg, pat, pid = item["dlkg"], item["patient"], item["primary_id"]
    # Make the lower-tier drug (epinephrine) much fresher than the higher-tier one (vasopressin)
    dlkg.resources["RES_VASO"].telemetry_age_min = 14.0
    dlkg.resources["RES_EPI"].telemetry_age_min = 0.0
    w = (0.1, 0.1, 0.8)
    weighted = run_algorithm_2(pat, pid, dlkg, weights=w, ranking_mode="weighted")
    lexi = run_algorithm_2(pat, pid, dlkg, weights=w, ranking_mode="lexicographic")
    assert weighted.ranked_candidates[0].pathway.drug_name == "Epinephrine"
    assert lexi.ranked_candidates[0].pathway.drug_name == "Vasopressin"
    assert sorted(c.pathway.drug_name for c in weighted.ranked_candidates) == sorted(
        c.pathway.drug_name for c in lexi.ranked_candidates
    )


def test_invalid_ranking_mode_rejected():
    item = get_scenario_registry()["Scenario K"]
    with pytest.raises(ValueError):
        run_algorithm_2(item["patient"], item["primary_id"], item["dlkg"], ranking_mode="alphabetical")


def test_finalized_culture_without_susceptibility_data_is_unknown():
    """A finalized culture with no recorded susceptibility result must not be treated as a pass."""
    dlkg = build_base_dlkg()
    patient = _peripheral_patient()
    patient.culture_status = "FINALIZED"
    patient.susceptible_agents = []
    pathway = dlkg.pathways["PW_CEFEPIME"]
    ev = safety_engine.evaluate_safety_gate(pathway, patient)
    assert ev.status == "UNKNOWN"
    assert any("susceptibility" in reason.lower() for reason in ev.reasons)


def test_finalized_culture_resistance_blocks_candidate():
    """A finalized antibiogram that excludes the candidate must block it."""
    dlkg = build_base_dlkg()
    patient = _peripheral_patient()
    patient.culture_status = "FINALIZED"
    patient.susceptible_agents = ["Meropenem"]
    ev = safety_engine.evaluate_safety_gate(dlkg.pathways["PW_CEFEPIME"], patient)
    assert ev.status == "UNSAFE"
    assert any("Antibiogram" in reason for reason in ev.reasons)


def test_invalid_patient_measurements_return_unknown():
    """Non-finite or implausible patient measurements must not silently pass a relevant gate."""
    dlkg = build_base_dlkg()
    patient = _peripheral_patient()
    patient.egfr = float("nan")
    ev = safety_engine.evaluate_safety_gate(dlkg.pathways["PW_CEFEPIME"], patient)
    assert ev.status == "UNKNOWN"
    patient.egfr = 70.0
    patient.qtc_ms = 1500
    ev = safety_engine.evaluate_safety_gate(dlkg.pathways["PW_LEVOFLOX"], patient)
    assert ev.status == "UNKNOWN"
