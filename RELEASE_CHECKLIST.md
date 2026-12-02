# Release checklist: v1.5.0 → GitHub → Zenodo DOI → manuscript

> **Status (2026-12-01):** v1.5.0 released on Zenodo, version DOI 10.5281/zenodo.24706347 (repository devsalimsulaiman/RG-CDSS).
> Steps 1–6 are done; DOI inserted in README, CITATION.cff, the About page and the manuscript. Remaining: step 8 after acceptance.

> **1.6.1 (prepared 2026-12-02):** 1,100-case benchmark. Release: push, publish GitHub release `v1.6.1` (Zenodo issues the DOI),
> then put the DOI in CITATION.cff (`doi`, `date-released`), README badge/citation, `rgcdss/ui/pages/about.py` and both papers (ref [32], where it says "[DOI to be added]").
>
> **1.6.0 released 2026-12-02 on Zenodo, version DOI 10.5281/zenodo.24749341** (metadata files updated afterwards; no code change).
> Original plan: FHIR mapper fix + Synthea replay + HL7 validator results
> (`results/v1.6.0_synthea_fhir/`). To release: push to GitHub, set `version`/`date-released` in `CITATION.cff` and `.zenodo.json`
> to 1.6.0, publish a GitHub release `v1.6.0` (Zenodo issues a new version DOI), then cite that DOI for the Synthea/FHIR results in
> the paper. Until then the paper cites the results as "version 1.6.0, development repository".

The manuscript, the repository and the Zenodo record must name the same version (**1.5.0**, file `VERSION`).

1. **Decide the licence.** `LICENSE` ships as MIT. Confirm with your institution (UTP intellectual-property policy) or replace it
   (Apache-2.0 is the common alternative), and keep `CITATION.cff`, `.zenodo.json` and `pyproject.toml` consistent.
2. **ORCID iDs.** Salim Liman Sulaiman (0009-0006-0130-995X) is already in `CITATION.cff` and `.zenodo.json`. Add co-authors' iDs the same way if they have them (creators → `"orcid": "0000-..."`).
3. **Run everything on the manuscript machine** (Intel Core i7-6500U laptop, idle, mains power):
   `python -m pytest` and five times `python verify_extras.py --json results/v1.5.0_runN.json > results/v1.5.0_runN.txt`.
   Check that sections 1–3 and 5–6 are identical to `results/v1.5.0_review_environment/`. Tables III–IV must match exactly (seeded). Update Table V and the
   latency sentence in Section V only if the v1.5.0 timings differ from the v1.4.0 logs (the decision code is functionally unchanged).
4. **Create the GitHub repository** from this folder (do not commit `.venv/`, `__pycache__/`). Check the CI badge is green.
5. **Connect the repository to Zenodo** (Zenodo → GitHub → enable the repository), then **publish a GitHub release** tagged `v1.5.0`.
   Zenodo reads `.zenodo.json` and issues a **version DOI** (cite this one) and a **concept DOI** (all versions).
   Alternative without GitHub: upload a ZIP of this folder on zenodo.org → New upload → Software, using the same metadata.
6. **Insert the version DOI** in: manuscript reference [32] and the Data and Code Availability statement; `CITATION.cff` (`doi`,
   `date-released`, `repository-code`); `README.md` badge and citation; `rgcdss/ui/pages/about.py` (`DOI_PLACEHOLDER`).
   Commit as v1.5.1 *only if* code changes; metadata-only edits can be made on the Zenodo record without a new version.
7. Optional: reserve the DOI first (Zenodo "Reserve DOI" on a draft upload) so the manuscript can cite it before publication.
8. After acceptance, add the article DOI to the Zenodo record as a related identifier (`isSupplementTo`).
