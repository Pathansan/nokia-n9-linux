#!/usr/bin/env bash
# Wait for the N9's bootloader on USB (it shows for 0.5-1 s at a start) and hand
# it to 0xFFFF at once. 0xFFFF's own waiting loop reopens every USB device each
# time round and often missed it.
#   tools/nolo-catch.sh TIMEOUT_S 0xFFFF-arguments...
set -euo pipefail
cd "$(dirname "$0")/.."
end=$((SECONDS + $1)); shift
export LD_LIBRARY_PATH=$PWD/out/lib
T=${NOLO_TOOL:-$PWD/out/0xFFFF-slowflash}
echo "waiting for the bootloader"
while [ $SECONDS -lt $end ]; do
  for f in /sys/bus/usb/devices/*-*/idProduct; do
    p=; read -r p < "$f" 2>/dev/null || continue
    [ "$p" = 0105 ] || continue
    read -r v < "${f%idProduct}idVendor" || continue
    [ "$v" = 0421 ] || continue
    echo "caught at $(date +%T.%N)"
    exec "$T" "$@"
  done
  read -r -t 0.01 <> <(:) || true
done
echo "not seen"; exit 1
