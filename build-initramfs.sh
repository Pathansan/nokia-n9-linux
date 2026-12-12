#!/bin/sh
set -eu

WORK_DIR="/work"
INITRAMFS_DIR="${WORK_DIR}/initramfs"
OUT_DIR="${WORK_DIR}/out"

rm -rf "${INITRAMFS_DIR}"
mkdir -p "${INITRAMFS_DIR}/bin" "${INITRAMFS_DIR}/sbin" \
         "${INITRAMFS_DIR}/proc" "${INITRAMFS_DIR}/sys" \
         "${INITRAMFS_DIR}/dev" "${INITRAMFS_DIR}/mnt/mydocs" \
         "${INITRAMFS_DIR}/newroot"

apk --arch armv7 \
    -X https://dl-cdn.alpinelinux.org/alpine/v3.20/main \
    --root "${WORK_DIR}/tmp-bb" \
    --initdb --allow-untrusted --no-scripts \
    add busybox-static >/dev/null

cp "${WORK_DIR}/tmp-bb/bin/busybox.static" "${INITRAMFS_DIR}/bin/busybox"
chmod +x "${INITRAMFS_DIR}/bin/busybox"
rm -rf "${WORK_DIR}/tmp-bb"

for cmd in sh mount umount mkdir sleep switch_root losetup mdev cat ls echo; do
    ln -sf /bin/busybox "${INITRAMFS_DIR}/bin/${cmd}"
done

cat <<'EOF' > "${INITRAMFS_DIR}/init"
#!/bin/sh
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev

echo "Nokia N9 Linux 6.6 initramfs starting..."
i=0
while [ ! -b /dev/mmcblk0p1 ] && [ "$i" -lt 20 ]; do
    sleep 1
    i=$((i + 1))
done

if mount -t vfat -o rw /dev/mmcblk0p1 /mnt/mydocs 2>/dev/null; then
    if [ -f /mnt/mydocs/linux/nokia-n9-rootfs.ext4 ]; then
        if mount -t ext4 -o loop,rw /mnt/mydocs/linux/nokia-n9-rootfs.ext4 /newroot 2>/dev/null; then
            mkdir -p /newroot/mnt/mydocs
            mount --move /mnt/mydocs /newroot/mnt/mydocs 2>/dev/null || true
            exec switch_root /newroot /sbin/init
        fi
    fi
fi

echo "Fallback shell (failed to mount nokia-n9-rootfs.ext4)"
exec /bin/sh
EOF
chmod +x "${INITRAMFS_DIR}/init"

cd "${INITRAMFS_DIR}"
find . -print0 | cpio --null -ov --format=newc 2>/dev/null | gzip -9 > "${OUT_DIR}/initramfs.cpio.gz"
ls -lh "${OUT_DIR}/initramfs.cpio.gz"
