"""
rgcdss/fhir.py
--------------
Serializes RG-CDSS decision packages into HL7 FHIR R4 (4.0.1) collection Bundles
(AuditEvent, Provenance, DetectedIssue, CommunicationRequest) for specification
demonstration and audit traceability.

v1.6.0: the output is checked with the official HL7 FHIR Validator (base R4 profiles; see
results/v1.6.0_synthea_fhir/). Changes from v1.5.0 that remove every validator error:
  * every Bundle entry has a fullUrl (urn:uuid), as R4 requires for non-transaction Bundles;
  * the patient is referenced by identifier (logical reference), because the Patient resource
    itself is owned by the EHR and is not part of the audit bundle;
  * AuditEvent.type uses the DICOM code 110112 "Query" from its own code system;
  * Provenance.activity uses the correct display for v3-DataOperation CREATE;
  * empty arrays are omitted; each resource carries a short generated narrative.
"""

from datetime import datetime, timezone
from html import escape
from typing import Any, Dict
import uuid
from .algorithms import DecisionOutput
from . import __version__ as _VERSION


PATIENT_ID_SYSTEM = "urn:rgcdss:patient-id"


def _patient_ref(patient_id: str) -> Dict[str, Any]:
    """Logical reference to the EHR patient (not resolvable inside the audit bundle by design)."""
    return {"identifier": {"system": PATIENT_ID_SYSTEM, "value": str(patient_id)}}


def _narrative(text: str) -> Dict[str, str]:
    return {"status": "generated", "div": f'<div xmlns="http://www.w3.org/1999/xhtml">{escape(text)}</div>'}


def build_fhir_bundle(decision: DecisionOutput) -> Dict[str, Any]:
    """Constructs an HL7 FHIR R4 collection Bundle containing AuditEvent, Provenance, DetectedIssue, and CommunicationRequest entries."""
    now_iso = datetime.now(timezone.utc).isoformat()
    patient_ref = _patient_ref(decision.patient_id)

    audit_event = {
        "resourceType": "AuditEvent",
        "text": _narrative(f"RG-CDSS decision audit: {decision.status}"),
        "type": {
            "system": "http://dicom.nema.org/resources/ontology/DCM",
            "code": "110112",
            "display": "Query",
        },
        "action": "E",
        "recorded": now_iso,
        # The audit event records successful execution of the evaluation.
        # CRISIS_ESCALATION is a valid decision outcome, not a failed audit operation.
        "outcome": "0",
        "outcomeDesc": decision.status,
        "agent": [
            {
                "who": {"display": f"RG-CDSS Deterministic Safety & Resource Engine (reference implementation v{_VERSION})"},
                "requestor": False,
            }
        ],
        "source": {
            "observer": {"display": "DL-KG Reference Verification Prototype"},
        },
        "entity": [{"what": patient_ref}] + ([
            {
                "name": "RankedCandidates",
                "detail": [
                    {
                        "type": c.pathway.drug_name,
                        "valueString": (
                            f"Rank={c.rank}; Score={c.score:.3f} "
                            f"(G_rank={c.g_rank:.2f}, S_margin={c.s_margin:.2f}, F_norm={c.f_norm:.3f})"
                        ),
                    }
                    for c in decision.ranked_candidates
                ],
            },
        ] if decision.ranked_candidates else []),
    }

    provenance_resource = {
        "resourceType": "Provenance",
        "text": _narrative(f"Provenance of RG-CDSS decision {decision.status} (primary pathway {decision.primary_pathway.drug_name})"),
        "target": [patient_ref],
        "recorded": now_iso,
        "activity": {
            "coding": [
                {
                    "system": "http://terminology.hl7.org/CodeSystem/v3-DataOperation",
                    "code": "CREATE",
                    "display": "create",
                }
            ],
            "text": "Deterministic DL-KG pathway evaluation",
        },
        "agent": [
            {
                "who": {"display": f"RG-CDSS Reference Engine (Algorithms 1 & 2), v{_VERSION}"},
            }
        ],
        "reason": [
            {
                "coding": [{"system": "http://terminology.hl7.org/CodeSystem/v3-ActReason", "code": "TREAT", "display": "treatment"}],
                "text": f"Decision state: {decision.status}; Primary pathway: {decision.primary_pathway.drug_name}",
            }
        ],
    }

    detected_issues = [
        {
            "resourceType": "DetectedIssue",
            "text": _narrative(f"{rej['drug_name']} rejected at {rej['stage']}"),
            "status": "final",
            "severity": "high",
            "patient": patient_ref,
            "identifiedDateTime": now_iso,
            "detail": f"{rej['drug_name']} [{rej['stage']}]: {rej['reason']}",
        }
        for rej in decision.rejection_log
    ]

    resources = [audit_event, provenance_resource] + detected_issues

    if decision.escalation_notice:
        resources.append({
            "resourceType": "CommunicationRequest",
            "text": _narrative("RG-CDSS abstained: escalation to ICU and clinical pharmacy review"),
            "status": "active",
            "priority": "stat",
            "subject": patient_ref,
            "payload": [{"contentString": decision.escalation_notice["action_required"]}],
        })

    return {
        "resourceType": "Bundle",
        "type": "collection",
        "timestamp": now_iso,
        "entry": [{"fullUrl": f"urn:uuid:{uuid.uuid4()}", "resource": r} for r in resources],
    }
