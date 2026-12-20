#!/bin/sh
set -eu

WORK_DIR="${WORK_DIR:-/work}"
INITRAMFS_DIR="${WORK_DIR}/initramfs"
OUT_DIR="${WORK_DIR}/out"

rm -rf "${INITRAMFS_DIR}"
mkdir -p "${OUT_DIR}" "${INITRAMFS_DIR}/bin" "${INITRAMFS_DIR}/sbin" \
         "${INITRAMFS_DIR}/proc" "${INITRAMFS_DIR}/sys" \
         "${INITRAMFS_DIR}/dev" "${INITRAMFS_DIR}/mnt/mydocs" \
         "${INITRAMFS_DIR}/newroot" "${INITRAMFS_DIR}/lib/firmware"

if [ -f "${WORK_DIR}/firmware/maxtouch.cfg" ]; then
    cp "${WORK_DIR}/firmware/maxtouch.cfg" "${INITRAMFS_DIR}/lib/firmware/maxtouch.cfg"
fi

# Debian's busybox-static 1:1.37.0-6+b9 for armhf. Alpine's has no telnetd or
# udhcpd, so the rescue shell could never open with it
cp "${WORK_DIR}/configs/busybox-armhf" "${INITRAMFS_DIR}/bin/busybox"
chmod +x "${INITRAMFS_DIR}/bin/busybox"

for cmd in sh mount umount mkdir sleep switch_root losetup mdev cat ls echo ifconfig ip telnetd dmesg sync; do
    ln -sf /bin/busybox "${INITRAMFS_DIR}/bin/${cmd}"
done

cp "${WORK_DIR}/configs/initramfs-init" "${INITRAMFS_DIR}/init"
# RESCUE=1: the rescue/installer kernel, always stops at a root shell on USB
if [ "${RESCUE:-0}" = 1 ]; then : > "${INITRAMFS_DIR}/rescue"; fi
chmod +x "${INITRAMFS_DIR}/init"

cd "${INITRAMFS_DIR}"
find . -print0 | cpio --null -ov --format=newc 2>/dev/null > "${OUT_DIR}/initramfs.cpio"
gzip -9 -c "${OUT_DIR}/initramfs.cpio" > "${OUT_DIR}/initramfs.cpio.gz"
ls -lh "${OUT_DIR}/initramfs.cpio" "${OUT_DIR}/initramfs.cpio.gz"
