#!/bin/bash
# Copy the running N9 Alpine system to this computer (busybox tar over SSH,
# without /proc /sys /dev /run /tmp /mnt). Result: backup/alpine-DATE/root.tar.zst
set -euo pipefail
H=${N9_HOST:-root@192.168.42.1}
D=$(dirname "$0")/../backup/alpine-$(date +%Y%m%d-%H%M)
mkdir -p "$D"
ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null "$H" \
  'cd / && tar --numeric-owner -cf - --exclude=./proc/* --exclude=./sys/* --exclude=./dev/* --exclude=./run/* --exclude=./tmp/* --exclude=./var/cache/apk/* --exclude=./mnt/* . 2>/tmp/backup.err; true' \
  | zstd -q -T0 -9 -o "$D/root.tar.zst"
zstd -t -q "$D/root.tar.zst"
# busybox tar on the phone (no --one-file-system): refuse a near-empty result
[ $(stat -c %s "$D/root.tar.zst") -gt 50000000 ] || { echo "backup too small" >&2; exit 1; }
ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null "$H" 'apk info -v 2>/dev/null | sort; df -h /' > "$D/packages.txt"
ls -la "$D"
