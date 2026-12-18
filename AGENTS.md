# AGENTS.md — Nokia N9 (`RM-696`) Linux 6.6 + Debian 12 XFCE4

Guide for AI agents working in this repository.

## 1. Critical Safety Rules (READ FIRST)

- **NEVER enable R&D mode (`0xFFFF -R 1`) or watchdog-disable flags (`no-omap-wd`, `no-ext-wd`, `no-lifeguard-reset`) in NOLO.**
  - Enabling `no-ext-wd` + `no-lifeguard-reset` previously caused stock MeeGo Harmattan to stall at `kernel version 2.6.32 bootreason usb` with a red LED and disabled the hardware power-button reset, requiring >24h battery drain to recover.
  - Keep `R&D mode: disabled` (`-R 0`). Use `./tools/disable-rd-mode.sh` if R&D mode is ever accidentally set.
- **NEVER flash NAND/kernel/bootloader partitions without explicit user confirmation.**
  - All testing should use non-destructive RAM boot (`./tools/ram-boot.sh` or `0xFFFF -m kernel:out/zImage-dtb -l -b`).
- **NEVER commit or persist GitHub tokens/PATs** in tracked files or `.git/config`.
- **NEVER touch `/dev/watchdog*` in `initramfs`** without keeping it open (opening and closing without magic-close `V` arms a 60s reset).

## 2. Target Hardware & Boot Facts (`RM-696`)

- **SoC / PMIC:** TI OMAP3630/DM3730 ES1.2, TWL5031 PMIC (`ti,twl5031`, compatible with `twl4030_wdt`).
- **Display:** `nokia,pyrenees` (`480x854` AMOLED DSI command-mode panel, `panel-dsi-cm`, `fb0` via `omapdrmdrmfb`).
- **Touchscreen:** Atmel maXTouch (`atmel_mxt_ts` at `1-004b`), firmware config `firmware/maxtouch.cfg` (bundled into `initramfs` at `/lib/firmware/maxtouch.cfg`). Note: kernel reports `X853Y479` (X/Y orientation vs `480x854` display may need a `TransformationMatrix` in `overlay/etc/X11/xorg.conf.d/20-touchscreen.conf` once tested in XFCE4).
- **Internal eMMC:** **`/dev/mmcblk1`** (14.8 GiB Hynix), NOT `mmcblk0`:
  - `mmcblk1p1`: VFAT `MyDocs` (8.8 GiB) — mounts on host as `0421:0518` Mass Storage
  - `mmcblk1p2`: Harmattan stock rootfs (4 GiB)
  - `mmcblk1p3`: Harmattan `/home` (2 GiB)
- **USB Gadget:** `g_ether` (`0525:a4a2`, CDC Ethernet ECM), static `192.168.42.1/24` on `usb0` (marked unmanaged in `overlay/etc/NetworkManager/conf.d/10-unmanaged-usb0.conf` so NetworkManager does not drop it).
- **Physical side buttons note:** Verified in stock Harmattan `/proc/interrupts` that neither `twl4030_pwrbutton` nor `twl4030_keypad` increments on press (likely side-button flex/domes); **do not rely on physical buttons or Harmattan Mass Storage (`0421:0518`)**.
  - **Hands-free workflow:** Once Linux 6.6 is running, deploy all kernel/rootfs updates **over SSH (`192.168.42.1`)** directly to `/mnt/mydocs/linux/`, arm the 50 ms NOLO poller, and run `sudo reboot` over SSH. This catches `0421:0106` → `0421:0105` completely hands-free!
  - **Clearing NOLO R&D flags:** In `0xFFFF/src/main.c`, passing `-F` forces R&D mode ON in the same invocation. Always use two separate invocations (`0xFFFF -F ""` then `0xFFFF -R 0`, as in `tools/disable-rd-mode.sh`). Both `R&D flags` (empty) and `R&D mode: disabled` were verified clean on this device.
  - To catch NOLO (`0421:0105` or `0421:0106`) without missing the short window, poll `/sys/bus/usb/devices/*/idProduct` every 50ms and ignore `0421:0518` (Mass Storage).

## 3. NOLO RAM-Boot Requirements (`0xFFFF`)

NOLO (`2.3.6`) boots unsigned `out/zImage-dtb` with `R&D mode: disabled` **only if all 3 rules hold**:
1. **NO custom cmdline** passed to `0xFFFF -b` — configure `CONFIG_CMDLINE="console=tty0 ignore_loglevel omap_wdt.early_enable=1 omap_wdt.timer_margin=30"` inside the kernel with `CONFIG_CMDLINE_EXTEND=y`.
2. **NO separate `-m initfs`** passed to `0xFFFF` — embed `out/initramfs.cpio` via `CONFIG_INITRAMFS_SOURCE` so nothing overwrites the appended DTB.
3. **Kernel trimmed to OMAP3-only with GZIP** (`~7.2 MB` `zImage-dtb`); full `omap2plus_defconfig` LZMA (~22 MB) hangs before `/init`.

## 4. Host Build Environment (Steam Deck / SteamOS)

- Host OS is SteamOS (immutable `/`, no host `gcc`, `debootstrap`, or `pmbootstrap`).
- **Local builds:** Run inside rootless Podman:
  - Kernel (`linux-src` -> `out/zImage-dtb`, `out/omap3-n9.dtb`, `out/modules`): `localhost/nokia-n9-builder:latest` (built from `Containerfile`).
  - `initramfs` (`build-initramfs.sh` -> `out/initramfs.cpio`): `docker.io/library/alpine:3.20`.
  - Inspect/patch `nokia-n9-debian12-xfce.ext4` without root mount: `debugfs` and `e2fsck` inside `localhost/nokia-n9-builder:latest`.
- **Debian 12 (`armhf`) XFCE4 rootfs builds:** Rootless Podman cannot run `debootstrap` (`mknod: Operation not permitted`). Use `.github/workflows/build-nokia-n9.yml` on GitHub Actions (`ubuntu-24.04` with `sudo`), which produces `zImage-dtb`, `initramfs`, and `nokia-n9-debian12-xfce.ext4.gz`.

## 5. Repository Layout

- `build-kernel.sh` — Configures OMAP3-only Linux 6.6 LTS, embeds `initramfs.cpio`, compiles `zImage-dtb`, `omap3-n9.dtb`, and modules.
- `build-initramfs.sh` — Builds BusyBox `armv7` initramfs, bundles `firmware/maxtouch.cfg`, auto-detects `/dev/mmcblk*p1`, dumps `dmesg` to `MyDocs/linux/boot.log`, and `switch_root`s into `nokia-n9-debian12-xfce.ext4`.
- `build-rootfs.sh` — Lightweight local Alpine 3.20 `armv7` fallback rootfs builder.
- `patches/nokia-n9-display-touch.patch` — Kernel patch for `omap3-n9.dts` (`&dss`/`&dsi`/`nokia,pyrenees`), `omap3-n950-n9.dtsi` (`atmel,maxtouch`, `vaux1`/`vio`), `panel-dsi-cm.c`, `dispc.c`, `omap_drv.c`, and `twl4030_wdt.c`.
- `overlay/` — Debian 12 XFCE4 Mobile configs (LightDM autologin `n9`/`n9`, X11 fbdev/touchscreen, DPI 160 dark theme, Onboard phone keyboard, `zramswap`, `modules-load.d/nokia-n9.conf`, static `usb0`, `systemd` watchdog/journald overrides, `/usr/local/bin/n9-status`).
- `tools/` — `ram-boot.sh`, `disable-rd-mode.sh`, `deploy-to-mydocs.sh`.
- `configs/ubiboot-debian12.conf` — Ubiboot dual-boot config template (for permanent setup after RAM-boot is verified).
- `.github/workflows/build-nokia-n9.yml` — CI/CD pipeline building kernel + Debian 12 XFCE4 Mobile rootfs.

## 6. Watchdog Architecture (Why the 60s Reset Happened & How It Is Fixed)

- `omap_wdt` (`wdt@48314000`, 60s default) only activates the kernel's background auto-pinger (`WDOG_HW_RUNNING` via `CONFIG_WATCHDOG_HANDLE_BOOT_ENABLED=y`) if `early_enable=1` is passed.
- With `omap_wdt.early_enable=1 omap_wdt.timer_margin=30` in `CONFIG_CMDLINE`, `WATCHDOG_HANDLE_BOOT_ENABLED=y` keeps `omap_wdt` fed in kernel space indefinitely, and `overlay/etc/systemd/system.conf.d/10-watchdog.conf` (`RuntimeWatchdogSec=off`) prevents `systemd` from opening `/dev/watchdog0` and fighting it.
- `twl4030_wdt` stops the TWL5031 PMIC watchdog on probe and logs `cfg before=... after_stop=...`, falling back to `WDOG_HW_RUNNING` auto-ping if hardware keeps it active. Verified live: `cfg before=0x1c after_stop=0x1c` -> `WDOG_HW_RUNNING` engaged, uptime >45 min stable.

## 7. Current Live Status & Next Steps (Handoff Notes)

- **Verified working on hardware (`Linux 6.6.165-dirty`):**
  - Hands-free SSH `sudo reboot` -> NOLO (`0421:0106` -> `0421:0105`) -> RAM-boot (`debian12-phosh/zImage-dtb`).
  - Watchdogs (`omap_wdt` + `twl4030_wdt`) stable past 45+ minutes.
  - Display (`omapdrm` / `nokia,pyrenees` `480x854`, boot brightness `120/255`) and Atmel maXTouch (`maxtouch.cfg` applied -> native `X479Y853`, no rotation hack needed).
  - I2C-1 (`&i2c2`) devices verified live: `0x55` (`bq27521` fuel gauge, live `voltage_now`), `0x6b` (`bq24156` USB charger), `0x19` (`tlv320dac33`), `0x60` (`tpa6130a2`), `0x39` (`apds990x`).
  - `&mcspi4` (`ti,wl1273`) probes cleanly (`wl1271_spi spi3.0: selected chip family is wl127x`).
  - **Debian 12 Phosh Mobile** (`nokia-n9-debian12-phosh.ext4`, `phosh-core` + `phoc` with `WLR_RENDERER=pixman`, `scale = 1.5`, `squeekboard`, `ti1273.bin` injected) is deployed on `MyDocs/linux/` and `phosh.service` runs (~95 MiB RAM).
- **Open items to finish next:**
  1. **Phosh display refresh / blank screen:** `phoc` (`WLR_RENDERER=pixman`) + `phosh` run cleanly with `dpms=On`, `brightness=120`, `Output 'DSI-1' added 48mm x 87mm`, yet screen looked off to the user—check (a) `upower.service` 50s D-Bus timeout in `journalctl -b`, (b) whether `omapdrm` DSI command-mode panel (`panel-dsi-cm`) needs `DRM_IOCTL_MODE_DIRTYFB` / atomic flush with `phoc` pixman renderer, and (c) `squeekboard` OSK D-Bus activation (`sm.puri.OSK0`).
  2. **USB charging (`bq24156-0`):** Driver registers at `/sys/class/power_supply/bq24156-0`, but reports `status=Not charging` even after `echo host > mode`. Inspect `bq24156-0` I2C registers (`registers` sysfs attr) and `twl4030_usb` / `bq2415x` charge-enable (`CE` bit / `stat`) so the N9 actively charges over USB while running Linux.
  3. **Wi-Fi (`wlan0`) & Bluetooth (`hci0`):** `wl1271_spi` selects `wl127x`, but `wlan0` did not appear yet (verify `wl12xx` probe + `ti-connectivity/wl127x-fw-5-sr.bin` / `wl1271-nvs.bin`). Bluetooth `hci0` uploaded `ti1273.bin` (39 KB) then hit `Opcode 0x1003 failed: -110` (check `ti1273_le.bin` vs `ti1273.bin` or `hci_nokia` baudrate/wakeup GPIO).
