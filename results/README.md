# Archived results

* `v1.4.0_latency_logs/` — the five `verify_extras.py` runs (v1.4.0, Windows 11, Intel Core i7-6500U, Python 3.13.2) which gave the
  latency values of manuscript v13.1 (0.070 ms); kept as a historical record, cited in Section V-A, plus the authors' summary (Markdown and PDF).
  `latency_summary.md` is the authors' transcription of these logs; the headline value is the median of the five run medians.
* `v1.5.0_author_machine/` — v1.5.0 on the manuscript laptop (Windows 11, Intel Core i7-6500U, Python 3.13.2), 2026-12-01:
  `verify_extras_run.txt` (run 1, full output), `latency_runs2-5.txt` (section-4 lines of runs 2–5), `tests_run.txt` (60 passed) and
  `latency_summary.md`. **Source of the manuscript's latency values (Section V-A, Table V): 0.075 ms = median of the five run medians.**
  Conformance, coverage, baseline, B2-sensitivity and mutation results are identical to the review-environment run.
* `v1.5.0_review_environment/` — one full `verify_extras.py` run of v1.5.0 on a different platform (Linux, Intel Xeon, Python 3.13).
  Conformance, coverage, baseline and mutation results are deterministic and identical across platforms; its timing values describe
  that machine only and must not be mixed with the manuscript's values.

* `v1.6.0_synthea_fhir/` — Synthea replay (377 synthetic sepsis episodes, 932 decisions, all conforming to Eq. (1)) and HL7 FHIR
  Validator results for the v1.5.0 and v1.6.0 audit Bundles (v1.6.0: 0 errors). See its README. Archived in release 1.6.0 (doi:10.5281/zenodo.24749341).

* `v1.6.1_benchmark/` — automated 1,100-case benchmark (RG-CDSS 1,100/1,100 actionable by construction; B2 30.5%, B1 9.1%) against
  the Eq. (1) oracle; no pharmacist adjudication, no B3. See its README.

To add further runs, use `python verify_extras.py --json results/<name>.json` and archive the text output alongside.
