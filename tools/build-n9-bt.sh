#!/bin/bash
# Builds tools/n9-bt (hci_nokia that keeps the TI1273 at 921600 baud) for the running kernel
R=$(cd "$(dirname "$0")/.." && pwd); K=${K:-$HOME/.cache/n9work/linux-android}
nice podman run --rm -v "$R/tools/n9-bt:/m" -v "$K:/src" -w /src localhost/nokia-n9-builder \
  make ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- M=/m clean modules 2>&1 | grep -v '^make'
