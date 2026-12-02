"""
synthea_replay.py  --  replays Synthea-generated synthetic sepsis episodes through RG-CDSS (v1.6.0).

    python synthea_replay.py <dir-with-synthea-FHIR-R4-patient-bundles> <out-dir>

For every synthetic patient with a Sepsis (SNOMED 91302008) or Septic shock (76571007) Condition,
the FIRST such episode in the exported record is taken as the index event (time T0 = condition onset).
The Layer 1 patient state X_pat(T0) is mapped from the FHIR record with fixed, documented rules
(see MAPPING below); no value is invented. Values that Synthea does not model (QTc, culture result)
or that are missing / too old are passed as missing, so the tri-state gate returns UNKNOWN for any
pathway that needs them.

Decisions per episode: empiric antimicrobial primary PW_PIPTAZO for every episode; additionally the
vasopressor primary PW_NE when the episode is septic shock (76571007 recorded, or MAP < 65 mmHg).
Each decision is run under two Layer 2 inventory profiles:
    nominal   -- the default healthy inventory of build_base_dlkg();
    shortage  -- primary agents out of stock (RES_PIPTAZO = 0, RES_NE = 0), all else nominal.
and for two laboratory look-back windows for eGFR / ALT (72 h, the primary analysis; 365 d, sensitivity).

Every decision is checked against the independent Eq. (1) oracle (rgcdss.verification.conforms),
re-run once to check determinism, compared with the inventory-only baseline B2, and serialised with
rgcdss.fhir.build_fhir_bundle into <out-dir>/bundles/ for HL7 FHIR Validator checking.

MAPPING (FHIR R4 Synthea record -> PatientState)
  age, sex          Patient.birthDate at T0, Patient.gender (male->M, female->F)
  map_mmhg          first Mean blood pressure (LOINC 8478-0) in the index encounter; else (SBP + 2*DBP)/3
                    from the first blood-pressure panel (85354-9: 8480-6, 8462-4) in the index encounter
  lactate_mmol_l    first Lactate (LOINC 32693-4) in the index encounter (0.0 placeholder if absent;
                    lactate is not an input of any safety gate)
  sofa_score        not modelled by Synthea; 0 placeholder (not an input of any safety gate)
  egfr, alt_u_l     most recent eGFR (33914-3, 62238-1, 98979-8, 69405-9) / ALT (1742-6) with
                    effectiveDateTime in [T0 - window, T0 + 24 h]; else missing (None -> UNKNOWN)
  qtc_ms            not modelled by Synthea -> None
  active_meds       MedicationRequest authored before T0 with status 'active' (chronic medication list)
  allergies         AllergyIntolerance recorded on/before T0; Penicillin V / G codes -> 'Penicillin'
  icd10_codes       Conditions active at T0, SNOMED->ICD-10 for the codes used by the rule tables
                    (49436004 atrial fibrillation -> I48.91); septic shock -> R65.21
  iv_access         'CVC' if a pulmonary-artery (Swan-Ganz, 65677008) or central venous catheter procedure
                    is recorded in the index encounter; else 'PERIPHERAL' if IV fluid resuscitation
                    (430701006) or an injectable medication is recorded in the index encounter; else None
  culture_status    'PENDING' (index-time decision; Synthea records culture orders, not susceptibilities)
"""
from __future__ import annotations

import collections
import csv
import glob
import json
import os
import sys
from datetime import datetime, timedelta, timezone

from rgcdss import __version__
from rgcdss.algorithms import run_algorithm_2
from rgcdss.fhir import build_fhir_bundle
from rgcdss.safety import evaluate_safety_gate
from rgcdss.scenarios import build_base_dlkg
from rgcdss.schema import PatientState
from rgcdss.verification import b2, categorise, conforms, oracle

SEPSIS, SHOCK = "91302008", "76571007"
EGFR_CODES = {"33914-3", "62238-1", "98979-8", "69405-9"}
ALT_CODES = {"1742-6"}
PENICILLIN_CODES = {"7984", "7980", "70618"}  # RxNorm Penicillin V, Penicillin G, penicillin
SNOMED_TO_ICD10 = {"49436004": "I48.91", SHOCK: "R65.21"}
CVC_PROCEDURES = {"65677008", "233527006", "392230005"}
DDI_NAMES = ["amiodarone", "linezolid", "dopamine", "levofloxacin"]
WINDOWS = {"72h": timedelta(hours=72), "365d": timedelta(days=365)}


def _dt(s):
    if not s:
        return None
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _code(r, key="code"):
    cc = r.get(key) or {}
    c = (cc.get("coding") or [{}])[0]
    return c.get("code"), c.get("display", "")


def _enc_ref(r):
    return (r.get("encounter") or r.get("context") or {}).get("reference")


def _obs_value(r, loinc):
    if _code(r)[0] == loinc and "valueQuantity" in r:
        return r["valueQuantity"].get("value")
    for comp in r.get("component", []):
        if _code(comp)[0] == loinc and "valueQuantity" in comp:
            return comp["valueQuantity"].get("value")
    return None


def extract_episode(bundle, window):
    res = [e["resource"] for e in bundle["entry"]]
    pat = next(r for r in res if r["resourceType"] == "Patient")
    conds = [r for r in res if r["resourceType"] == "Condition"]
    idx = sorted((c for c in conds if _code(c)[0] in (SEPSIS, SHOCK) and c.get("onsetDateTime")),
                 key=lambda c: _dt(c["onsetDateTime"]))
    if not idx:
        return None
    t0, enc = _dt(idx[0]["onsetDateTime"]), _enc_ref(idx[0])
    in_enc = [r for r in res if _enc_ref(r) == enc]
    shock_recorded = any(_code(c)[0] == SHOCK and _enc_ref(c) == enc for c in conds)

    obs_enc = sorted((r for r in in_enc if r["resourceType"] == "Observation"),
                     key=lambda r: _dt(r.get("effectiveDateTime")) or t0)
    map_v = next((_obs_value(o, "8478-0") for o in obs_enc if _obs_value(o, "8478-0") is not None), None)
    map_src = "8478-0"
    if map_v is None:
        for o in obs_enc:
            sbp, dbp = _obs_value(o, "8480-6"), _obs_value(o, "8462-4")
            if sbp is not None and dbp is not None:
                map_v, map_src = (sbp + 2 * dbp) / 3.0, "BP panel"
                break
    lact = next((_obs_value(o, "32693-4") for o in obs_enc if _obs_value(o, "32693-4") is not None), None)

    def latest_lab(codes):
        best = None
        for r in res:
            if r["resourceType"] != "Observation" or _code(r)[0] not in codes or "valueQuantity" not in r:
                continue
            t = _dt(r.get("effectiveDateTime"))
            if t and t0 - window <= t <= t0 + timedelta(hours=24) and (best is None or t > best[0]):
                best = (t, float(r["valueQuantity"]["value"]))
        return best[1] if best else None

    meds = []
    for r in res:
        if r["resourceType"] == "MedicationRequest" and r.get("status") == "active":
            t = _dt(r.get("authoredOn"))
            if t and t < t0 and "medicationCodeableConcept" in r:
                d = _code(r, "medicationCodeableConcept")[1].lower()
                meds.append(next((n.capitalize() for n in DDI_NAMES if n in d), d))
    allergies = []
    for r in res:
        if r["resourceType"] == "AllergyIntolerance":
            t = _dt(r.get("recordedDate"))
            if t is None or t <= t0:
                code, disp = _code(r)
                allergies.append("Penicillin" if code in PENICILLIN_CODES else disp)
    icd = set()
    for c in conds:
        on, ab = _dt(c.get("onsetDateTime")), _dt(c.get("abatementDateTime"))
        if on and on <= t0 + timedelta(hours=24) and (ab is None or ab > t0) and _code(c)[0] in SNOMED_TO_ICD10:
            icd.add(SNOMED_TO_ICD10[_code(c)[0]])
    if shock_recorded:
        icd.add("R65.21")

    procs = {_code(r)[0] for r in in_enc if r["resourceType"] == "Procedure"}
    inj = any(r["resourceType"] in ("MedicationRequest", "MedicationAdministration")
              and "injection" in _code(r, "medicationCodeableConcept")[1].lower() for r in in_enc)
    iv = "CVC" if procs & CVC_PROCEDURES else ("PERIPHERAL" if ("430701006" in procs or inj) else None)

    birth = datetime.fromisoformat(pat["birthDate"]).replace(tzinfo=timezone.utc)
    shock = shock_recorded or (map_v is not None and map_v < 65)
    state = PatientState(
        patient_id=pat["id"], age=int((t0 - birth).days // 365.25),
        sex={"male": "M", "female": "F"}.get(pat.get("gender"), "U"),
        map_mmhg=float(map_v) if map_v is not None else float("nan"),
        lactate_mmol_l=float(lact) if lact is not None else 0.0, sofa_score=0,
        egfr=latest_lab(EGFR_CODES), alt_u_l=latest_lab(ALT_CODES), qtc_ms=None,
        active_meds=sorted(set(meds)), allergies=sorted(set(allergies)), iv_access=iv,
        icd10_codes=sorted(icd), culture_status="PENDING")
    meta = {"t0": t0.isoformat(), "shock": shock, "shock_recorded": shock_recorded,
            "map_source": map_src if map_v is not None else "missing", "lactate_present": lact is not None,
            "sepsis_module_encounter": any(_code(r)[0] == "430701006" for r in in_enc if r["resourceType"] == "Procedure")}
    return state, meta


def inventory(profile):
    dlkg = build_base_dlkg()
    if profile == "shortage":
        dlkg.resources["RES_PIPTAZO"].stock_level = 0.0
        dlkg.resources["RES_NE"].stock_level = 0.0
    return dlkg


def main(src, out):
    os.makedirs(os.path.join(out, "bundles"), exist_ok=True)
    files = sorted(glob.glob(os.path.join(src, "*.json")))
    rows, cohort = [], []
    for f in files:
        bundle = json.load(open(f, encoding="utf-8"))
        for wname, window in WINDOWS.items():
            ep = extract_episode(bundle, window)
            if ep is None:
                continue
            p, meta = ep
            if wname == "72h":
                cohort.append({"patient_id": p.patient_id, "age": p.age, "sex": p.sex, **meta,
                               "map_mmhg": None if p.map_mmhg != p.map_mmhg else round(p.map_mmhg, 1),
                               "egfr_72h": p.egfr, "alt_72h": p.alt_u_l, "iv_access": p.iv_access,
                               "n_active_meds": len(p.active_meds), "penicillin_allergy": "Penicillin" in p.allergies,
                               "icd10": ";".join(p.icd10_codes)})
            primaries = ["PW_PIPTAZO"] + (["PW_NE"] if meta["shock"] else [])
            for pid in primaries:
                for prof in ("nominal", "shortage"):
                    d1 = run_algorithm_2(p, pid, inventory(prof))
                    d2 = run_algorithm_2(p, pid, inventory(prof))
                    same = (d1.status == d2.status and
                            [(c.pathway.pathway_id, c.score) for c in d1.ranked_candidates] ==
                            [(c.pathway.pathway_id, c.score) for c in d2.ranked_candidates])
                    dl = inventory(prof)
                    s0 = evaluate_safety_gate(dl.pathways[pid], p)
                    b2_out = b2(p, pid, dl)
                    rows.append({
                        "patient_id": p.patient_id, "window": wname, "primary": pid, "inventory": prof,
                        "status": d1.status, "conforms_eq1": conforms(d1, p, pid, dl), "deterministic": same,
                        "primary_gate": s0.status,
                        "top_candidate": d1.ranked_candidates[0].pathway.drug_name if d1.ranked_candidates else "",
                        "n_candidates": len(d1.ranked_candidates),
                        "b2_output": b2_out or "", "b2_category": categorise(b2_out, p, pid, dl),
                        "unknown_reasons": " | ".join(s0.reasons) if s0.status == "UNKNOWN" else "",
                    })
                    if wname == "72h":
                        with open(os.path.join(out, "bundles", f"{p.patient_id}_{pid}_{prof}.json"), "w", encoding="utf-8") as fh:
                            json.dump(build_fhir_bundle(d1), fh, indent=1)

    with open(os.path.join(out, "decisions.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    with open(os.path.join(out, "cohort.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(cohort[0])); w.writeheader(); w.writerows(cohort)

    summ = {"software_version": __version__, "run_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "patient_bundles_read": len(files), "episodes": len(cohort),
            "septic_shock_episodes": sum(c["shock"] for c in cohort),
            "cohort": {
                "age_median": sorted(c["age"] for c in cohort)[len(cohort) // 2],
                "female": sum(c["sex"] == "F" for c in cohort),
                "map_present": sum(c["map_mmhg"] is not None for c in cohort),
                "lactate_present": sum(c["lactate_present"] for c in cohort),
                "egfr_within_72h": sum(c["egfr_72h"] is not None for c in cohort),
                "alt_within_72h": sum(c["alt_72h"] is not None for c in cohort),
                "iv_access": dict(collections.Counter(str(c["iv_access"]) for c in cohort)),
                "penicillin_allergy": sum(c["penicillin_allergy"] for c in cohort),
                "atrial_fibrillation": sum("I48.91" in c["icd10"] for c in cohort)},
            "by_window": {}}
    for wname in WINDOWS:
        sub = [r for r in rows if r["window"] == wname]
        block = {"decisions": len(sub),
                 "conform_eq1": sum(r["conforms_eq1"] for r in sub),
                 "deterministic": sum(r["deterministic"] for r in sub)}
        for prof in ("nominal", "shortage"):
            s2 = [r for r in sub if r["inventory"] == prof]
            block[prof] = {"decisions": len(s2),
                           "status": dict(collections.Counter(r["status"] for r in s2)),
                           "primary_gate": dict(collections.Counter(r["primary_gate"] for r in s2)),
                           "b2": dict(collections.Counter(r["b2_category"] for r in s2))}
        reasons = collections.Counter()
        for r in sub:
            for x in filter(None, r["unknown_reasons"].split(" | ")):
                reasons[x.split(" (")[0].split(" for ")[0]] += 1
        block["unknown_reasons_primary"] = dict(reasons.most_common())
        summ["by_window"][wname] = block
    with open(os.path.join(out, "synthea_replay_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summ, fh, indent=2)
    print(json.dumps(summ, indent=2))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2]))
