#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
echo "Waiting for Nokia N9 in NOLO/Cold-Flash mode to clear all R&D flags (-F \"\") and then disable R&D mode (-R 0)..."
# NOTE: 0xFFFF forces R&D mode ON whenever -F is passed, so -F "" and -R 0 MUST be two separate invocations.
LD_LIBRARY_PATH="${SCRIPT_DIR}/out/lib" \
  "${SCRIPT_DIR}/out/0xFFFF" -F ""
LD_LIBRARY_PATH="${SCRIPT_DIR}/out/lib" \
  "${SCRIPT_DIR}/out/0xFFFF" -R 0 -r
