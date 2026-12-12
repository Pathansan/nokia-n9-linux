#!/bin/sh
set -eu

WORK_DIR="/work"
ROOTFS_DIR="${WORK_DIR}/rootfs"
OUT_DIR="${WORK_DIR}/out"
MOD_DIR="${OUT_DIR}/modules"
KERNEL_VER=$(cat "${OUT_DIR}/kernel.release")

rm -rf "${ROOTFS_DIR}"
mkdir -p "${ROOTFS_DIR}" "${OUT_DIR}"

echo "Installing host tools in Alpine builder..."
apk add --no-cache e2fsprogs kmod openssl >/dev/null

echo "Installing Alpine 3.20 armv7 packages into ${ROOTFS_DIR}..."
apk --arch armv7 \
    -X https://dl-cdn.alpinelinux.org/alpine/v3.20/main \
    -X https://dl-cdn.alpinelinux.org/alpine/v3.20/community \
    --root "${ROOTFS_DIR}" \
    --initdb \
    --allow-untrusted \
    --no-scripts \
    add \
    alpine-base openrc openssh sudo nano kmod iproute2 \
    wpa_supplicant wireless-tools e2fsprogs ca-certificates

echo "Creating essential busybox symlinks for first boot..."
mkdir -p "${ROOTFS_DIR}/bin" "${ROOTFS_DIR}/sbin" "${ROOTFS_DIR}/usr/bin" "${ROOTFS_DIR}/usr/sbin"
for cmd in sh ash ls cat cp mv rm mkdir rmdir ln chmod chown mount umount grep sed awk sleep echo kill ps ip; do
    ln -sf /bin/busybox "${ROOTFS_DIR}/bin/${cmd}" 2>/dev/null || true
done
for cmd in init getty halt poweroff reboot modprobe insmod rmmod depmod ifup ifdown mdev; do
    ln -sf /bin/busybox "${ROOTFS_DIR}/sbin/${cmd}" 2>/dev/null || true
done

echo "Configuring OpenRC runlevels..."
mkdir -p "${ROOTFS_DIR}/etc/runlevels/sysinit" \
         "${ROOTFS_DIR}/etc/runlevels/boot" \
         "${ROOTFS_DIR}/etc/runlevels/default" \
         "${ROOTFS_DIR}/etc/runlevels/shutdown"

for svc in devfs dmesg mdev; do
    [ -e "${ROOTFS_DIR}/etc/init.d/${svc}" ] && ln -sf "/etc/init.d/${svc}" "${ROOTFS_DIR}/etc/runlevels/sysinit/${svc}"
done
for svc in hwclock modules sysctl hostname bootmisc networking; do
    [ -e "${ROOTFS_DIR}/etc/init.d/${svc}" ] && ln -sf "/etc/init.d/${svc}" "${ROOTFS_DIR}/etc/runlevels/boot/${svc}"
done
for svc in sshd; do
    [ -e "${ROOTFS_DIR}/etc/init.d/${svc}" ] && ln -sf "/etc/init.d/${svc}" "${ROOTFS_DIR}/etc/runlevels/default/${svc}"
done
for svc in mount-ro killprocs; do
    [ -e "${ROOTFS_DIR}/etc/init.d/${svc}" ] && ln -sf "/etc/init.d/${svc}" "${ROOTFS_DIR}/etc/runlevels/shutdown/${svc}"
done

echo "Configuring hostname, hosts, fstab, and USB networking..."
echo "nokia-n9" > "${ROOTFS_DIR}/etc/hostname"
printf "127.0.0.1\tlocalhost\n127.0.1.1\tnokia-n9\n" > "${ROOTFS_DIR}/etc/hosts"

cat <<'EOF' > "${ROOTFS_DIR}/etc/fstab"
proc            /proc           proc    defaults          0       0
sysfs           /sys            sysfs   defaults          0       0
EOF

mkdir -p "${ROOTFS_DIR}/etc/network"
cat <<'EOF' > "${ROOTFS_DIR}/etc/network/interfaces"
auto lo
iface lo inet loopback

auto usb0
iface usb0 inet static
    address 192.168.42.1
    netmask 255.255.255.0
EOF

cat <<'EOF' >> "${ROOTFS_DIR}/etc/modules"
phy-twl4030-usb
omap2430
g_ether
EOF

# Configure root and n9 user passwords (both "n9")
HASH=$(openssl passwd -6 "n9")
sed -i "s|^root:[^:]*:|root:${HASH}:|" "${ROOTFS_DIR}/etc/shadow"
if ! grep -q '^n9:' "${ROOTFS_DIR}/etc/passwd"; then
    echo "n9:x:1000:1000:Nokia N9 User:/home/n9:/bin/sh" >> "${ROOTFS_DIR}/etc/passwd"
    echo "n9:${HASH}:19000:0:99999:7:::" >> "${ROOTFS_DIR}/etc/shadow"
    echo "n9:x:1000:" >> "${ROOTFS_DIR}/etc/group"
    mkdir -p "${ROOTFS_DIR}/home/n9"
    chown 1000:1000 "${ROOTFS_DIR}/home/n9"
fi
sed -i 's/^# %wheel ALL=(ALL:ALL) ALL/%wheel ALL=(ALL:ALL) ALL/' "${ROOTFS_DIR}/etc/sudoers" 2>/dev/null || true
sed -i 's/^wheel:\(.*\)/wheel:\1,n9/; s/^wheel:x:10:,/wheel:x:10:/' "${ROOTFS_DIR}/etc/group" 2>/dev/null || true

# First-boot busybox --install -s helper
mkdir -p "${ROOTFS_DIR}/etc/local.d"
cat <<'EOF' > "${ROOTFS_DIR}/etc/local.d/00-busybox-links.start"
#!/bin/sh
/bin/busybox --install -s
update-ca-certificates 2>/dev/null || true
rm -f /etc/local.d/00-busybox-links.start
EOF
chmod +x "${ROOTFS_DIR}/etc/local.d/00-busybox-links.start"
[ -e "${ROOTFS_DIR}/etc/init.d/local" ] && ln -sf /etc/init.d/local "${ROOTFS_DIR}/etc/runlevels/default/local"

echo "Installing kernel modules (${KERNEL_VER}) and stock firmware blobs into rootfs..."
mkdir -p "${ROOTFS_DIR}/lib/modules" "${ROOTFS_DIR}/lib/firmware"
cp -a "${MOD_DIR}/lib/modules/${KERNEL_VER}" "${ROOTFS_DIR}/lib/modules/"
if [ -d "${WORK_DIR}/backup/firmware" ]; then
    cp -a "${WORK_DIR}/backup/firmware/." "${ROOTFS_DIR}/lib/firmware/"
fi
depmod -b "${ROOTFS_DIR}" "${KERNEL_VER}"

echo "Creating rootfs tarball..."
tar -C "${ROOTFS_DIR}" -czf "${OUT_DIR}/nokia-n9-alpine-armv7-rootfs.tar.gz" .

echo "Creating 512M sparse ext4 rootfs image..."
rm -f "${OUT_DIR}/nokia-n9-rootfs.ext4"
truncate -s 512M "${OUT_DIR}/nokia-n9-rootfs.ext4"
mkfs.ext4 -L "n9-linux" -d "${ROOTFS_DIR}" "${OUT_DIR}/nokia-n9-rootfs.ext4"

echo "Rootfs build complete!"
ls -lh "${OUT_DIR}"
