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

if command -v apk >/dev/null 2>&1; then
    apk --arch armv7 \
        -X https://dl-cdn.alpinelinux.org/alpine/v3.20/main \
        --root "${WORK_DIR}/tmp-bb" \
        --initdb --allow-untrusted --no-scripts \
        add busybox-static >/dev/null
    cp "${WORK_DIR}/tmp-bb/bin/busybox.static" "${INITRAMFS_DIR}/bin/busybox"
    rm -rf "${WORK_DIR}/tmp-bb"
else
    TMP_BB=$(mktemp -d)
    curl -fsSL https://dl-cdn.alpinelinux.org/alpine/v3.20/main/armv7/APKINDEX.tar.gz -o "${TMP_BB}/idx.tar.gz"
    BB_VER=$(tar -xOzf "${TMP_BB}/idx.tar.gz" APKINDEX | awk '/^P:busybox-static$/{f=1} f && /^V:/{print substr($0,3); exit}')
    curl -fsSL "https://dl-cdn.alpinelinux.org/alpine/v3.20/main/armv7/busybox-static-${BB_VER}.apk" -o "${TMP_BB}/bb.apk"
    tar -xzf "${TMP_BB}/bb.apk" -C "${TMP_BB}" bin/busybox.static 2>/dev/null || true
    cp "${TMP_BB}/bin/busybox.static" "${INITRAMFS_DIR}/bin/busybox"
    rm -rf "${TMP_BB}"
fi
chmod +x "${INITRAMFS_DIR}/bin/busybox"

for cmd in sh mount umount mkdir sleep switch_root losetup mdev cat ls echo ifconfig ip telnetd dmesg sync; do
    ln -sf /bin/busybox "${INITRAMFS_DIR}/bin/${cmd}"
done

cat <<'EOF' > "${INITRAMFS_DIR}/init"
#!/bin/sh
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
mkdir -p /dev/pts
mount -t devpts devpts /dev/pts

echo "Nokia N9 Linux 6.6 initramfs starting..."
ifconfig usb0 192.168.42.1 netmask 255.255.255.0 up 2>/dev/null || true

MYDOCS_DEV=""
i=0
while [ -z "$MYDOCS_DEV" ] && [ "$i" -lt 15 ]; do
    for dev in /dev/mmcblk0p1 /dev/mmcblk1p1 /dev/mmcblk*p1; do
        if [ -b "$dev" ]; then
            MYDOCS_DEV="$dev"
            break
        fi
    done
    [ -z "$MYDOCS_DEV" ] && sleep 1
    i=$((i + 1))
done

echo "Detected MyDocs partition: ${MYDOCS_DEV:-none}"
if [ -n "$MYDOCS_DEV" ] && mount -t vfat -o rw "$MYDOCS_DEV" /mnt/mydocs 2>/dev/null; then
    mkdir -p /mnt/mydocs/linux
    dmesg > /mnt/mydocs/linux/boot.log 2>&1 || true
    sync
    for img in nokia-n9-debian12-phosh.ext4 nokia-n9-debian12-xfce.ext4 nokia-n9-rootfs.ext4; do
        if [ -f "/mnt/mydocs/linux/$img" ]; then
            echo "Mounting /mnt/mydocs/linux/$img..."
            if mount -t ext4 -o loop,rw "/mnt/mydocs/linux/$img" /newroot 2>/dev/null; then
                mkdir -p /newroot/mnt/mydocs
                mount --move /mnt/mydocs /newroot/mnt/mydocs 2>/dev/null || true
                echo "Switching root to $img..."
                exec switch_root /newroot /sbin/init
            fi
        fi
    done
fi

echo "Fallback shell on usb0 (192.168.42.1) and tty0..."
ifconfig usb0 192.168.42.1 netmask 255.255.255.0 up 2>/dev/null || true
telnetd -F -l /bin/sh &
exec /bin/sh
EOF
chmod +x "${INITRAMFS_DIR}/init"

cd "${INITRAMFS_DIR}"
find . -print0 | cpio --null -ov --format=newc 2>/dev/null > "${OUT_DIR}/initramfs.cpio"
gzip -9 -c "${OUT_DIR}/initramfs.cpio" > "${OUT_DIR}/initramfs.cpio.gz"
ls -lh "${OUT_DIR}/initramfs.cpio" "${OUT_DIR}/initramfs.cpio.gz"
