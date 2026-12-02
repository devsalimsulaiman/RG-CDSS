# Changelog

## 1.6.1 — prepared 2026-12-02 (DOI pending)

Decision logic is **unchanged** (all earlier results reproduce).
- `rgcdss/benchmark.py`, `run_benchmark.py`: automated part of the pre-specified 1,100-case benchmark (100 parameterized cases per
  scenario class A–K, seed 2027) comparing RG-CDSS, B1 and B2 against the Eq. (1) oracle, with exact Clopper–Pearson intervals.
  No pharmacist adjudication; B3 (LLM) not implemented. Results in `results/v1.6.1_benchmark/`.
- Tests: `tests/test_benchmark.py` (63 tests in total).

## 1.6.0 — 2026-12-02 (Zenodo doi:10.5281/zenodo.24749341)

Decision logic is **unchanged** from 1.5.0 (byte-identical decisions on the Synthea cohort; all 1.5.0 tests still pass).

### FHIR conformance (`rgcdss/fhir.py`)
Checked with the official HL7 FHIR Validator 7.0.8 against base FHIR R4; the 1.5.0 output failed validation, 1.6.0 passes with
0 errors and 0 warnings (results/v1.6.0_synthea_fhir/). Changes:
- every Bundle entry has a `fullUrl` (`urn:uuid:`), as R4 requires for collection Bundles;
- the patient is referenced by identifier (`urn:rgcdss:patient-id`) instead of an unresolvable literal `Patient/<id>`;
- AuditEvent.type uses DICOM `110112` "Query" from `http://dicom.nema.org/resources/ontology/DCM` (was the wrong code system);
- Provenance.activity uses the correct display `create`, with the free-text description in `activity.text`;
  Provenance.reason carries v3-ActReason `TREAT`;
- AuditEvent.entity omits the empty candidate list on escalation; every resource has a short generated narrative.

### New evidence
- `synthea_replay.py`: replays Synthea-generated sepsis and septic-shock episodes (377 episodes, 932 decisions) through the
  decision procedure with an Eq. (1) oracle check, a determinism re-run and the B2 comparison.
- `run_synthea_fhir_validation.sh` and `results/v1.6.0_synthea_fhir/`: scripts, logs and outputs of both checks.
- Test added: structural R4 rules of the Bundle (61 tests).

## 1.5.0 — 2026-11-30 (pre-submission review release)

Decision logic (`safety.py`, `algorithms.py`, scenario definitions, tier values) is **functionally unchanged** from 1.4.0: all
canonical results, randomized conformance counts and baseline counts are identical (verified by re-running `verify_extras.py`).

### Structure
- Source moved into the `rgcdss/` package (`schema`, `safety`, `algorithms`, `fhir`, `scenarios`, `tiers`, `report`, `latency`,
  `verification`, `mutation`, `ui/`); tests moved to `tests/`; `app.py` reduced from 1,047 lines to a 280-line entry point plus
  one module per page.
- Added `pyproject.toml`, `requirements-lock.txt` (exact tested versions), MIT `LICENSE`, `.zenodo.json`, updated `CITATION.cff`,
  GitHub Actions CI (Python 3.10–3.13), `run_app.sh`, `results/` with the archived v1.4.0 logs and a v1.5.0 run.
- Removed compiled `__pycache__` files and the raw console transcript (it contained local file-system paths; the five per-run logs
  are kept unchanged).

### Verification (new evidence; see manuscript Table IV)
- `verify_extras.py` sections 1–4 print the same quantities as 1.4.0. New: 2b outcome coverage of the randomized cases; 5a instrumented
  safety-first ordering check; 5b balanced case generator (seed 2026) exercising all three decision states; 5c B2 order sensitivity;
  6 mutation analysis (18 single-fault mutants, 8 checks). CLI flags `--quick`, `--json`, `--no-latency`, `--no-mutation`.
- Oracle and baselines moved from `verify_extras.py` to `rgcdss/verification.py` (unchanged logic).

### Fixes
- FHIR AuditEvent and Provenance agents named a stale version ("Reference Spec v11"); they now report the package version.
- Code comments in Algorithm 1 now cite the pseudocode line numbers used in the manuscript.

### Interface
- Redesigned clinical theme (design tokens, WCAG-AA text contrast, status by icon + text, keyboard focus ring, reduced-motion support,
  responsive layout).
- Decision page: animated four-step decision pipeline, ranked option cards with stacked Eq. (3) contribution bars, colour-coded
  blocked-pathway cards that distinguish UNSAFE, UNKNOWN and Layer 2 failures.
- What-if lab: one-click perturbations and a restore button.
- New **Verification lab** page (conformance + coverage chart, mutation analysis, latency histogram with an explicit metric definition,
  JSON export).
- Scenarios page: horizontal stacked outcome chart, KPI tiles, B2 order-sensitivity table.
- Knowledge graph: wrapped resource labels (no overlap), PNG export hint.
- About page: citation with the Zenodo DOI.

### Post-release metadata (no code change, no new release)
- Zenodo version DOI 10.5281/zenodo.24706347 added to README (badge and citation), CITATION.cff (`doi`, `date-released`,
  `repository-code`) and the About page.
- Archived the authors' five v1.5.0 runs on the manuscript laptop in `results/v1.5.0_author_machine/` (all deterministic results
  identical to the review-environment run; latency summary = manuscript Table V, 0.075 ms).

## 1.4.0 — V13 reference implementation
Side-menu navigation with settings dialog, persistent what-if edits, safety-logic hardening, tier configuration file, Windows installer.
