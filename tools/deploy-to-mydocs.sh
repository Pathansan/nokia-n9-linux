#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
DEBIAN_IMG="${1:-${SCRIPT_DIR}/debian12-phosh/nokia-n9-debian12-phosh.ext4}"
KERNEL_IMG="${2:-${SCRIPT_DIR}/out/zImage-dtb}"

if [ ! -f "${KERNEL_IMG}" ]; then
    echo "ERROR: Kernel image not found at ${KERNEL_IMG}" >&2
    exit 1
fi
if [ ! -f "${DEBIAN_IMG}" ]; then
    echo "ERROR: Debian 12 Phosh ext4 image not found at ${DEBIAN_IMG}" >&2
    exit 1
fi

# Safely detect Nokia N9 MyDocs VFAT block device (Harmattan Mass Storage 0421:0518 or Ubiboot USB Gadget)
DEV=""
for candidate in /dev/sd[a-z]1 /dev/sd[a-z]; do
    [ -b "${candidate}" ] || continue
    SIZE=$(lsblk -dnbo SIZE "${candidate}" 2>/dev/null || echo 0)
    [ "${SIZE:-0}" -gt 0 ] || continue
    FSTYPE=$(lsblk -dno FSTYPE "${candidate}" 2>/dev/null || true)
    [ "${FSTYPE}" = "vfat" ] || continue
    UDEV_INFO=$(udevadm info --query=property --name="${candidate}" 2>/dev/null || true)
    if echo "${UDEV_INFO}" | grep -Eq '^ID_VENDOR_ID=(0421|0525)$|^ID_MODEL=.*(N9|Nokia|File-Stor_Gadget)'; then
        DEV="${candidate}"
        break
    fi
done

if [ -z "${DEV}" ]; then
    echo "ERROR: Nokia N9 MyDocs VFAT device not found (expected USB vendor 0421/0525 with vfat filesystem)." >&2
    echo "Connect the N9 in Mass Storage or Ubiboot Maintenance Mode and retry." >&2
    exit 1
fi

MNT=$(lsblk -dno MOUNTPOINT "${DEV}" 2>/dev/null || true)
if [ -z "${MNT}" ]; then
    udisksctl mount -b "${DEV}"
    MNT=$(lsblk -dno MOUNTPOINT "${DEV}" 2>/dev/null || true)
fi
if [ -z "${MNT}" ] || [ ! -d "${MNT}" ]; then
    echo "ERROR: Failed to resolve mountpoint for ${DEV}" >&2
    exit 1
fi
echo "Deploying to ${DEV} mounted at ${MNT}..."

mkdir -p "${MNT}/linux"
cp -v "${KERNEL_IMG}" "${MNT}/linux/zImage-dtb"
[ -f "${SCRIPT_DIR}/out/omap3-n9.dtb" ] && cp -v "${SCRIPT_DIR}/out/omap3-n9.dtb" "${MNT}/linux/omap3-n9.dtb"
cp -v "${DEBIAN_IMG}" "${MNT}/linux/nokia-n9-debian12-phosh.ext4"

echo "Syncing filesystem (this may take 1-2 minutes for the 2.5 GB ext4 image)..."
sync
ls -lh "${MNT}/linux/"
udisksctl unmount -b "${DEV}" || true
echo "Deployment complete and safely unmounted!"
