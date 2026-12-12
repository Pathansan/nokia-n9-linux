#!/usr/bin/env bash
set -euo pipefail

WORK_DIR="/work"
ROOTFS_DIR="${WORK_DIR}/rootfs"
OUT_DIR="${WORK_DIR}/out"
MOD_DIR="${OUT_DIR}/modules"
KERNEL_VER=$(cat "${OUT_DIR}/kernel.release")

rm -rf "${ROOTFS_DIR}"
mkdir -p "${ROOTFS_DIR}" "${OUT_DIR}"

echo "Running debootstrap (first stage, armhf bookworm)..."
debootstrap --arch=armhf --foreign --variant=minbase \
    --include=systemd,systemd-sysv,udev,kmod,iproute2,iputils-ping,ifupdown,openssh-server,sudo,nano,ca-certificates,wpasupplicant,wireless-tools,dbus \
    bookworm "${ROOTFS_DIR}" http://deb.debian.org/debian

echo "Copying qemu-arm-static for second stage..."
cp /usr/bin/qemu-arm-static "${ROOTFS_DIR}/usr/bin/"

echo "Running debootstrap (second stage)..."
chroot "${ROOTFS_DIR}" /debootstrap/debootstrap --second-stage

echo "Configuring system..."
echo "nokia-n9" > "${ROOTFS_DIR}/etc/hostname"

cat <<'EOF' > "${ROOTFS_DIR}/etc/hosts"
127.0.0.1   localhost
127.0.1.1   nokia-n9
EOF

cat <<'EOF' > "${ROOTFS_DIR}/etc/apt/sources.list"
deb http://deb.debian.org/debian bookworm main contrib non-free-firmware
deb http://deb.debian.org/debian bookworm-updates main contrib non-free-firmware
deb http://deb.debian.org/debian-security bookworm-security main contrib non-free-firmware
EOF

cat <<'EOF' > "${ROOTFS_DIR}/etc/fstab"
# Nokia N9 rootfs fstab (adjust device if booting from eMMC partition)
proc            /proc           proc    defaults          0       0
sysfs           /sys            sysfs   defaults          0       0
EOF

mkdir -p "${ROOTFS_DIR}/etc/network/interfaces.d"
cat <<'EOF' > "${ROOTFS_DIR}/etc/network/interfaces.d/usb0"
allow-hotplug usb0
iface usb0 inet static
    address 192.168.42.1
    netmask 255.255.255.0
EOF

# Load USB gadget ethernet module automatically if built as module
echo "g_ether" >> "${ROOTFS_DIR}/etc/modules"

chroot "${ROOTFS_DIR}" /bin/bash -c "
    echo 'root:n9' | chpasswd
    useradd -m -s /bin/bash -G sudo n9
    echo 'n9:n9' | chpasswd
    systemctl enable ssh || true
"

echo "Installing kernel modules (${KERNEL_VER}) into rootfs..."
mkdir -p "${ROOTFS_DIR}/lib/modules"
cp -a "${MOD_DIR}/lib/modules/${KERNEL_VER}" "${ROOTFS_DIR}/lib/modules/"
depmod -b "${ROOTFS_DIR}" "${KERNEL_VER}"

# Remove qemu-arm-static from final rootfs
rm -f "${ROOTFS_DIR}/usr/bin/qemu-arm-static"

echo "Creating rootfs tarball..."
tar -C "${ROOTFS_DIR}" -czf "${OUT_DIR}/nokia-n9-debian-armhf-rootfs.tar.gz" .

echo "Creating 1.5G sparse ext4 rootfs image..."
rm -f "${OUT_DIR}/nokia-n9-rootfs.ext4"
truncate -s 1536M "${OUT_DIR}/nokia-n9-rootfs.ext4"
mkfs.ext4 -L "n9-linux" -d "${ROOTFS_DIR}" "${OUT_DIR}/nokia-n9-rootfs.ext4"

echo "Rootfs build complete!"
ls -lh "${OUT_DIR}"
