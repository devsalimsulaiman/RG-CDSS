"""
rgcdss/fhir.py
--------------
Serializes RG-CDSS decision packages into standards-aligned HL7 FHIR-style R4
Bundle entries (AuditEvent, Provenance, DetectedIssue, CommunicationRequest)
for specification demonstration and audit traceability.
"""

from datetime import datetime, timezone
from typing import Any, Dict
from .algorithms import DecisionOutput
from . import __version__ as _VERSION


def build_fhir_bundle(decision: DecisionOutput) -> Dict[str, Any]:
    """Constructs an HL7 FHIR-style R4 collection Bundle containing AuditEvent, Provenance, DetectedIssue, and CommunicationRequest entries."""
    now_iso = datetime.now(timezone.utc).isoformat()

    audit_event = {
        "resourceType": "AuditEvent",
        "type": {
            "system": "http://terminology.hl7.org/CodeSystem/audit-event-type",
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
        "entity": [
            {"what": {"reference": f"Patient/{decision.patient_id}"}},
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
        ],
    }

    provenance_resource = {
        "resourceType": "Provenance",
        "target": [{"reference": f"Patient/{decision.patient_id}"}],
        "recorded": now_iso,
        "activity": {
            "coding": [
                {
                    "system": "http://terminology.hl7.org/CodeSystem/v3-DataOperation",
                    "code": "CREATE",
                    "display": "Deterministic DL-KG Pathway Evaluation",
                }
            ]
        },
        "agent": [
            {
                "who": {"display": f"RG-CDSS Reference Engine (Algorithms 1 & 2), v{_VERSION}"},
            }
        ],
        "reason": [
            {
                "text": f"Decision state: {decision.status}; Primary pathway: {decision.primary_pathway.drug_name}",
            }
        ],
    }

    detected_issues = [
        {
            "resourceType": "DetectedIssue",
            "status": "final",
            "severity": "high",
            "patient": {"reference": f"Patient/{decision.patient_id}"},
            "identifiedDateTime": now_iso,
            "detail": f"{rej['drug_name']} [{rej['stage']}]: {rej['reason']}",
        }
        for rej in decision.rejection_log
    ]

    entries = [{"resource": audit_event}, {"resource": provenance_resource}] + [
        {"resource": di} for di in detected_issues
    ]

    if decision.escalation_notice:
        entries.append({
            "resource": {
                "resourceType": "CommunicationRequest",
                "status": "active",
                "priority": "stat",
                "subject": {"reference": f"Patient/{decision.patient_id}"},
                "payload": [{"contentString": decision.escalation_notice["action_required"]}],
            }
        })

    return {
        "resourceType": "Bundle",
        "type": "collection",
        "timestamp": now_iso,
        "entry": entries,
    }
