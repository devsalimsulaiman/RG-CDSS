#!/usr/bin/env bash
# generate_synthea_cohort.sh <synthea-with-dependencies.jar> <outdir>
# Generates 7 Synthea batches of 1,500 living synthetic people (Massachusetts, fixed seeds),
# exports FHIR R4 only, and keeps only patient bundles that contain a Sepsis (SNOMED 91302008)
# or Septic shock (SNOMED 76571007) Condition. Everything else is deleted to save disk space.
set -euo pipefail
JAR="$1"; OUT="$2"; mkdir -p "$OUT/keep"
for SEED in 20261202 20261203 20261204 20261205 20261206 20261207 20261208; do
  rm -rf "$OUT/tmp"; mkdir -p "$OUT/tmp"
  ( cd "$OUT/tmp" && java -jar "$JAR" -s $SEED -cs $SEED -p 1500 \
      --exporter.fhir.export=true --exporter.ccda.export=false --exporter.csv.export=false \
      --exporter.hospital.fhir.export=false --exporter.practitioner.fhir.export=false \
      --exporter.baseDirectory=./output Massachusetts > "../synthea_seed_${SEED}.log" 2>&1 )
  n=0
  for f in "$OUT"/tmp/output/fhir/*.json; do
    if grep -q -E '"(91302008|76571007)"' "$f"; then cp "$f" "$OUT/keep/seed${SEED}_$(basename "$f")"; n=$((n+1)); fi
  done
  echo "seed $SEED: kept $n sepsis/septic-shock patient bundles"
done
rm -rf "$OUT/tmp"
echo "total kept: $(ls "$OUT/keep" | wc -l)"
