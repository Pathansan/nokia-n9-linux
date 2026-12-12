# Nokia N9 (RM-696) Mainline Linux & Debian Rootfs Builder

Automated cross-build setup for running a modern mainline **Linux 6.6 LTS** kernel (`omap2plus_defconfig` + `ti/omap/omap3-n9.dtb`) with a **Debian 12 (Bookworm) `armhf`** root filesystem on the **Nokia N9** (TI OMAP3630, ARMv7).

## What This Builds

- `out/zImage` — Mainline Linux 6.6 LTS ARMv7 kernel
- `out/omap3-n9.dtb` — Device tree blob for Nokia N9 (`ti/omap/omap3-n9.dtb`)
- `out/zImage-dtb` — Kernel with appended DTB (for Ubiboot / `kexec`)
- `out/nokia-n9-debian-armhf-rootfs.tar.gz` — Debian 12 `armhf` rootfs tarball with kernel modules
- `out/nokia-n9-rootfs.ext4` — 1.5 GB sparse `ext4` rootfs image

## Default Rootfs Configuration

- **Hostname:** `nokia-n9`
- **Users:** `root` (password `n9`), `n9` (password `n9`, `sudo` enabled)
- **USB Gadget Networking (`usb0`):** Static IP `192.168.42.1/24` with `g_ether` and OpenSSH server enabled (`ssh n9@192.168.42.1`)

## Local Build (Podman)

```bash
podman build -t nokia-n9-builder .
podman run --rm -v "$PWD:/work:Z" nokia-n9-builder /work/build-kernel.sh
podman run --rm -v "$PWD:/work:Z" nokia-n9-builder /work/build-rootfs.sh
```

## GitHub Actions Build

Pushing to `main` or triggering the **Build Nokia N9 Linux** workflow manually runs the full kernel + rootfs build on GitHub runners and publishes the outputs as workflow artifacts.

## Flashing Notes (Nokia N9)

1. Put the Nokia N9 into **Flash/Update mode** (not Mass Storage mode).
2. Use **Ubiboot** + Nokia's `flasher` utility to dual-boot or chainload `zImage-dtb` with your rootfs placed on an eMMC partition or unpacked onto `/home` / dedicated Linux partition.
3. Keep a backup of your stock MeeGo 1.2 Harmattan firmware (`firmware.bin` / `emmc.bin`) before modifying partitions.
