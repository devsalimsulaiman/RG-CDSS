#!/usr/bin/env bash
# run_synthea_fhir_validation.sh -- reproduces results/v1.6.0_synthea_fhir/ (RG-CDSS v1.6.0).
# Needs: Java >= 17, Python env with requirements-lock.txt, internet access (or the files below pre-downloaded).
#   tools/synthea-with-dependencies.jar  Synthea (master-branch-latest release; version recorded in the log)
#   tools/validator_cli.jar              HL7 FHIR Validator (version recorded in the log)
#   tools/rgcdss-1.5.0/                  the archived v1.5.0 release (Zenodo 10.5281/zenodo.24706347), for the baseline bundles
# Usage: bash run_synthea_fhir_validation.sh <tools-dir> <work-dir>
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; TOOLS="$1"; WORK="$2"; OUT="$HERE/results/v1.6.0_synthea_fhir"
mkdir -p "$OUT" "$WORK"
# 1. Synthetic cohort (7 x 1,500 people, fixed seeds); keeps sepsis / septic-shock patients only
bash "$HERE/results/v1.6.0_synthea_fhir/scripts/generate_synthea_cohort.sh" "$TOOLS/synthea-with-dependencies.jar" "$WORK/cohort" | tee "$OUT/synthea_generation.log"
# 2. Replay through RG-CDSS v1.6.0 (decisions, oracle check, B2, bundles with the v1.6.0 mapper)
python "$HERE/synthea_replay.py" "$WORK/cohort/keep" "$WORK/replay_v160" > "$OUT/synthea_replay_run.txt"
cp "$WORK/replay_v160/decisions.csv" "$WORK/replay_v160/cohort.csv" "$WORK/replay_v160/synthea_replay_summary.json" "$OUT/"
# 3. Same decisions serialised by the archived v1.5.0 mapper (baseline for the validator)
cp "$HERE/synthea_replay.py" "$TOOLS/rgcdss-1.5.0/"
(cd "$TOOLS/rgcdss-1.5.0" && python synthea_replay.py "$WORK/cohort/keep" "$WORK/replay_v150" > /dev/null)
python -c "import json,sys; v=json.load(open(sys.argv[1]))['software_version']; assert v=='1.5.0', v" "$WORK/replay_v150/synthea_replay_summary.json"
# 4. FHIR R4 packages (packages.fhir.org, or the HL7 npm mirror when it is unreachable)
bash "$HERE/results/v1.6.0_synthea_fhir/scripts/install_fhir_pkg.sh" @hl7/hl7.fhir.r4.core hl7.fhir.r4.core 4.0.1 | tee "$OUT/fhir_packages.log"
bash "$HERE/results/v1.6.0_synthea_fhir/scripts/install_fhir_pkg.sh" hl7.fhir.xver-extensions hl7.fhir.xver-extensions 0.1.0 | tee -a "$OUT/fhir_packages.log"
# 5. HL7 FHIR Validator on every bundle (v1.5.0 baseline, v1.6.0) + the 12 canonical-case bundles
for V in v150 v160; do
  java -cp "$TOOLS/validator_cli.jar" "$HERE/results/v1.6.0_synthea_fhir/scripts/ValidateBundles.java" \
       "$WORK/replay_$V/bundles" none none "$OUT/validator_messages_synthea_$V.tsv" | tee "$OUT/validator_summary_synthea_$V.txt"
done
