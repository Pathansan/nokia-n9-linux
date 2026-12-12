# Nokia N9 (RM-696) Mainline Linux 6.6 LTS & Debian 12 XFCE4 Builder

Automated cross-build setup for running a patched mainline **Linux 6.6 LTS** kernel (`omap3-n9.dtb` with `nokia,pyrenees` AMOLED DSI display + Atmel maXTouch touchscreen) with a **Debian 12 (Bookworm) `armhf` XFCE4** graphical desktop (or lightweight **Alpine 3.20 `armv7`** test rootfs) on the **Nokia N9** (TI OMAP3630, ARMv7).

## What This Builds

- `out/zImage-dtb` — Self-contained OMAP3-only GZIP kernel with appended `omap3-n9.dtb` and embedded `initramfs`
- `out/omap3-n9.dtb` — Patched Nokia N9 device tree (`nokia,pyrenees` AMOLED display + `atmel,maxtouch` touchscreen)
- `nokia-n9-debian12-xfce.ext4.gz` — Built via GitHub Actions: Debian 12 `armhf` + XFCE4 + LightDM (auto-login `n9`) + Onboard virtual keyboard + NetworkManager + `firmware-ti-connectivity` + `maxtouch.cfg`
- `out/nokia-n9-rootfs.ext4` — Lightweight Alpine 3.20 `armv7` test rootfs (built locally via rootless Podman)

## Default Configuration

- **Hostname:** `nokia-n9`
- **Users:** `root` (password `n9`), `n9` (password `n9`, `sudo` enabled, LightDM auto-login)
- **USB Gadget Networking (`usb0`):** Static IP `192.168.42.1/24` (`g_ether`) with OpenSSH enabled (`ssh n9@192.168.42.1`)
- **Boot log:** `initramfs` automatically writes `dmesg` to `MyDocs/linux/boot.log`

## Safety Notes for Nokia N9 (`RM-696`) Testing

- **Never enable `no-ext-wd` or `no-lifeguard-reset` (`0xFFFF -F ...`):** Setting R&D mode + `no-ext-wd` can prevent the hardware power-button reset from working if stock MeeGo stalls on `bootreason usb`.
- **Keep R&D mode disabled (`-R 0`):** Our Linux 6.6 kernel stops `twl4030_wdt` automatically on probe (`twl4030_wdt_stop`) and auto-pets `omap_wdt` in kernel space (`CONFIG_WATCHDOG_HANDLE_BOOT_ENABLED=y`), so R&D watchdog flags are unnecessary.
- **Never touch `/dev/watchdog*` in `initramfs`** without keeping it open (writing `X` and closing re-arms a 60s reset).
- **RAM-booting with `0xFFFF`:** Always pass `-l -b` with **no custom cmdline** (the kernel's built-in `CONFIG_CMDLINE="console=tty0 ignore_loglevel"` is used automatically).

## Helper Scripts

```bash
# Safely RAM-boot Linux 6.6 without modifying flash or R&D flags:
./tools/ram-boot.sh

# Disable R&D mode and restore normal stock watchdogs/power-button behavior:
./tools/disable-rd-mode.sh
```
