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


def _walk(node):
    if isinstance(node, dict):
        for v in node.values():
            yield from _walk(v)
        yield node
    elif isinstance(node, list):
        assert node, "FHIR forbids empty arrays"
        for v in node:
            yield from _walk(v)


def test_bundle_meets_r4_structural_rules_checked_by_hl7_validator():
    """v1.6.0: fullUrl on every entry, no unresolvable literal Patient references, no empty arrays."""
    for item in get_scenario_registry().values():
        decision = run_algorithm_2(item["patient"], item["primary_id"], item["dlkg"])
        bundle = build_fhir_bundle(decision)
        urls = [entry["fullUrl"] for entry in bundle["entry"]]
        assert all(u.startswith("urn:uuid:") for u in urls) and len(set(urls)) == len(urls)
        for node in _walk(bundle):
            assert not str(node.get("reference", "")).startswith("Patient/")
        audit = bundle["entry"][0]["resource"]
        assert audit["type"]["system"] == "http://dicom.nema.org/resources/ontology/DCM"
