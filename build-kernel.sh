#!/usr/bin/env bash
set -euo pipefail

WORK_DIR="/work"
SRC_DIR="${WORK_DIR}/linux-src"
OUT_DIR="${WORK_DIR}/out"
MOD_DIR="${OUT_DIR}/modules"

mkdir -p "${OUT_DIR}" "${MOD_DIR}"

if [ ! -d "${SRC_DIR}/.git" ]; then
    echo "Cloning Linux 6.6 LTS..."
    git clone --depth 1 --branch linux-6.6.y \
        https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git \
        "${SRC_DIR}"
fi

cd "${SRC_DIR}"

export ARCH=arm
export CROSS_COMPILE=arm-linux-gnueabihf-

echo "Configuring omap2plus_defconfig..."
make omap2plus_defconfig

# Enable appended DTB (needed for Nokia N9 Ubiboot/kexec) and built-in display + USB gadget
./scripts/config \
    --enable ARM_APPENDED_DTB \
    --enable ARM_ATAG_DTB_COMPAT \
    --enable DEVTMPFS \
    --enable DEVTMPFS_MOUNT \
    --enable EXT4_FS \
    --enable BTRFS_FS \
    --enable MMC_OMAP_HS \
    --enable DRM \
    --enable DRM_FBDEV_EMULATION \
    --enable DRM_OMAP \
    --enable DRM_PANEL_DSI_CM \
    --enable FRAMEBUFFER_CONSOLE \
    --enable USB_GADGET \
    --enable USB_MUSB_HDRC \
    --enable USB_MUSB_OMAP2PLUS \
    --enable USB_MUSB_DUAL_ROLE \
    --enable PHY_TWL4030_USB \
    --enable USB_ETH \
    --enable USB_ETH_RNDIS \
    --enable USB_G_MULTI \
    --enable USB_G_NCM

make olddefconfig

NPROC=$(nproc)
echo "Building zImage, modules, and Nokia N9 DTB using ${NPROC} cores..."
make -j"${NPROC}" zImage modules ti/omap/omap3-n9.dtb

echo "Installing kernel artifacts..."
cp arch/arm/boot/zImage "${OUT_DIR}/zImage"
cp arch/arm/boot/dts/ti/omap/omap3-n9.dtb "${OUT_DIR}/omap3-n9.dtb"
cat "${OUT_DIR}/zImage" "${OUT_DIR}/omap3-n9.dtb" > "${OUT_DIR}/zImage-dtb"

rm -rf "${MOD_DIR}"
mkdir -p "${MOD_DIR}"
make INSTALL_MOD_PATH="${MOD_DIR}" modules_install

KERNEL_VER=$(make -s kernelrelease)
echo "${KERNEL_VER}" > "${OUT_DIR}/kernel.release"
echo "Kernel build complete: ${KERNEL_VER}"
