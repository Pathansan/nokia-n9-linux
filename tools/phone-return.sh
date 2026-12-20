#!/bin/bash
# Run when the N9 is back on Leste. Step 1 is read-only; step 2 installs the watchdog safeguards.
# usage: tools/phone-return.sh check | safeguards
# Needs ~/.cache/n9work/lsh (ssh to the phone). Never touches NOLO, xloader or calibration.
set -u
LSH=${LSH:-$HOME/.cache/n9work/lsh}
OV=$(cd "$(dirname "$0")/../leste-overlay" && pwd)
case "${1:-check}" in
check)
  # a wedged module (negative refcount) or D-state tasks mean: do NOT reboot, see memory note
  $LSH 'uname -r; uptime; echo "--- modules"; lsmod | awk "\$3<0 || /omap3|ccs|smia|as3645/"; echo "--- D-state"; ps -eo stat,pid,comm | awk "\$1 ~ /^D/"; echo "--- dmesg tail"; dmesg | tail -n 15; echo "--- watchdog"; ls /dev/watchdog* ; pgrep -a n9-watchdog || echo "n9-watchdog not running"' ;;
safeguards)
  for f in usr/local/sbin/n9-watchdog etc/init.d/n9-watchdog etc/sysctl.d/90-n9-hung.conf; do
    $LSH "cat > /$f" < "$OV/$f" || exit 1
  done
  $LSH 'chmod 755 /usr/local/sbin/n9-watchdog /etc/init.d/n9-watchdog; sysctl -p /etc/sysctl.d/90-n9-hung.conf; rc-update add n9-watchdog default; rc-service n9-watchdog start; sleep 7; rc-service n9-watchdog status; sysctl kernel.hung_task_timeout_secs kernel.hung_task_panic' ;;
*) echo "usage: $0 check|safeguards"; exit 2 ;;
esac
