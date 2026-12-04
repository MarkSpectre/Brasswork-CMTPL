#!/usr/bin/env bash
# Smoke test: run the tests, then the offline Phase 1 pipeline on the supplied data.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"

echo "== Python tests =="
python -m pytest

echo "== Offline pipeline =="
python -m pipeline --input data --output output --offline

echo "== Output files =="
ls -la output
