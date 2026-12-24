# Handover: Nokia N9 Linux (2026-12-20, 13:05)

For the next agent. Branch `cheip-n9`, last commit `cf8db81` (pushed). The camera and
battery work below is **not committed**. Full history: `DEV_LOG.md`; rules: `AGENTS.md`.

## Goal

Make the owner's N9 (RM-696, OMAP3630, 1 GB RAM, 16 GB eMMC) a phone for daily use:
music, YouTube, light games, web. Must have: Wi-Fi, wake by touch, app store, GPU,
auto-rotate, a smooth interface. Calls are not needed. Wi-Fi works: leave it as is.
**Current task: the rear camera**, asked for by the owner ahead of the battery work.

## Rules from the owner

- NEVER overwrite, erase or cold-flash `xloader`, `2nd`, `secondary` (NOLO) or calibration
  partitions unless told to in that same turn. NEVER flash NAND, kernel or bootloader
  without explicit confirmation. Try new kernels from RAM first.
- NEVER run `dd`, `mkfs`, `fdisk` or `parted` on the computer's own disks.
- Never delete the stock MeeGo recovery images. Never enable R&D mode or the
  watchdog-disable flags in NOLO. Never open and close `/dev/watchdog*` in the initramfs.
- If a flash or RAM boot gives no USB network or serial within 90 s: stop and report.
- Pause and ask only if the phone needs hands-on work, the same failure happens 3 times
  with no new signal, or a fix needs a big change (kernel tree, partitions, display server).
- Performance work must not lower picture quality.
- Commit and push only when asked. This repo is public: no IMEI, serial number, Wi-Fi
  password, email address or tokens (the first two appear in dmesg and the kernel command line).

## Facts that prevent damage

- The phone's **power and volume buttons are dead**. If it hangs, the owner has to open it
  and disconnect the battery. Before a restart check `lsmod` for a refcount of -1 and
  `ps` for processes in D state. Never kill a script during `rmmod`/`insmod`.
- One agent at a time: two were working on this phone on 12-20 and got in each other's way.
- `/tmp` on the phone is emptied at restart. Login is back about 65 s after a restart.
- Restarting the interface blanks the screen for about 15 s; that has alarmed the owner.

## State of the phone

- Single ext4 partition, kernel `6.6.164-n9a-dirty` (flashed), interface `cheip-shell` r11.
- X driver patched (`patches/xf86-video-omap`), its package is on hold.
- `/lib/modules/6.6.164-n9a-dirty/updates/`: new `ccs.ko`, `omap3-isp.ko`, `n9-lens.ko`.
  They override the originals, which are still in place. Go back: delete them, run `depmod`.
- Loaded by hand now, lamp off. After a restart the camera drivers are **not** loaded
  (blacklist in `n9-power.conf`).

## Rear camera: what works (all tested on the phone)

- **Why there was no picture:** this IMX125 module does not put its CSI-2 lanes in the idle
  state (LP-11) at power-up, and its clock then never stops, so the ISP receiver waits for
  ever. Fix: a quirk that starts and stops the sensor once before each stream (module
  0x10/0x4242). Pins, lanes, polarity and regulators were right all along.
- **Battery:** the ISP's IOMMU kept the camera power domain on. It is now released when the
  camera is closed; `cam_pwrdm` goes to RET a few seconds later.
- **Live picture:** sensor 2x2 binned -> CCDC -> preview -> resizer -> `/dev/video6`,
  640x480 UYVY, 16.8 fps. Full-size raw 3568x2464 also works (`/dev/video2`).
- **Lamp:** `/sys/class/leds/as3645a:flash/brightness`, 0 or 1, group video.
- **Focus:** AD5836 at i2c address 0x0e on bus 1, position 0-1023, only answers while the
  sensor streams. A sweep gave one clean sharpness peak (at 384 for a nearby object).

Traps:
- The bus needs line widths divisible by 4: crop the sensor to 3568 (1784 binned), not 3572.
- CCDC pad 2 gives one line less than it gets (1232 -> 1231). Every next pad must match.
- Entities are now called `imx125 ...`, not `smiapp ...`. No `UYVY` via `v4l2-ctl`
  (`vfgrab.py` sets it by ioctl).

Files: `patches/camera/` (kernel patch, `n9-lens` source), `out/builds/20261220-camera/`
(modules, test pictures; not in git), `tools/camera/` (test scripts; they expect to be in
`/tmp` on the phone; `yuv.py` runs on the computer and makes a PNG).

Start by hand, as root on the phone:

    modprobe leds-as3645a; modprobe ccs; modprobe omap3-isp; modprobe n9-lens
    echo n9-lens 0x0e > /sys/bus/i2c/devices/i2c-1/new_device
    bash /tmp/vf.sh        # 45 frames, the last one in /tmp/vf1.yuv

`n9-lens` is built and loads, and its `position` file exists. Writing to it while the camera
streams is **not tested**; the focus sweep used `/dev/i2c-1` directly (`af.py`).

## Rear camera: next steps

1. Camera backend for the interface (**nothing written yet**). The Camera app exists:
   `cheip-n9/shell/src/camera.rs` (`Preview`, `Still`) and `ctl_camera.rs`. It expects
   libcamera; add an N9 path with V4L2/media ioctls. `ctl_rotate::n9()` detects the phone.
2. Colour: subtract black level 64 (`VIDIOC_OMAP3ISP_CCDC_CFG`, BLCLAMP, `dcsubval`), white
   balance with `VIDIOC_OMAP3ISP_PRV_CFG` (`wbal`, 0x20 = 1.0). Pictures are green until then.
   Which coefficient belongs to which colour is still to be found out.
3. Automatic exposure: `exposure` 0-2486, `analogue_gain` 0-224, on the pixel array.
4. Autofocus by a sharpness sweep; full-size photo saved as JPEG; correct rotation (ask the owner
   which way is up). Video last: software encoding only.
5. Load the drivers and create the lens device at start (`/etc/local.d`), and give group video
   write access to `position`.
6. Front camera: not started. Its cable may be the one that tore when the phone was opened.

## Battery work (paused)

- Fixed 13:40: no charging after unplug and replug (`n9-charged`, see the end of `DEV_LOG.md`).
  Uncommitted, on the phone; the old version there is `/root/n9-charged.before`.
  A real unplug and replug is still to be tried.
- Uncommitted, on the phone: `leste-overlay/etc/modprobe.d/n9-power.conf`,
  `leste-overlay/etc/local.d/06-n9-power.start`. With them deep idle rose from 0 to about 80 %.
- A 12 % deep-idle reading right after the camera test was not followed up: measure again with the
  camera drivers loaded but unused.
- The log is `/var/log/n9-power.csv` (time, mA, mV, %, screen, backlight, deep-idle %).
  `/root/n9-powerlog.py` was restarted at 12:57 and waits for the cable to be unplugged.
- Open: the gauge reads too high while charging; no real standby yet; the 1 GHz trial.

## Other open items

- Store: remove the Calculator test, test search and a game/music app, show the download size.
- The on-screen keyboard covers GNOME Calculator's keys. First opening of Settings takes ~0.6 s.
- The auto-restart part of `n9-xdrv-trial` is untested, and so are the `update_rows` unit tests.
- Merging `cheip-n9` into `main` was offered; no answer yet.

## Tools on the owner's computer (not in git)

- `~/.cache/n9work/p '<command>'`: root shell on the phone (USB, else Wi-Fi).
- `~/.cache/n9work/up DEST FILE...`: copy files to the phone and verify them.
- `~/.cache/n9work/linux-android`: kernel source with all changes. One module:
  `make M=drivers/media/i2c/ccs modules` in the container `localhost/nokia-n9-builder`.
- Interface: rsync `cheip-n9/` to `~/.cache/n9work/cheipbuild/snap/`, then `go.sh LOG`
  (6-7 min, about 9 GB RAM). Wait until the container has exited before copying the result.
- `tools/nolo-catch.sh 90 -m kernel:.../zImage-dtb -l -b`: RAM boot (start it, then restart the phone).
- Backups: `backup/` (some are private, never publish) and `out/builds/`.
