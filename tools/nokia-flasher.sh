#!/usr/bin/env bash
# Nokia's own flasher 3.12.1 in a sandbox: USB only, no network, no home.
# On the N9 the bootloader does not write the kernel itself; the flasher loads the
# "APE algorithm" from the stock firmware (-a) and writes through that.
#   tools/nokia-flasher.sh KERNEL flasher-arguments...   (in the sandbox: ape-algo, kernel)
# Only the flashing part (tools/fiasco-extract.py main.bin ape-algo) is given to it, so the
# bootloader and rootfs images in the stock firmware cannot be written by accident.
# flasher .deb sha256 c1b613952af32c1484cfcdf0b16d652b11770d77aa549d27c33a02dc2b95ac82
set -euo pipefail
cd "$(dirname "$0")/.."
K=$(realpath "$1"); shift
W=$HOME/.cache/n9work
exec bwrap --unshare-all --die-with-parent --ro-bind /usr /usr --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --proc /proc --dev /dev --dev-bind /dev/bus/usb /dev/bus/usb --ro-bind /sys /sys --tmpfs /tmp \
  --ro-bind "$PWD/out/lib" /l --setenv LD_LIBRARY_PATH /l \
  --ro-bind "$W/nokflasher/flasher" /w/flasher --ro-bind "$W/fw/ape-algo.bin" /w/ape-algo --ro-bind "$K" /w/kernel \
  --chdir /w /w/flasher "$@"
