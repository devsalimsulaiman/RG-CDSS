# RG-CDSS — Dual-Layer Knowledge Graph & Resource-Gated Sepsis Decision Support (reference implementation)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24749341.svg)](https://doi.org/10.5281/zenodo.24749341)
Version **1.6.1** (DOI pending; 1.6.0: doi:10.5281/zenodo.24749341; 1.5.0: doi:10.5281/zenodo.24706347) · Python ≥ 3.10 · MIT licence

Companion software for the manuscript *A Dual-Layer Knowledge Graph and HL7 FHIR-Aligned Architecture for Resource-Aware Sepsis
Decision Support: Formal Specification, Reference Implementation and Conformance Verification* (Sulaiman, Che Lah, Haron, Garba, Sulaiman, Mamman, Adamu).

> **Not for clinical use.** This is a research prototype for specification verification. It uses synthetic patients and inventory and
> illustrative, institution-configurable rules. It is not a medical device, is not connected to any EHR or pharmacy system, and has
> not been clinically validated. Drug rankings, interaction and allergy rules, eGFR/QTc thresholds and tier values are the authors'
> placeholders and must be set and governed by local clinical, pharmacy and P&T committees before any real use.

## What the software does

For a patient whose first-line sepsis therapy may be unavailable, the engine

1. evaluates every candidate pathway with a **tri-state safety gate** (`SAFE` / `UNSAFE` / `UNKNOWN`; missing or invalid data → `UNKNOWN`, never `SAFE`),
2. checks **only safe** candidates against time-stamped **operational telemetry** (stock, expiry, formulary, infusion pumps, feed freshness) — Algorithm 1,
3. **ranks** the safe and executable candidates with a transparent weighted score (Eq. 3) or lexicographically by P&T tier, and
4. **abstains and escalates** when no candidate is both safe and executable — Algorithm 2,

and records every decision in a FHIR-style R4 audit bundle (AuditEvent, Provenance, DetectedIssue, CommunicationRequest).

## What the evidence shows — and what it does not

| Shown by this repository | Not shown |
|---|---|
| Algorithms 1–2 return exactly the Eq. (1) set on 12 canonical cases and on 40,000 seeded randomized cases (finite and malformed telemetry) | Clinical correctness or completeness of the rule tables (the oracle **reuses** the safety rule table) |
| Coverage of the randomized cases by decision state, and a second, balanced generator that exercises all three states | Real-world performance, patient outcomes or usability |
| Safety gate precedes stock lookup (instrumented check) | Validity against FHIR implementation-guide profiles or with a terminology server (v1.6.0 bundles pass the HL7 Validator against base R4 only) |
| v1.6.0: 377 Synthea sepsis episodes (932 decisions) all conform to Eq. (1); incomplete records end in abstention | Performance on real or MIMIC-IV records |
| The harness detects 18/18 injected single faults (mutation analysis) | Baseline B3 (LLM/RAG) — not implemented |
| Per-decision computation time of the in-memory algorithm (no UI, FHIR, disk or network I/O) | End-to-end, networked or deployment latency; scalability to large formularies |

## Quick start

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements-lock.txt     # exact tested versions (or requirements.txt for minimum versions)

python -m pytest                                    # 60 tests (unit, harness, mutation, UI smoke tests)
python verify_extras.py --json results/my_run.json  # full verification + latency protocol (~2 min)
python -m streamlit run app.py                      # interactive interface at http://localhost:8501
```

Windows users can double-click `install_requirements.bat` and then `run_app.bat` (the environment is created in
`%LOCALAPPDATA%\RGCDSS_ENV` to avoid long-path errors). macOS/Linux: `./run_app.sh`.

## Reproducing the manuscript's numbers

| Manuscript item | Command | Output section |
|---|---|---|
| 12/12 canonical cases conform (Sec. V-A, Table I) | `python verify_extras.py` | 1 |
| 0 violations in 2 × 20,000 randomized cases, seed 11 | same | 2 |
| Outcome coverage of the randomized cases (Table IV) | same | 2b, 5b |
| B1/B2/RG-CDSS outcome counts (Table I) and B2 order sensitivity | same | 3, 5c |
| Safety-first ordering check | same | 5a |
| Mutation analysis (Table IV) | same | 6 |
| Per-decision computation time (Table III) | same; run five times on an otherwise idle machine | 4a, 4b, 4c |
| Automated 1,100-case benchmark: RG-CDSS vs B1/B2 (v1.6.1) | `python run_benchmark.py` | `results/v1.6.1_benchmark/` |
| Synthea replay and HL7 FHIR Validator results (v1.6.0) | `bash run_synthea_fhir_validation.sh <tools> <work>` | `results/v1.6.0_synthea_fhir/` |

The randomized generators are seeded (11 for the v1.4.0 generator, 2026 for the balanced generator), so sections 1–3, 5 and 6 are
deterministic for a given Python version. Section 4 (timing) is machine-specific: report your own hardware and values.
Archived logs: `results/v1.4.0_latency_logs/` (the five Windows runs quoted in the manuscript) and
`results/v1.5.0_review_environment/` (a v1.5.0 run on Linux, showing identical conformance results on a different platform).

**Latency definition.** One complete decision cycle = one in-memory call of `run_algorithm_2()` (safety gate for every evaluated
pathway, Algorithm 1, scoring, ranking, rejection log). Not included: Streamlit rendering, FHIR serialization, disk and network I/O,
EHR/PIS queries. Single thread, `time.perf_counter_ns()`. Headline value: worked walkthrough, 2,000 timed repetitions without warm-up;
supplementary: 12 cases × 10,000 repetitions after 500 warm-up calls. The p95 uses the nearest-rank definition.

## Interface (7 pages)

| Page | Purpose |
|---|---|
| 🩺 Decision | Outcome banner, four-step decision pipeline, patient snapshot (UNKNOWN fields flagged), ranked option cards with Eq. (3) contribution bars, blocked pathways with reasons, Layer 2 trace, report and bundle downloads |
| 🧪 What-if lab | Edit Layer 1 patient data and Layer 2 telemetry; one-click perturbations (stock-out, stale feeds, pump outage, missing allergy data, unverified medication list); live result |
| 🕸️ Knowledge graph | Cross-layer view; edges of safety-blocked pathways shown as *not evaluated* (safety-first); PNG export |
| 📊 Scenarios A–K | Computed (not hard-coded) B1/B2/RG-CDSS comparison against Eq. (1), CSV export, B2 order-sensitivity table |
| ✅ Verification lab | Re-run conformance with coverage chart, mutation analysis and the latency protocol in the browser; JSON export |
| 🔗 FHIR audit | AuditEvent, Provenance, DetectedIssue, CommunicationRequest and the full bundle |
| ℹ️ About & limits | Method, limitations, reproducibility and citation |

Scenario, ranking mode and weights are set in the **⚙️ Scenario & settings** dialog in the side menu. Status is always shown by icon
and text (never colour alone); animations are disabled when the operating system requests reduced motion.

## Repository layout

```text
app.py                     Streamlit entry point (state, side menu, settings dialog, router)
verify_extras.py           Verification harness CLI (sections 1-6; --quick, --json, --no-latency, --no-mutation)
rgcdss/
  schema.py                Layer 1 / Layer 2 data structures (DL-KG)
  safety.py                Tri-state safety gate (illustrative rule tables)
  algorithms.py            Algorithms 1-2, Eq. (3), weighted and lexicographic ranking
  fhir.py                  FHIR-style R4 audit bundle
  scenarios.py             Worked walkthrough + Scenarios A-K
  tiers.py                 Loads tiers_config.json (G_rank placeholders)
  verification.py          Oracle, randomized generators, coverage, baselines, safety-first check
  mutation.py              Mutation analysis of the harness (18 single-fault mutants)
  latency.py               Timing protocol and environment report
  report.py                Presentation helpers (pure Python)
  ui/                      Theme, HTML components and one module per page
tests/                     60 pytest tests
tiers_config.json          Editable P&T tiers (authors' placeholders, not guideline-derived)
results/                   Archived verification and latency logs
requirements.txt · requirements-lock.txt · pyproject.toml · CITATION.cff · .zenodo.json · LICENSE · CHANGELOG.md
```

## Tier values are placeholders

`tiers_config.json` holds the P&T contingency tiers (G_rank) used in Eq. (3). They are the authors' illustrative values, are **not**
derived from the Surviving Sepsis Campaign guideline, ASHP shortage guidance or any other source, and do not imply guideline
equivalence (vasopressin and epinephrine are add-on agents in SSC 2026). Point `RGCDSS_TIER_CONFIG` to another file to change them.

## Citation

Please cite the archived version (see `CITATION.cff`):

> Sulaiman SL, Che Lah NS, Haron NS, Garba A, Sulaiman AB, Mamman H, Adamu S. DL-KG & Resource-Gated Sepsis CDSS (RG-CDSS): reference implementation, version 1.6.0. Zenodo; 2026. doi:10.5281/zenodo.24749341

## Licence

MIT (see `LICENSE`). Confirm that this choice is compatible with your institution's intellectual-property policy before release.
