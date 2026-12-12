#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
echo "Waiting for Nokia N9 in NOLO/Cold-Flash mode to disable R&D mode (-R 0)..."
LD_LIBRARY_PATH="${SCRIPT_DIR}/out/lib" \
  "${SCRIPT_DIR}/out/0xFFFF" -R 0 -r
