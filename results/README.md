# Archived results

* `v1.4.0_latency_logs/` — the five `verify_extras.py` runs (v1.4.0, Windows 11, Intel Core i7-6500U, Python 3.13.2) from which the
  manuscript's latency values (Section V, Table III) and conformance counts were taken, plus the authors' summary (Markdown and PDF).
  `latency_summary.md` is the authors' transcription of these logs; the headline value is the median of the five run medians.
* `v1.5.0_review_environment/` — one full `verify_extras.py` run of v1.5.0 on a different platform (Linux, Intel Xeon, Python 3.13).
  Conformance, coverage, baseline and mutation results are deterministic and identical across platforms; its timing values describe
  that machine only and must not be mixed with the manuscript's values.

Before the Zenodo release, re-run `python verify_extras.py --json results/<name>.json` five times with v1.5.0 on the machine described in
the manuscript and archive the outputs here (see RELEASE_CHECKLIST.md).
