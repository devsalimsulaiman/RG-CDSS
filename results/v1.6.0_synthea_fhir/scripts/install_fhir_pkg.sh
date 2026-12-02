#!/usr/bin/env bash
# install_fhir_pkg.sh <npm-name> <fhir-package-id> <version>
# Installs an HL7 FHIR NPM package into ~/.fhir/packages from registry.npmjs.org (HL7 mirror,
# published by the HL7 FHIR product director) with SHA-1 verification. Used only where
# packages.fhir.org is unreachable from the run environment.
set -euo pipefail
NPM="$1"; ID="$2"; VER="$3"
DEST="$HOME/.fhir/packages/${ID}#${VER}"
[ -d "$DEST/package" ] && { echo "already installed: $ID#$VER"; exit 0; }
META=$(curl -fsS "https://registry.npmjs.org/${NPM//\//%2f}")
TARBALL=$(python3 -c "import json,sys;print(json.loads(sys.argv[1])['versions'][sys.argv[2]]['dist']['tarball'])" "$META" "$VER")
SHA=$(python3 -c "import json,sys;print(json.loads(sys.argv[1])['versions'][sys.argv[2]]['dist']['shasum'])" "$META" "$VER")
TMP=$(mktemp -d); curl -fsS -o "$TMP/p.tgz" "$TARBALL"
echo "$SHA  $TMP/p.tgz" | sha1sum -c -
mkdir -p "$DEST"; tar xzf "$TMP/p.tgz" -C "$DEST"
# npm scoped name (e.g. @hl7/hl7.fhir.r4.core) -> FHIR package id expected by the validator
sed -i "s#\"name\": *\"${NPM}\"#\"name\": \"${ID}\"#" "$DEST/package/package.json"
echo "installed $ID#$VER (sha1 $SHA)"
