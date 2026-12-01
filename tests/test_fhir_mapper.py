from rgcdss.fhir import build_fhir_bundle
from rgcdss.algorithms import run_algorithm_2
from rgcdss.scenarios import get_scenario_registry


def test_escalation_is_a_successfully_recorded_audit_event():
    item = get_scenario_registry()["Scenario I"]
    decision = run_algorithm_2(item["patient"], item["primary_id"], item["dlkg"])
    assert decision.status == "CRISIS_ESCALATION"
    bundle = build_fhir_bundle(decision)
    resources = [entry["resource"] for entry in bundle["entry"]]
    audit = next(resource for resource in resources if resource["resourceType"] == "AuditEvent")
    assert audit["outcome"] == "0"
    assert audit["outcomeDesc"] == "CRISIS_ESCALATION"
    assert any(resource["resourceType"] == "CommunicationRequest" for resource in resources)
