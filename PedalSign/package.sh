#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
ipa=BikeOS-Connect-unsigned.ipa
test -s "$ipa"
unzip -tq "$ipa"
python3 test.py
files=(pedal.py test.py README.md RELEASE.md install.sh pedalsign.timer pedalsign.service pedalsign-now.service "$ipa")
shasum -a 256 "${files[@]}" > SHA256SUMS
shasum -a 256 -c SHA256SUMS
out=$(mktemp -d)
mkdir "$out/PedalSign"
cp "${files[@]}" SHA256SUMS "$out/PedalSign/"
(cd "$out" && zip -qr PedalSign-Linux-0.2.0.zip PedalSign)
cp "$out/PedalSign-Linux-0.2.0.zip" .
