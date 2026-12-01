"""
rgcdss/schema.py
----------------
Formal data structures for the Heterogeneous Dual-Layer Knowledge Graph (DL-KG):
  G(t) = (V_1 U V_2, E_1(t) U E_2(t) U E_cross(t))

- Layer 1 (Bio-Clinical Subgraph): Patient state X_pat(t), active medications, allergies,
  organ function, IV access, QTc interval, care pathways P(z), and institution-configurable
  Alternative_To edges grounded in UMLS, SNOMED CT, RxNorm, and WHO ATC.
- Layer 2 (Operational Resource Subgraph): Time-stamped pharmacy stock, batch expiry,
  formulary rules, smart infusion pumps, and telemetry freshness F_r(t) = t - t_r
  against class bounds T_f(r).
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
import networkx as nx


@dataclass
class PatientState:
    """Layer 1 Bio-Clinical Patient Representation X_pat(t)."""
    patient_id: str
    age: int
    sex: str
    map_mmhg: float
    lactate_mmol_l: float
    sofa_score: int
    egfr: Optional[float]            # mL/min/1.73m^2 (None if missing/expired -> UNKNOWN)
    alt_u_l: Optional[float]         # U/L (None if missing -> UNKNOWN)
    qtc_ms: Optional[int]            # Corrected QT interval in ms (None if missing)
    active_meds: Optional[List[str]] # None = unverified med reconciliation (UNKNOWN); [] = verified no active meds
    allergies: Optional[List[str]]   # None = undocumented allergy status (UNKNOWN); [] = verified NKDA
    iv_access: Optional[str]         # 'CVC', 'PERIPHERAL', or None (unverified -> UNKNOWN)
    icd10_codes: List[str]           # Active diagnoses (e.g., 'I48.91' Atrial Fibrillation)
    culture_status: str = "PENDING"  # 'PENDING' or 'FINALIZED'
    susceptible_agents: List[str] = field(default_factory=list)


@dataclass
class CarePathway:
    """Layer 1 Care Pathway Node (Primary p_0 or Substitute c)."""
    pathway_id: str
    drug_name: str
    rxnorm_cui: str
    atc_code: str
    indication: str
    regimen_text: str
    route: str                       # e.g., 'IV', 'IV_ANY'
    requires_vasopressor_access_check: bool
    guideline_rank_g: float          # G_rank(c) in [0, 1]
    min_egfr: float                  # Institution-configurable minimum safe eGFR threshold
    max_alt: float                   # Institution-configurable maximum safe ALT threshold
    is_empiric_broad_spectrum: bool
    required_resources: List[Tuple[str, float]]  # List of (resource_id, Q_req)
    qt_prolonging: bool = False
    dose_equivalence_note: str = ""


@dataclass
class ResourceRecord:
    """Layer 2 Operational Resource State o_r(t_r) in O(t)."""
    resource_id: str
    resource_name: str
    resource_class: str              # 'MEDICATION', 'DEVICE', 'BED', 'STAFFING'
    stock_level: Optional[float]     # Available units/devices
    telemetry_age_min: Optional[float]  # F_r(t) = t - t_r in minutes
    freshness_bound_tf: float        # T_f(r) in minutes (e.g., 15 min for ICU meds/pumps)
    is_expired: bool = False
    formulary_approved: bool = True
    location: str = "ICU Satellite Pyxis"
    is_corrupt: bool = False


class DualLayerKnowledgeGraph:
    """
    Heterogeneous Dual-Layer Knowledge Graph (DL-KG) container supporting
    intra-layer semantics and cross-layer Requires_Resource gating.
    """

    def __init__(self):
        self.graph = nx.DiGraph()
        self.pathways: Dict[str, CarePathway] = {}
        self.alternatives: Dict[str, List[str]] = {}  # primary_id -> [sub_ids]
        self.resources: Dict[str, ResourceRecord] = {}

    def add_pathway(self, pathway: CarePathway):
        self.pathways[pathway.pathway_id] = pathway
        self.graph.add_node(
            pathway.pathway_id,
            layer="Layer 1: Bio-Clinical",
            node_type="CarePathway",
            label=pathway.drug_name,
            rxnorm=pathway.rxnorm_cui,
            g_rank=pathway.guideline_rank_g,
        )
        for res_id, q_req in pathway.required_resources:
            self.graph.add_edge(
                pathway.pathway_id,
                res_id,
                relation="Requires_Resource",
                layer="Cross-Layer",
                q_req=q_req,
            )

    def add_alternative_edge(self, primary_id: str, substitute_id: str):
        self.alternatives.setdefault(primary_id, [])
        if substitute_id not in self.alternatives[primary_id]:
            self.alternatives[primary_id].append(substitute_id)
        self.graph.add_edge(
            substitute_id,
            primary_id,
            relation="Alternative_To",
            layer="Layer 1: Bio-Clinical",
        )

    def update_resource(self, record: ResourceRecord):
        self.resources[record.resource_id] = record
        self.graph.add_node(
            record.resource_id,
            layer="Layer 2: Operational",
            node_type=record.resource_class,
            label=record.resource_name,
            stock=record.stock_level,
            age_min=record.telemetry_age_min,
            location=record.location,
        )

    def get_curated_alternatives(self, primary_id: str) -> List[CarePathway]:
        sub_ids = self.alternatives.get(primary_id, [])
        return [self.pathways[sid] for sid in sub_ids if sid in self.pathways]
