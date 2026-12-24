#!/bin/bash
# Builds tools/n9-cpuvolt against the source copy of the running kernel (6.6.164-n9a).
R=$(cd "$(dirname "$0")/.." && pwd); K=${K:-$HOME/.cache/n9work/linux-android}
nice podman run --rm -v "$R/tools/n9-cpuvolt:/m" -v "$K:/src" -w /src localhost/nokia-n9-builder \
  make ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- M=/m clean modules 2>&1 | grep -v '^make'
