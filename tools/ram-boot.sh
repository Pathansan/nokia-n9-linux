#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
KERNEL="${1:-${SCRIPT_DIR}/out/zImage-dtb}"
echo "Waiting for Nokia N9 in NOLO/Cold-Flash mode to RAM-boot ${KERNEL} (R&D mode untouched)..."
# IMPORTANT: Do NOT pass -F no-ext-wd / no-lifeguard-reset or custom cmdline on RM-696.
# The Linux 6.6 kernel handles omap_wdt (WATCHDOG_HANDLE_BOOT_ENABLED=y) and twl4030_wdt (stopped on probe).
LD_LIBRARY_PATH="${SCRIPT_DIR}/out/lib" \
  "${SCRIPT_DIR}/out/0xFFFF" -m "kernel:${KERNEL}" -l -b
