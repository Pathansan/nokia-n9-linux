#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
DEBIAN_IMG="${1:-${SCRIPT_DIR}/debian12-xfce/nokia-n9-debian12-xfce.ext4}"
KERNEL_IMG="${2:-${SCRIPT_DIR}/out/zImage-dtb}"

if [ ! -f "${KERNEL_IMG}" ]; then
    echo "ERROR: Kernel image not found at ${KERNEL_IMG}" >&2
    exit 1
fi
if [ ! -f "${DEBIAN_IMG}" ]; then
    echo "ERROR: Debian 12 XFCE4 ext4 image not found at ${DEBIAN_IMG}" >&2
    exit 1
fi

# Detect Nokia N9 MyDocs block device (/dev/sda1 in Ubiboot Maintenance Mode, or /dev/sda in Harmattan Mass Storage)
DEV=""
if [ -b /dev/sda1 ]; then
    DEV="/dev/sda1"
elif [ -b /dev/sda ] && [ "$(lsblk -bno SIZE /dev/sda)" -gt 0 ]; then
    DEV="/dev/sda"
else
    echo "ERROR: Nokia N9 MyDocs block device not exposed (connect in Mass Storage or Ubiboot Maintenance Mode)." >&2
    exit 1
fi

MNT=$(lsblk -no MOUNTPOINT "${DEV}" 2>/dev/null || true)
if [ -z "${MNT}" ]; then
    MNT=$(udisksctl mount -b "${DEV}" 2>&1 | sed -n 's/.*at \(.*\)\./\1/p')
fi
echo "Deploying to ${DEV} mounted at ${MNT}..."

mkdir -p "${MNT}/linux"
cp -v "${KERNEL_IMG}" "${MNT}/linux/zImage-dtb"
[ -f "${SCRIPT_DIR}/out/omap3-n9.dtb" ] && cp -v "${SCRIPT_DIR}/out/omap3-n9.dtb" "${MNT}/linux/omap3-n9.dtb"
cp -v "${DEBIAN_IMG}" "${MNT}/linux/nokia-n9-debian12-xfce.ext4"

echo "Syncing filesystem (this may take 1-2 minutes for the 2.5 GB ext4 image)..."
sync
ls -lh "${MNT}/linux/"
udisksctl unmount -b "${DEV}" || true
echo "Deployment complete and safely unmounted!"
