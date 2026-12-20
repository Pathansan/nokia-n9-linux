#!/usr/bin/env bash
set -euo pipefail

WORK_DIR="${WORK_DIR:-/work}"
SRC_DIR="${WORK_DIR}/linux-src"
OUT_DIR="${WORK_DIR}/out"
MOD_DIR="${OUT_DIR}/modules"
PATCH_FILE="${WORK_DIR}/patches/nokia-n9-display-touch.patch"

mkdir -p "${OUT_DIR}" "${MOD_DIR}"

if [ ! -d "${SRC_DIR}/.git" ]; then
    echo "Cloning Linux 6.6 LTS..."
    git clone --depth 1 --branch linux-6.6.y \
        https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git \
        "${SRC_DIR}"
fi

cd "${SRC_DIR}"

if [ -f "${PATCH_FILE}" ]; then
    if git apply --reverse --check "${PATCH_FILE}" 2>/dev/null; then
        echo "Patch already applied: ${PATCH_FILE}"
    else
        echo "Applying ${PATCH_FILE}..."
        git apply "${PATCH_FILE}"
    fi
fi

# PowerVR SGX530 kernel driver (vendored in gpu/, kept out of the patch file)
"${WORK_DIR}/tools/add-pvrsgx.sh" "${SRC_DIR}"

export ARCH=arm
export CROSS_COMPILE=arm-linux-gnueabihf-

echo "Configuring omap2plus_defconfig..."
make omap2plus_defconfig

# Trim to OMAP3 only + fast GZIP compression + built-in N9 display, touch, watchdogs, USB
./scripts/config \
    --enable KERNEL_GZIP \
    --disable KERNEL_LZMA \
    --disable ARCH_OMAP2 \
    --disable ARCH_OMAP4 \
    --disable SOC_OMAP5 \
    --disable SOC_AM33XX \
    --disable SOC_AM43XX \
    --disable SOC_DRA7XX \
    --disable SOC_TI81XX \
    --disable PCI \
    --disable ATA \
    --disable BTRFS_FS \
    --disable NFS_FS \
    --module SOUND \
    --module SND \
    --module SND_SOC \
    --module SND_SOC_OMAP_MCBSP \
    --module SND_SOC_TWL4030 \
    --module SND_SOC_NOKIA_N950 \
    --module SND_SOC_TLV320DAC33 \
    --module SND_SOC_TPA6130A2 \
    --module BT_HCIUART_NOKIA \
    --module BATTERY_BQ27XXX \
    --module BATTERY_BQ27XXX_I2C \
    --module SENSORS_LIS3_I2C \
    --module AK8975 \
    --enable LEDS_CLASS_FLASH \
    --module LEDS_AS3645A \
    --module INPUT_TWL4030_VIBRA \
    --module KEYBOARD_TWL4030 \
    --module CRYPTO_LZ4 \
    --enable ARM_APPENDED_DTB \
    --enable ARM_ATAG_DTB_COMPAT \
    --enable ARM_ATAG_DTB_COMPAT_CMDLINE_EXTEND \
    --set-str CMDLINE "console=tty0 ignore_loglevel omap_wdt.early_enable=1 omap_wdt.timer_margin=30 panic=10" \
    --enable CMDLINE_EXTEND \
    --enable USER_NS \
    --module WLCORE_SDIO \
    --enable DEVTMPFS \
    --enable DEVTMPFS_MOUNT \
    --enable EXT4_FS \
    --enable MMC_OMAP_HS \
    --enable WATCHDOG \
    --enable WATCHDOG_CORE \
    --enable WATCHDOG_SYSFS \
    --enable WATCHDOG_HANDLE_BOOT_ENABLED \
    --enable OMAP_WATCHDOG \
    --enable TWL4030_WATCHDOG \
    --enable DRM \
    --enable DRM_FBDEV_EMULATION \
    --enable DRM_OMAP \
    --enable SGX \
    --enable PVRSGX_1_17_4948957 \
    --enable SGX_DRM \
    --module SGX_OMAP \
    --disable PREEMPT_NONE \
    --enable PREEMPT_VOLUNTARY \
    --enable DRM_PANEL_DSI_CM \
    --enable FRAMEBUFFER_CONSOLE \
    --enable TOUCHSCREEN_ATMEL_MXT \
    --enable USB \
    --enable USB_GADGET \
    --enable USB_MUSB_HDRC \
    --enable USB_MUSB_OMAP2PLUS \
    --enable USB_MUSB_GADGET \
    --enable TWL4030_USB \
    --enable NOP_USB_XCEIV \
    --enable USB_ETH \
    --enable USB_ETH_RNDIS \
    --disable USB_G_MULTI \
    --disable USB_G_NCM

if [ -f "${OUT_DIR}/initramfs.cpio" ]; then
    ./scripts/config --set-str INITRAMFS_SOURCE "${OUT_DIR}/initramfs.cpio"
fi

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
