# Nokia N9 (RM-696) development log

## Status, 2026-12-18 (Linux 6.6.164-dirty, Debian 12 Phosh, RAM-booted)

| Subsystem | State | Notes |
|---|---|---|
| Boot | works, RAM-boot only | `tools/ram-boot.sh`; nothing is flashed, so a power-off returns to Harmattan |
| Display, Phosh | works | software rendering (pixman); checked by screenshot, not by eye |
| Touchscreen, volume keys, accelerometer | input devices present | not tested by hand |
| USB network, SSH | works | 192.168.42.1 |
| USB charging | works | +170 to +410 mA; `n9-charged` |
| Battery percentage | works, estimate | from a generic Li-ion voltage table, not measured on this battery |
| Wi-Fi | scans | joining a network is not tested |
| Audio | stream runs, speaker amplifier switches on | not confirmed by ear; headphones and microphone not tested |
| Clock | works | RTC ignores writes; `n9-clock` keeps an offset |
| Bluetooth | broken | see below |
| GPU acceleration | not started | needs the PowerVR SGX530 driver |
| Suspend | disabled | not tested |
| Modem, camera, GPS, FM radio | not started | |

## Root causes fixed

- **Phosh "session failed"**: upower.service needs user namespaces, the kernel had none; upowerd failed
  and gsd-power crashed the session. Fixed with `CONFIG_USER_NS=y` and a `PrivateUsers=no` drop-in.
- **No charging**: the TWL5031 BCC raises the bq24156's CD (charge disable) pin unless its watchdog is
  kicked every few seconds (charger register 5 read 0x2c, CD_STATUS set). `n9-charged` kicks it and stops
  charging outside 0-45 C, above 4.3 V, or if the gauge stops answering.
- **Wi-Fi**: retail N9s have the WL1271 on SDIO (MMC3), not on McSPI4 like the N950.
- **0 % battery**: the bq27521 has no state of charge; it is estimated from the open circuit voltage.
- **twl4030_charger** drives TWL4030 registers the TWL5031 does not have: disabled in the device tree.
- **/etc and 1,027 other paths owned by uid 1001**: `cp -a` of the CI checkout. Now `--no-preserve=ownership`.
- **usb0 ifup failed**: the initramfs had already set the address; now `ip addr replace`.
- **SSH host keys** were created in CI and shipped in a public artifact; new images create their own.

## Open

- **Bluetooth**: ti1273.bin loads, its last command switches to 3.69 Mbaud, then every HCI command times
  out (0x1003 or 0x0c03). Tried without effect: 20/50 ms delays around the switch, keeping the wakeup line
  high, not changing the host's speed. CTS is asserted. Next: trace the received bytes after the switch.
- **Permanent boot**: Ubiboot or flashing the kernel partition; needs the owner's decision.
- `build-kernel.sh` fails if `linux-src` has an older version of the patch applied: reset that tree first.

## Sources

Charging, SDIO, battery estimate and audio are based on <https://github.com/smatkovi/n950-maemo-leste>
(kernel patches GPL-2.0, scripts MIT) and <https://github.com/smatkovi/n950-battery-rescue>.

## GPU (PowerVR SGX530) - 2026-12-18, in progress

- Decision (user): hardware GL is required (small games); any mobile-focused UI is fine, so Phosh/Wayland may be replaced by an X11 shell.
- Kernel side builds: openpvrsgx driver (DDK 1.17.4948957) vendored in `gpu/`, integrated by `tools/add-pvrsgx.sh`, module `pvrsrvkm_omap3630_sgx530_125.ko`. Build: `out/builds/20261218-sgx/`.
- Needed kernel changes: `SGX`, `SGX_DRM`, `SGX_OMAP=m`, `PREEMPT_VOLUNTARY` (driver requires a preemptible kernel), `EXPORT_SYMBOL(__vmalloc_node_range)`, `gpu@0` node under `sgx_module` (omap36xx.dtsi), SGX clock 195.2 MHz (omap3-n950-n9.dtsi). 6.6 compat edits to pvr-drv.c are listed in `gpu/README.md`.
- NOT tested on hardware yet (phone stuck at the Ubiboot "selection failed" screen, no button to reset). Untested: module load, GPU probe, power domain without `prm_gfx` (6.6 has none for OMAP3).
- Still to do: TI user space (`sgx-ddk-um-n950`, see ref/leste/sgx/build-deb.sh; closed source, check licence before bundling), Mesa pvr DRI loader, X11 mobile UI, GLES2 test.
- Other open items from the same session: CPU boost (1 GHz OPP is turbo, off by default), app store (gnome-software), Ubiboot autoreboot patch (`ubi/ubiboot-02.menus.autoreboot.cpio`, not yet on phone).

## Maemo Leste userland for GPU - 2026-12-18 (decision + prep, nothing run on the phone yet)

- Decision (user): switch the userland to Maemo Leste (Hildon, OpenRC) so the SGX530 gets hardware GL. Phosh/Debian image stays as fallback.
- Source: release `leste-n9-20261116` of smatkovi/n950-maemo-leste (pre-release by its author; claims display, GPU, Wi-Fi SDIO, charging, modem work on an N9; Bluetooth/FM not). Downloaded to ~/.cache/n9work/leste-n9/dl, sha256 verified.
- `tools/prepare-leste-image.sh` builds `nokia-n9-leste.ext4` rootlessly: grows to 3 GiB, adds `leste-overlay/` (OpenRC `n950-usbnet` -> usb0 192.168.42.1, `n9-charged`), this kernel's modules, fresh SSH host keys (the release ships identical keys in every copy), root's authorized_keys, random root password in `<image>.root-password`.
- initramfs now tries `nokia-n9-leste.ext4` first. Kernel with it: `out/builds/20261218-leste/zImage-dtb` (6.6.164 + SGX driver, PREEMPT_VOLUNTARY).
- Why the earlier ubiboot test failed: Leste's notes say the stock and open-mode MeeGo kernels hang at the root mount after ubiboot's kexec; a patched kernel (`zImage_2.6.32.54-dfl61-20121301-mmcfix-nokia`, in the same release) is needed. The open-mode kernel and preinit_harmattan staged earlier on MeeGo's /boot and /sbin are therefore the wrong ones.
- TI user-space licence (TI Text File License): binary redistribution allowed unmodified, TI devices only, licence text must accompany. The Leste image already contains them; nothing from TI is vendored in this repo.
- Phone is stuck at ubiboot "Boot OS/kernel selection failed" (RAM-booted, no working power button, no software way out; waits for the battery to run flat).
- Next: when the phone is back: copy the image to MyDocs/linux, RAM-boot `20261218-leste`, check `pvrsrvinit`, GLES2, Hildon; then CPU boost, app manager, ubiboot with the mmcfix kernel + autoreboot patch (`ubi/ubiboot-02.menus.autoreboot.cpio`).

## Leste userland on 6.6.164 + SGX driver - first RAM-boot (2026-12-19)

- Ubiboot: the "selection failed" error was the user tapping Harmattan entry 1 (`Image-2.6.32.54-fbconsole`), a kernel file that was never installed. Not a kexec hang. Only `zImage_2.6.32.54-openmode_l2fix` exists in `/boot`.
- Patched menu archive (`ubiboot/n9-menu-reboot.patch`) installed via MyDocs/boot (`.orig` backups of cpio + conf on the phone, md5 d1e1a6eb.. / 18f7416a..). RAM-booted Ubiboot with telnet on for one test, ran `reboot2 s` by hand: phone back in MeeGo in about 30 s. Telnet then switched off again. Auto-restart after failure and the "i" tile restart are NOT yet tested.
- Copied `nokia-n9-leste.ext4` (3 GiB, md5 f45db039..) to MyDocs/linux, checksum verified on the phone.
- RAM-booted `out/builds/20261218-leste/zImage-dtb` (sha256 05b8601f..), nothing flashed. Kernel up, USB gadget up, but no IPv4 at 192.168.42.1: Leste's own usbnet config puts 192.168.42.2 on usb0 as well (clashes with the PC). Reached it over IPv6 link-local with the installed key.
- Verified: pvrsrvkm loads, "UM DDK and KM DDK match [ OK ]", hildon-desktop maps pvr_dri.so + libGLESv2_PVR_MESA + libsrv_um (GPU compositing), Xorg uses omap_pvr EXA; wlcore/wl12xx loaded, wlan0 present (not yet associated); charging reports Charging and n9-charged runs; 282 MB RAM used; CPU ondemand at 800 MHz.
- Seen, not yet fixed: drm_copy_field WARNING from pvrsrvinit (drm version string NULL), Xorg "failed to allocate 0x0 bo", AIGLX omap_dri.so missing (GLX falls back to swrast; EGL/GLES path is the PVR one), iio-sensor-proxy crashed, Bluetooth firmware nokia/ti1273.bin missing.
- Open: remove duplicate usb0 address, touch lag during first boot (load ~7 from indexer), Wi-Fi test, GLES benchmark (no GL tools installed yet, needs network), wake gesture, app store.

## Landscape panel, Leste Hildon on GPU, phosh GPU spike (2026-12-19)

- Black bars / cut-off Hildon: not a kernel scanout error (plane was 480x854 at 0,0). Hildon is landscape-only; Leste runs the N9 landscape 854x480 with the PANEL turning the picture (DCS address mode 0x60 = MX|MV, partial mode on the 854 visible rows). My 6.6 port had pyrenees as 480x854 with no address mode. Added `address_mode`/`partial` to `panel-dsi-cm.c` (patch regenerated, 17 files). Real scanout read with `DRM GETFB + PRIME mmap` (X root screenshots via xwd do NOT show the GPU-composited picture).
- Noise stripe along one edge (user photo): the panel has 864 lines of memory, 854 shown; without partial mode the unwritten lines are scanned. Fix added (SET_PARTIAL_ROWS + ENTER_PARTIAL_MODE), build `out/builds/20261219-landscape2` (sha256 373252d1..), NOT yet tested on the phone.
- Touch: Atmel reports portrait 0..479 x 0..853. Landscape mapping x'=touchY, y'=479-touchX (CTM `0 1 0 -1 0 1 0 0 1`), not yet applied/verified.
- mce keeps the touchscreen inhibited while blanked (`/sys/class/input/input0/inhibited`), so touch cannot wake; `req_tklock_mode_change unlocked` over D-Bus does turn the display on. Double-tap wake service still to build.
- Wi-Fi: wlcore degrades after a drop (auth timeouts until `ip link set wlan0 down/up`); AP also deauths on inactivity with power save on. Added `n9-wifi` (wpa_cli hook: DHCP + power off) and `n9-wifi-watch` (cycles the interface after 3 bad checks) to `leste-overlay/`. Network saved in the phone's wpa_supplicant.conf (hashed PSK, not in repo).
- PHOSH GPU SPIKE (negative): PowerVR EGL works on GBM (GLES2, win surfaces, EGL_WL_bind_wayland_display) but has no EGL_EXT_image_dma_buf_import. phoc 0.46 / wlroots 0.18 refuses to create its GLES2 renderer ("EGL_EXT_image_dma_buf_import not supported"). So phosh cannot composite on the SGX without a custom renderer path (e.g. EGL_MESA_drm_image) in wlroots. Weston's gbm/gl-renderer would fit this EGL but phosh needs phoc's layer-shell.

## 2026-12-19 — Rotation-capable panel, portrait X11 phone shell (live-tested, RAM-boot)
- Kernel `out/builds/20261219-rotate/`: panel-dsi-cm offers 480x854 (native) and 854x480 modes; MADCTL follows the mode, partial mode removes the noise stripe. Verified by user: both orientations aligned.
- Shell: openbox + `n9-shell` (GTK3: status bar, nav bar, app grid, quick settings, switcher, lock) + onboard, in `leste-overlay/`. Rendered correctly on the real scanout.
- Services added: n9-wifi (+watch), n9-touchwake, n9-rotate (enabled). Session switch `n9-session-select n9` run on the phone.
- Installed on phone: epiphany, mpv, yt-dlp, gnome-software (~160 MB; root image has ~1.1 GB free).
- NOT verified: real touch-to-wake double tap, touch matrices after rotation, accelerometer axes (phone only tested flat), onboard keyboard, Wi-Fi after cold boot, boot into the n9 session. Reboot from Leste lands in MeeGo and needs an SDK-mode tap.

## 2026-12-19 (later) — Cheip-style look, Settings and Store
- Evaluated Cheip OS: its shell is a smithay Wayland compositor on Qualcomm MDP, store = Waydroid; not portable to SGX530/OMAP3. Decision (user): keep our X11 shell, copy the look (black, lime accent #c6f432, pill/rounded tiles).
- New: `usr/local/share/n9/theme.css` (shared), `n9-settings` (Wi-Fi scan/connect, display, rotation, sound, battery, storage, apps, about), `n9-store` (apt search/install/remove, featured list), `n9-ctl` actions wifi-scan/connect/forget, apt-install/remove/update (input validated, sudoers unchanged).
- Verified on phone: both apps render on the real scanout; `n9-ctl apt-install/remove` and `wifi-scan` work as user. Not verified with a real finger: scrolling, Wi-Fi connect dialog + keyboard, Install button.
- GNOME Software still segfaults (libgobject hash lookup after PackageKit start); Store replaces it for now.

## 2026-12-19 (night) — Home screen, app drawer, first-party apps
- Shell: home page (clock/date, dock, swipe-up handle) + app drawer (grid); ◀ leaves drawer, ● returns home and closes in-process apps. Status bar uses symbolic icons.
- Apps run inside the shell process (`lib/n9/*.py`, launched via `open_inproc`): Settings, Store, Calculator, Notes, Files, Clock (stopwatch/timers), Gallery, Music (mpv). Opening is ~0.5–0.8 s instead of 2–5 s.
- Bugs found+fixed: in-process launcher in wrong class (silent fallback to external launch); openbox rule un-maximizes our WM class at map (re-maximize after map); Entry in the shell process crashed with BadWindow under XIM (GTK_IM_MODULE=gtk-im-context-simple); nav ◀ now calls the app's on_back().
- Verified by scripted taps + real-scanout screenshots: drawer, Calculator layout/keys, Settings→Wi-Fi→back→close, Store open/back, no shell crash in that sequence. Not verified with a finger.
- Deployed live only; `leste-overlay/` has everything but no image rebuild yet.
- Shell (later): notification server (org.freedesktop.Notifications) + toast + shade list + lock-screen summary; gradient wallpaper; app switcher as cards with close/close-all; uniform rounded icon tiles; 120 ms crossfade home<->drawer. Scripted smoke test (drawer, Calculator, switcher, home, shade) passed with no shell crash. Real touch-wake and tilt-rotate remain unverified (need the user).

## 2026-12-19 — Camera bring-up (first look)
- Kernel `out/builds/20261219-camera/` adds VIDEO_CCS (module), V4L2_FLASH_LED_CLASS, VIDEO_AD5820 (module); NOT RAM-booted yet. Matching .ko files saved there.
- Loaded ccs/ccs-pll/v4l2-flash-led-class into the running kernel: the rear sensor on i2c 1-0010 probes ("smia", sensor 00-0125 rev 4, module 10-4242-0204, no quirks; optional `ccs/*.fw` firmware not present). omap3_isp exposes video0-6 but no /dev/media0 and no v4l-subdev nodes, even after reloading omap3_isp, so the ISP's async notifier is not completing. Next: find what the ISP is still waiting for (second endpoint? flash/lens subdev?), check `media-ctl`, then capture a frame.
- Front camera: no node in the DT; unknown sensor — not started.
- Camera (later): the ISP media graph only appears after `leds-as3645a` is rebuilt with V4L2_FLASH_LED_CLASS (the sensor's async notifier waits for the flash subdev). Graph: smiapp pixel_array/binner/scaler (3572x2464 SRGGB10) -> CSI2a -> CCDC -> /dev/video2 (RG10). Per-fd format: set the format in the same process that streams (v4l2-ctl cannot, ENUM_FMT is empty; use /tmp/capture.py-style ioctls with 32-bit struct sizes).
- Result: sensor streams (frame counter increments ~8 fps via i2c), but the ISP CSI2 receiver sees nothing: no CSI2 IRQs, CCDC stop timeout. Next: lane mapping (N9 DT says data-lanes <1 3>, upstream N950 uses <3 1>), polarity, CSIPHY power. A module-parameter lane sweep was started, but killing it mid-rmmod left omap3_isp stuck (refcount -1); a reboot is needed to clear it. Debug instrumentation saved as `out/builds/20261219-camera/camera-debug.patch` (+ dbg .ko); linux-src restored to clean.
- Wallpaper picker (Settings > Wallpaper, `lib/n9/n9_theme.py`, stored in ~/.config/n9/wallpaper) rendered on the host with an offscreen GTK window; not yet deployed to the phone (phone unreachable: hung in shutdown, waiting for battery drain).
- Built `out/builds/20261219-camera-lanes31/` (same as 20261219-camera but N9 csi2a `data-lanes = <3 1>`); DT source restored to <1 3>.

## n9-shell project, Phase 1 (host-side, phone offline)
- New `n9-shell/` project: event-driven services (power via UPower or kernel uevents, network via rtnetlink, audio via `pactl subscribe`, backlight sysfs, Gio-based freedesktop notification server), 6 unit tests (private D-Bus session) passing, `build.sh test|stage|package` (stage copies into `leste-overlay/usr/local/lib/n9shell`, package writes `out/n9-shell-0.2.0.tar.gz`). `ARCHITECTURE.md` records the X11/GTK3 vs Wayland/GTK4 reasoning and the brief-to-N9 mapping.
- The legacy shell (`usr/local/bin/n9-shell`) still runs the UI; Phases 2-5 migrate it onto the services module by module. Nothing of this is deployed or tested on the phone yet.
- Watchdog safeguards prepared (not deployed): `n9-watchdog` service (userspace feeder, left armed on kill so a hung shutdown resets in 30 s), `etc/sysctl.d/90-n9-hung.conf`; kernels rebuilt with DETECT_HUNG_TASK + panic (`out/builds/20261219-camera2*`).

## n9-shell phases 2-5 (host-only, phone offline)
- Phase 2: `ui/statusbar.py`, `ui/navbar.py` (DOCK windows + struts), event-driven; rendered offscreen OK.
- Phase 3: `ui/launcher.py` (Gio.AppInfo list, search, 4-app dock).
- Phase 4: `ui/shade.py` (tiles, debounced brightness/volume, notification cards, tap to dismiss), `ui/gestures.py`.
- Phase 5: `ui/lock.py` (scrypt-hashed PIN, 0600 file, 5 tries then 30 s lockout), `ui/switcher.py` (cards, swipe/✕ close, Close all), `app.py` wiring, packaged as `out/n9-shell-0.2.0.tar.gz`.
- 11 unit tests pass (`n9-shell/build.sh test`). NOT yet run on the phone: the legacy `usr/local/bin/n9-shell` is still what runs there; switching to `python3 -m n9shell.app` needs on-device testing (idle RAM target <150 MB).
- Kernels with hung-task/softlockup panic saved: out/builds/20261219-camera2 (lanes <1 3>) and -camera2-lanes31 (<3 1>); RAM-boot untested.
- tools/phone-return.sh: 'check' (read-only: wedged modules, D-state, dmesg) then 'safeguards' (deploys n9-watchdog + hung-task sysctl). Untested until the phone is back.

## Phone back (after battery disconnect, case opened for power button)
- MeeGo came up in Storage mode (0421:0518), then SDK mode (0421:0519) on the same cable. Host reached it by adding 192.168.2.14/24 through NetworkManager (`nmcli con mod ... +ipv4.addresses`), no sudo. MeeGo needs `-o HostKeyAlgorithms=+ssh-rsa`; reboot is `devel-su -c /sbin/reboot`.
- Started `tools/ram-boot.sh` (watcher) first, then rebooted MeeGo -> NOLO -> RAM-boot of out/builds/20261219-rotate (known-good). Leste up in ~1 min. Leste image intact (4095 MiB).
- `phone-return.sh check`: no wedged modules, no D-state tasks. Wi-Fi associated on cold boot; shell auto-started after reboot; real scanout shows the home screen, battery 76% charging.
- Watchdog finding: `dsme` already holds /dev/watchdog0 (OMAP) and /dev/watchdog1 (TWL4030), so my n9-watchdog could not open it ("crashed"). Removed it from the phone and runlevel. The repo copies (`n9-watchdog`, its init script) stay unused. hung-task sysctl does not exist on the rotate kernel; it needs the camera2 kernels.
- n9-wifi-watch now runs DHCP itself if associated without an address (cold boot missed the wpa_cli CONNECTED event). Verified: 10.0.0.63, internet ok.
- Mistake fixed: my first n9-wifi-watch edit lost its trailing `sleep 20`, so the loop spun and cycled wlan0 down/up every ~2 s (Wi-Fi dead, wpa_supplicant gone). Fixed (sleep restored), wpa_supplicant started by hand, Wi-Fi back (10.0.0.63). Lesson: `sh -n` passes a busy loop; read the loop shape before deploying, and never `pkill -f <name>` inside an ssh command string (matches itself).
- Deployed to phone (old copies in /root/*.bak): n9-shell, n9_theme.py, n9_settings.py. Shell starts locked (lock screen on boot); swipe-up unlocks. Stray Onboard window was visible after restart; hid via D-Bus Hide.

## Camera on camera2 kernel (lanes <1 3>)
- camera2 kernel (hung-task/softlockup panic active: hung_task_panic=1, 60 s) needs its own module tree: the image's modules gave "disagrees about version of symbol module_layout" (even cfg80211). Built `out/builds/20261219-camera2/modroot` (make modules_install, config identical for the lanes31 variant) and swapped it into the phone: /lib/modules/6.6.164-dirty.old = camera2-incompatible previous tree (for the rotate kernel), .rotate = copy of the same. To boot `rotate` again: swap those directories back and depmod.
- Pipeline works with the stock omap3-isp + ccs modules. STREAMON needs the video width 3568 (CCDC output is 16-px aligned). Frames never arrive: "CCDC stop timeout", no CSI2 interrupts. Same as before => lane order or CSIPHY still wrong. Scripts: tools/n9-cam-test.sh, tools/n9-cam-grab.py. No hang this time.
- Next: RAM-boot camera2-lanes31 (<3 1>), same test.

## Cheip shell (Rust/Slint) on the N9, and the sound card fix
- Earlier note "Cheip's shell is not portable to the SGX530" was wrong. Its `desktop` feature (winit + FemtoVG, GLES2) runs as an X11 window, and its Wayland compositor is protocol-only (the shell draws the windows, shared memory buffers work). `cheip-n9/` is a modified copy, GPL-3 (see N9-CHANGES.md).
- Cross build: `~/.cache/n9work/cheipbuild/{Containerfile,build.sh}` (Debian trixie, armhf, Cortex-A8). 480x854 at scale 1.3333 = 360x640 points, exactly the size the UI is designed for.
- Bridges in leste-overlay: `usr/local/lib/cheip/bin/{nmcli,doas,amixer}`, `usr/libexec/cheip/cheip-helper` (sudoers: only this file), `usr/bin/cheip-web` (upstream's WebKitGTK engine), `usr/local/bin/cheip-session-n9` (falls back to n9-session after 3 quick crashes).
- Sound: "Missing dma channel for stream: 1" -> no sound card at all. Cause: 32 sDMA channels exhausted, 18 held by four empty McSPI controllers. Fix: mcspi1-4 disabled in omap3-n9.dts; `etc/local.d/05-n9-sound.start` unbinds them on older kernels. Verified: card registered, PipeWire plays to the speaker sink. Boot image with the fixed DTB: out/builds/20261219-daily (not booted yet).
- Screen off through backlight `bl_power=4` leaves the touch controller awake (inhibited=0), unlike mce blanking: basis for double tap to wake.
- Camera lane sweep stopped after c2d13p000 and c2d31p000: no CSI2 activity in any of the 4 variants tried.

## 2026-12-19 (late): Cheip's frame rate, the frozen screen, always-on display

- **Tool:** `tools/glprof/` (LD_PRELOAD frame profiler, live draw knock-out, shader swap). Enable for a boot through `/run/cheip-debug.env`. Slint's own FPS log was misleading; the shell draws through GLX, not EGL.
- **Cause of 1-2 fps:** femtovg's fragment shader does two highp matrix products, a discard and biased texture reads per pixel: 125 ms for one full-screen rectangle on the SGX530. A trivial shader gave 21 fps for the same UI.
- **Fix:** patched femtovg (see `cheip-n9/N9-CHANGES.md`); all 384 shader variants pass glslangValidator. Window after 8-11 s (was 19-23). Real gestures on a live screen: home 6.4, pages 6.5, shade 6.9, settings 8.1, scroll 12.7 fps (before: 1-2).
- **Still to do for smoothness:** about 30-75 ms per frame is spent in the draw phase (CPU and GPU waits not separated yet); overdraw; FBO switches on page turns (12 a frame).
- **Frozen panel:** with 400 ms+ GPU frames, X logged `PVR2DQueryBlitsComplete ... Blit not complete`, then stopped updating the scanout; restarting the shell does not help. Do NOT kill Xorg: dsme runs it with `dsmetool -r` (reset on exit). Rebooted; no such error since.
- **Cold boot verified** with `out/builds/20261219-daily` (watcher started before `reboot`, no taps): Cheip auto-starts, sound card registers, Wi-Fi gets an address.
- **Always-on display:** works; one frame a minute, brightness 204 -> 30 -> 204, double tap wakes. Battery cost NOT measured (phone on the charger). No pocket detection: APDS990x driver is not built or described in the DT.
- Backlight files stayed root-only after a cold boot (`06-cheip.start` did not take effect); now set by `91-n9-backlight.rules`. The rule was tested by a trigger, not yet by a reboot.

### Second pass on speed (r3)

- `/etc/local.d/*.start` never ran at boot: this image has no OpenRC `local` service. New `etc/boot.d/60-n9-local` runs them from rc.local's hook (run by hand, not yet seen across a reboot). This also explains the root-only backlight.
- CPU governor was `ondemand` and fell to 300 MHz between frames. `cheip-helper ui on|off` now switches performance/ondemand with the screen. 1 GHz is not offered by this kernel (OPP not enabled for the chip's bin); not forced.
- Wallpaper was 720x1280 minified every frame: now pre-scaled. Gestures (fps, r2 -> r3): home 6.4 -> 8.8, pages 6.5 -> 9.0, shade 6.9 -> 11.5, unshade 9.0 -> 15.4. Forced steady redraw: home 80 -> 68 ms, Clock app 46 ms. Present path alone: es2gears full screen 58 fps.
- Next: ~35-40 ms a frame is spent even with no GL draws (CPU); page turns use 11 FBO switches a frame; opening Settings has a 160 ms draw phase.
- **Frozen panel, reproduced:** another full-screen GL window opening and closing (es2gears) leaves X drawing into a buffer the CRTC no longer scans out. Cure without reboot: `xrandr --output DSI-1 --off; --auto`, now done by `cheip-session-n9` before each shell start. Root cause in the omap X driver not fixed.
- Do not leave forced-redraw tests running: the battery passed 45 C and n9-charged paused charging (resumes at 42 C).

### Third pass: r4-r6, always-on toggle (2026-12-19, late evening)

- **Always-on display toggle** was only in a generic list that is never shown. Now in Settings > Display & touch. Checked on the phone: shown, switches, saved in `data.json`. Not checked: that "off" leaves the screen fully dark (test was interrupted).
- **Why page turns redrew everything:** every home icon bound `pressed` to the shared press index, so each touch marked all of them dirty and ran a 420 ms animation from 1 to 1. Also `visible:` bound to a moving `x`/`y` dirties a cached layer at every step. Both now go through `changed` callbacks. Hero widget, widgets, dock, status bar, quick settings and settings pages are cached and only moved.
- fps r3 -> r4: home 8.8 -> 12.6, pages 9.0 -> 13.8 (about 20 while moving), settings 5.2 -> 9.8; shade fell 11.5 -> 6.1, fix is in r5. r6, one run: home 16.8, pages 17.3, shade 11.6, unshade 15.9, scroll 10.1, opening Settings 5.6 (r4 gave 9.8; cause not looked at).
- `n9-touchwake` read every touch while the screen was lit (6 % CPU in swipes); now idle then.
- r6 hides what the N9 lacks: Phone, Messages, Android pages, Cheip system update, five quick tiles. Flashlight tile allowed by `92-n9-torch.rules`.
- Browser checked: keyboard, address, page (example.org) work; WebKit draws on the CPU ("Unable to create a GL context").
- rustc needs about 9 GB for the shell crate; earlyoom killed it twice. Use `J=3 --config profile.release.package.cheip-shell.codegen-units=40`.
- `dpkg` had lost the file lists of 34 packages (w-z; already so in the release image as far as seen). Rebuilt with `tools/repair-dpkg-lists.sh`, zlib1g by hand; `dpkg --audit` is clean.
- **Seen once:** "Address Hole seen by MPU at address 40736cb8", a shell process died with a bus error, phone at 44 C under load. Only case in all logs. Watch for it.

## Single-OS plan (nothing flashed or erased so far)

Goal from the owner: Cheip as the only system, one partition. Order chosen so that every step can be undone until the last:

1. Backup on this computer: `tools/backup-phone.sh` -> `backup/emmc-20261219/` (partition table, MeeGo root, home, MyDocs files). `mtd4` has unreadable blocks and is never written by us.
2. RAM-boot `out/builds/20261219-rescue` and `-solo` (new `configs/initramfs-init`: partition labelled `cheip`, else today's image file; rescue shell on USB; stops in rescue after 4 starts that never reach the desktop, `n9-rescue` asks for it).
3. Flash ONLY the kernel partition with `-solo`. MeeGo's files stay. Proves starting without a computer; undo by flashing the old kernel back (`backup/mtd-20261218/mtd2`).
4. `tools/install-solo.sh install ... ERASE-MEEGO` from the rescue kernel. No way back to MeeGo except from the backups.

- The old initramfs used a busybox without `telnetd`: its fallback shell could never have opened. Now Debian's busybox-static.
- Runlevel is always 2 (no charger-only mode), so plugging in a charger should start the system. To be proven at step 3.

- Steps 1 and 2 done: backups complete (MeeGo root image passes e2fsck), rescue shell reached over USB, installer rehearsed into the phone's RAM disk, `-solo` started Cheip with Wi-Fi, sound, backlight and torch rights, and cleared `boot-tries`.
- Android (Waydroid) asked for by the owner: `tools/build-android-kernel.sh` builds a kernel with binder, PSI and veth (`-n9a`, own modules). Doubtful on this phone: no open SGX driver for the container, so Android would draw on one 800 MHz core. Try after the single-partition move (space). No flashing without the owner's yes.

## 2026-12-20: Android-ready kernel passed; permanent flash REFUSED by the bootloader

- `out/builds/20261219-android` (6.6.164-n9a-dirty, binder/PSI/veth) RAM-booted and passed `kcheck.sh a`. Wi-Fi drops once about 60 s after joining at nearly every start, on every kernel (12 starts in the logs), so not a regression. Cause unknown.
- `tools/nolo-catch.sh`: catches the bootloader's ~1 s USB window reliably; replaces `ram-boot.sh`, which missed it twice.
- Owner approved flashing the kernel area only. One attempt: `nolo-catch.sh 120 -m kernel:.../zImage-dtb -f -r`. Image sent, then `NOLO_FLASH_IMAGE` failed at once with "Flashing failed" (not a timeout) and no text in NOLO's error log.
- Nothing was written: mtd2 md5 `bc59e6a5...` from MeeGo and from Cheip = `backup/mtd-20261218/mtd2.raw.gz`. MeeGo still starts.
- Cause not proven. The documented N9 command uses Nokia's `flasher` with the stock firmware file (`-a firmware.bin -k zImage --flash-only=kernel -f -R`); no source found of 0xFFFF flashing an N9 kernel. Upstream 0xFFFF has no later fix in `nolo.c`.
- mtd2 from Cheip: 16 MB, writable, 4096-byte pages, 256 KB blocks, 0 bad blocks. Header: "NOLO!img", 02 at offset 8, little-endian kernel length at 16 (0x2a6a80 for stock), kernel at 0x1000. `mtd-utils` not installed on the phone.
- Waiting for the owner: write mtd2 from Cheip (different method from the one approved), or Nokia's flasher. Phone is running the same kernel from RAM meanwhile.

### Solved: kernel permanently flashed with Nokia's own method

- Why NOLO refused: on the N9 the bootloader does not write the kernel. Nokia's flasher loads an "APE algorithm" (a small flashing system) from the stock firmware, then writes through that. 0xFFFF skips this step.
- Flasher 3.12.1 amd64 from archives.catnet.dk (sha256 c1b613952a..., same as Arch's AUR package). Firmware `DFL61_HARMATTAN_40.2012.21-3_PR_LEGACY_001-OEM1-958_ARM.bin` from archive.org item NokiaN9-059j203Rm-696NdtCentralEuropeBlack16gb (md5 53fcefc0...). Both in `~/.cache/n9work/` (`nokflasher/`, `fw/`).
- `tools/fiasco-extract.py main.bin ape-algo OUT` takes out only the flashing part; `tools/nokia-flasher.sh` runs the flasher sandboxed with only that and the kernel, so stock bootloader/rootfs images cannot be written. Start it first (it waits), then restart the phone:
  `tools/nokia-flasher.sh out/builds/20261219-android/zImage-dtb -a ape-algo -k kernel --flash-only=kernel -f -R -v` -> Success.
- Back to MeeGo's kernel: same command with `backup/meego-kernel-mtd2.bin` (not tried).
- Checked: kernel read back from mtd2 = built file (sha256 1795e088...). Phone starts Cheip alone (SSH about 2 min after restart). kcheck ok.
- mtd0 and mtd3 unchanged. mtd1 (config): 4 empty pages filled (kernel-ver and sw-release-ver blanked, 2 sec-info-cfg entries); mtd5 (moslo): 7 empty blocks got UBI headers. No existing page changed. Copies: `backup/mtd-20261220-postflash/`.

## 2026-12-20: MeeGo erased, Cheip is the only system (owner approved)

- `n9-rescue` from the flashed kernel works (telnet on USB). It left the image and MyDocs mounted; fixed in `configs/initramfs-init` (the flashed kernel still has the old code; it no longer matters with one partition).
- The CPU runs slowly in rescue (no cpufreq driver there). Loading `cpufreq-dt` from the installed system and setting `performance` gives 800 MHz.
- System image copied while not mounted read-write, sha256 equal on phone and computer. `install-solo.sh image|check|install`: about 14 min, read-back equal, then the partition table.
- Now: `/dev/mmcblk1p1`, ext4, label `cheip`, 15 GB, 12 GB free; grown by itself on the first start. kcheck: all 21 ok. SSH about 2 min after a restart.
- Owner did not want the MyDocs files back. Home folder has Music, Pictures, Videos, Documents, Downloads; `user-dirs.dirs` points to them.
- Backups (this computer only, not in git): `backup/emmc-20261219/` (MeeGo, MyDocs), `backup/emmc-20261220/` (Cheip system as of today, old Phosh image).
- Next: start by charger without a computer; AOD "off"; opening Settings and scrolling speed; update button; Android trial.

## 2026-12-20: Wi-Fi joins, Store with many more apps (r7)

Wi-Fi (owner: leave as is while it works):
- Power saving was on while joining; icd2 drove wpa_supplicant as well; the radio ran on a generic calibration file.
- Now: power saving off from the udev rule on; `n9-wifi` starts wpa_supplicant itself; icd2 out of the default runlevel (undo: `rc-update add icd2 default`); `n9-wifi-cal` (run once by hand per phone) takes the factory calibration from mtd1, read-only.
- Result: downloads 2.2-3.5 MB/s, rejoins 6 of 6, usually under 4 s.
- Still open: the first joins after a restart fail a few times, online about 1.5 min after the start. Cause unknown. Long-term stability not tested.
- `hci_nokia` blacklisted: Bluetooth did not start anyway (firmware missing). Undo by deleting `/etc/modprobe.d/n9-no-bt.conf`.

Store (r7, `out/builds/20261220-cheip-r7`, sha256 ff34a008...; r6 is the fallback):
- `tools/build-store-catalog.py` makes the list from Debian trixie armhf metadata: 1678 apps, 79 shown when browsing, the rest by searching. Output goes to `/usr/share/cheip/` (`linux-apps.json`, `linux-apps.list`, `app-icons/`).
- The root helper installs only packages in `linux-apps.list`, never with removals, and refuses a removal that takes system parts along.
- Checked: list, icons, app page; helper refuses an unlisted package and a bad argument; Calculator installed by tapping Install.
- That install took 75 s: about 7 s download, 22 s unpacking, 22 s `hildon-update-category-database` (old Leste menu, probably not needed by Cheip), 17 s `ldconfig`.
- Not checked yet: opening and removing Calculator, typing in search, any of the other picks. The size shown leaves out the packages an app needs.

CPU: speed-bin bit 9 = 0 (sold as 800 MHz), but the 1 GHz fuse (OPP1G, 0xaac9b1) is filled in. To try from RAM first; not done.

## 2026-12-20: Speed: page flips, fixed X driver, fewer redraws (r8-r10)

Where an 80 ms frame went: finger events handled twice (about 20 ms), drawing 13 ms, then about 50 ms waiting: the shell's window had an alpha channel, so X copied each frame twice instead of flipping.
- Shell: patched `i-slint-backend-winit` (one move per frame, no second pass as mouse, no alpha on the N9); Thumb-2, `-Os`, non-PIC build (70 -> 52 MB).
- X driver: `patches/xf86-video-omap/` (README there). Without it a flipping shell freezes the picture as soon as something else draws. Installed, package on hold, originals kept as `*.orig`.
- First driver build was linked with `-z now`: X refused it ("undefined symbol: exaDriverAlloc") and the phone was not reachable, because Leste's `xorg` script waits for ever and sshd started after it. Battery had to be taken out. Since then:
  - `etc/conf.d/ssh`: sshd before xorg (login 64 s after power-on instead of minutes);
  - `n9-xdrv-trial`: no picture within 2 min -> old driver back and restart by sysrq. The put-back on the next start is proven (it happened); the 2-minute restart is not tested yet.
- `n9-rotate` / session: starting the session while the phone lay sideways left touch turned against the picture.
- Apps were told to draw with OpenGL, which is LLVM on the CPU here: GNOME Calculator first picture 30.5 s -> 7.3 s with GTK's cairo renderer.

Average fps while moving, same scripted gestures (r7 and r8 rows: on battery; the others on USB power):

| | pages | shade | Settings scroll |
|---|---|---|---|
| r7, old driver | 14.3 | 10.0 | 10.2 |
| r8, old driver | 20.0 | 18.8 | 17.0 |
| r8, new driver | 28.1-28.8 | 26.6-27.5 | 20.1-22.2 |
| r9, new driver | 32.8 | 28.0 | 21.1 |
| r10, new driver | 32.9 | 28.1 | 26.9 |

Opening Settings: the icon size depended on the space above the keyboard, which depends on the open app, so all 43 icon pictures were drawn again (same size) at each opening: one 157 ms frame. `icon-now` in `screens.slint` passes the size on only when it changes: 47 ms. The first opening still takes about 0.6 s to build the page; after that Settings stays built until another app opens (reopening not measured).

r11 (installed, sha256 339e6c30...): with moves merged into one per frame, the home gesture measured a flick as slow and opened the recent apps at every speed (r8-r10). The first step now counts whole, and so does the mean speed of the swipe. Owner tried it by hand: works.

Other notes:
- Another agent on the same computer RAM-booted a 6.6.166 CI kernel on this phone at 11:54. The flashed kernel (6.6.164-n9a) was not touched (hash checked). One agent at a time.
- A cable under the screen tore when the phone was opened. Display and touch work; probably the light/proximity sensor flex, not confirmed.

Battery, found on the way, open:
- The phone switched itself off at 04:32 because it was empty: 53 % at 03:06, then 85 min, mostly with the screen off.
- The gauge reads too high while charging (57 % shown, 31 % by its own estimate right after a restart). The 200 mOhm it assumes looks too low.
- Screen off, USB plugged: the CPU is 88 % idle but stays in C1; deeper states are hardly used.

Also open: the on-screen keyboard covers GNOME Calculator's keys.

**Not charging after a replug (12-20 13:37), fixed.** After 33 min on battery the phone drained at 380 mA with USB plugged. VBUS 5.1 V, bq24156 "ready", but CD high (register 5 bit 3) although the BCC watchdog was kicked. The TWL5031 BCC had lost SW_USBCHRG_EN (CTRL2, 0x4a/0xab read 0x01); so far only the boot had set it. `n9-charged` now sets 0x0b when USB is present, as Nokia's twl5031-bcc driver does. Tested by clearing the register with the cable in; a real unplug and replug is still to be tried.

## 2026-12-21/22: Alpine is the only system (logged after the fact)

Done by another agent on 12-20/21, not logged then (its transcript is under `~/.config/orca/agy-sessions/`):
- `/dev/mmcblk1p1` (label `cheip`) now holds Alpine edge armv7 (musl), not Leste. Same flashed kernel 6.6.164-n9a. OpenRC, `/etc/local.d/*.start` for start-up (zram, usb0, Wi-Fi, shell).
- Shell on direct KMS, no X: `/usr/bin/cheip-shell` (musl, `linuxkms-software`) and `/opt/sgx-cheip/cheip-shell-glibc` (glibc runtime with the SGX530 user-space taken from the Leste image, `linuxkms-femtovg`). GPU is the default since 12-21 02:46 UTC; the phone was never restarted with it until 12-22.
- Both were built from upstream + volume slider (`Pathansan/cheip-os` branch `port/nokia-n9`), WITHOUT the N9 shell changes (double tap wake, hidden Phone/Android, Store catalog...). Helper and shims came from `leste-overlay` (its Store part calls apt).
- Build scripts now in `tools/build-shell-{glibc,musl}.sh`, `tools/extract-sgx-um.sh`. The Alpine image was only in `/tmp` of this computer and is gone: the phone holds the only copy until `tools/backup-alpine.sh` has run.

### 12-22 night: the phone does not stay on
- This computer was off from 12-20 21:53 to 12-22 23:18; the phone ran flat meanwhile.
- 23:20 and 23:25: started from ROM by USB power, USB network for 16 s and 25 s, then off (no ROM restart, so not a panic or watchdog). Nothing since. Most likely the empty battery browning out under the start-up load. Not proven.
- Found in the start script: boot-tries was removed 5 s after each shell start, whatever happened next, so the initramfs rescue after 4 failed starts could never trigger. Fixed in `alpine-overlay/etc/local.d/90-cheip-shell.start` (cleared after 30 s of a live shell; log rotated at 1 MB; CHEIP_N9=1).

### r12 (built, not on the phone yet)
- Branch `port/nokia-n9-r12` (worktree `~/.cache/cheip-n9-r12`): the N9 changes merged onto the Alpine branch (all merged cleanly); rotation stays the shell's own on KMS (the X11 n9-rotate path only with DISPLAY). Binaries: glibc sha256 62525e4e..., musl 44dc5488... (`~/.cache/n9work/r12-deploy/`).
- Store catalog for Alpine: `tools/build-store-catalog-alpine.py` (AppStream from appstream.alpinelinux.org + APKINDEX): 566 armv7 apps, 45 shown when browsing (incl. Pipeline for YouTube, mpv + yt-dlp, Celluloid, Epiphany, NetSurf).
- Helper Store section with apk: `alpine-overlay/usr/libexec/cheip/helper-linux-apk.sh` (replaces the apt one).

## 2026-12-24: smooth drawing, video, Bluetooth, start in half a minute (shell r15)

Drawing (measured on the phone, home page drag / shade opening): r12 26 / 14 fps, r14 at 1 GHz 32 / 17, r15 45 / 30.
- The GPU was the limit: 28 ms a frame, 18 of them the wallpaper. A bare copy shader took 9. Cause: GLSL functions in
  femtovg returned plain `vec4` = highp, so each lowp color was widened to floats and packed again. Now 14 ms a frame,
  same picture (68.8 dB between old and new, clock text included).
- `glprof` got switches for this (first draw through a flat / copy / bias / tint program; `GLPROF_SH` had replaced the
  vertex shader too since that one says `precision highp` as well).
- glFinish returns at once on this driver: read a pixel back to time anything.

Video: frames stay I420, the GPU converts them (`shell/src/yuvgl.rs`). 6 -> 22 fps for YouTube 360p30, in step with the
sound; decoding is over half of the CPU, nothing big is left on our side.

CPU: 1 GHz with a matching voltage (`tools/n9-cpuvolt`; a crash within 5 minutes falls back to 800 MHz).

Start: 3 min 40 s -> 26 s, restart 63 s.
- The random pool: `seedrng` as the first line of inittab could do nothing, /dev and /proc were not mounted yet.
- The clock chip takes no new time (no error either): `n9-clock` keeps the distance to the real time.
- A service that needs localmount and provides clock is a circle with fsck: shutdown waited 60 s.

Bluetooth works (classic, not Low Energy): `tools/n9-bt`, a changed `hci_nokia`. Firmware = Nokia's ti1273.bin WITHOUT its
last 10 bytes (command 0xff36, 3.69 Mbaud), as /lib/firmware/nokia/ti1273.bin; not in this repository (Nokia's).
Needed together: stay at 921600, no HCI reset after the firmware, drop the wake line only after 0.5 s of silence, hide the
LE feature bit (its first query fails and ends the setup). Finds and is ready to pair; sound over it not tested yet.

Apps: one GStreamer plugin list for all (`n9-gstcache`, apk commit hook): Pipeline from over 40 s to 5 s.
The helper gained bt, airplane, autotime, devname, netreset, perf, saver.

## 2026-12-24 (later): QA for daily use (shell r24)

- The shell started without HOME at boot: its settings were kept in /tmp, Store apps ran without their own folder. The start
  script sets HOME, USER and the folders now. Everything under "settings lost after a restart" was this.
- A session keyring without a password, our own file picker for the XDG portal (`cheip-portal`), loaded 25 s after start.
- Fonts: Adwaita Sans for all, 39 faces only (surplus ones make every text lookup slower; `n9-fontrules` keeps it so).
- Pipeline: `n9-video --warm` starts beside it; the first video after a restart still takes 40 to 60 s, later ones about 15 s.
- Apps that play sound go on in the background, others are stopped by group and stay open.
- Alarm: lights the screen, right time on it, ends after 10 minutes.
- Vibration: the motor gets full power by the registers of the twl4030 and does not move; most likely the part itself.

### Browsing (same day)
- fontconfig's `58-noto.conf` names about 190 families. Skia (WebKit) decides which family names of a question are weak by
  copying and matching the question once per name: every font lookup cost 190 x 0.35 ms and more. `local.conf` names the
  installed families only: wikipedia.org's front page over 76 s of CPU (never finished) -> 11 s. `n9-fontrules` keeps it so.
- The Web app (Epiphany) compiled its block list for 2 minutes at the first start, and after every update, with no page
  before that; paused by the screen going off it began again. Now `usr/share/n9/adblock.json` (`tools/build-adblock.py`),
  about 1 s. Its key `enable-cookie-banner` works the wrong way round: false loads a second big list.
- Auto-rotate: the lis3lv02d is an input device, not IIO; the shell reads its `position` file. Tested with a file mounted
  over it (`mount --bind`), not yet by turning the phone in the hand.
- `/tmp` is on the disk and was never emptied: `wipe_tmp="YES"` in conf.d/bootmisc.

### Under load (shell r24)
- One core, all at nice 0: a loading page took half the CPU from the interface. UI, Wayland and touch threads run at -8 now,
  apps are started at 0 (the UI thread steps down for the spawn; lowering the child afterwards raced with bwrap's fork).
- `bq2415x` has no `online` and its status flips at 100 %: the full-screen charging animation came over apps and took taps.
  The twl4030-usb `vbus` file is steady.
- `tools/qa/`: scripts that touch, photograph and measure on the phone (they were in /root/qa).

## 2026-12-24 (noon): Wi-Fi would not join, fixed in the driver

- Seen: right password, endless "authentication timed out", network TEMP-DISABLED.
- Pattern: the first start of the station role after the firmware boots, or on another band than last time, is deaf (no
  beacon, no ACK for any retry). The next one works. The router has the same name on 2.4 and 5 GHz; after a miss
  wpa_supplicant tried the other band, so each try was a first one. Restarting the interface (n9-wifi-watch) put it back.
- Fix: `patches/wifi/0001`: wlcore starts the role once for nothing (20 ms on the channel) before every join. Module only,
  no flash: `/lib/modules/$V/updates/wlcore.ko`. Off for a test: `echo -1 > /sys/module/wlcore/parameters/warm_up`.
- Joins with a fresh radio each time or a changed band (`tools/qa/wifi-join.sh`): 28 of 29 with it, 0 of 6 without.
  After a restart online at 29 s, first try. 25 MB in 11 s, 50 pings without loss.
- Not the cause (tested): password, Bluetooth on/off, coexistence off, channels scanned, a pause after the scan, more
  and slower retries. This also was the old "first joins after a restart fail, cause unknown".

## 2026-12-24 (afternoon): standby battery, touches lost between apps (shell r26)

- Standby with Wi-Fi took 240 mA, 85 of them the radio. wlcore sets the beacon filter before the join, and the join clears
  it in the firmware: every beacon (10/s) woke the chip and the CPU, so power save saved nothing. `patches/wifi/0002` sets
  it again when power save goes on. Now about 160 mA, the same as with Wi-Fi off (medians, charger paused, cable in).
- Power save only with the screen off (`n9-wifi-ps`; the helper's `ui on|off` keeps `/run/cheip-screen-off`, which the shell
  also reads to poll less). Three drops in half an hour pause it for two hours. Roaming between the two bands: 3 of 3 with
  it on, 2 of 3 with it off; a miss mends itself in a few seconds.
- What is left (~155 mA): Bluetooth 5-10, shell ~0; the core, per and dss power domains never leave ON (display controller
  running for the clock; the USB cable was in, probably part of it). Not looked into further.
- Shell: leaving an app by a home swipe kept its touch grab, so the next app got no touches. Menus were drawn off by their
  shadow. Widget rows open their own app. A dead app's helper process no longer keeps it "open".
- Browser: a new address waited for the page still loading (30 s on theguardian.com); that page's process is ended now (7 s).
- Video helper: the user's request goes before the practice video, YouTube's player script stays loaded in one Node process,
  started 75 s after boot (`95-n9-video.start`).
- Measuring drain: stop `n9-charged`, `kill -STOP` the Wi-Fi watcher, use medians (the gauge jumps to 500 mA now and then).

## 2026-12-24 (evening): the rear camera in the Camera app, slow apps, Wi-Fi on 5 GHz (shell r27)

- Camera: `tools/n9-cam` (one C program, static; `tools/build-n9-cam.sh`) wires the ISP up and runs exposure, white balance
  and focus on the frames; the shell (`camera_n9.rs`) starts it through `/usr/local/sbin/n9-camera`, which loads the drivers
  with the first use. Preview 640x480 at 16.7 a second, copy 3 ms, work 36 ms. Photo 3264x2448 saved in 2 to 4 s:
  the helper writes the JPEG itself with libjpeg-turbo (the shell's own encoder took 6-7 s more).
  - The ISP does it all, also at full size (preview engine and resizer up to 4096 on the 3630).
  - Black level: CCDC BLCLAMP with flag 0 and dcsubval 64. White balance: coef0 = red, coef3 = blue. Black offset of the
    preview engine to 0 (its default is for another sensor).
  - The buffers are uncached: read them once with NEON into normal memory (before: 4 frames a second).
  - A change of exposure or colour shows 4-5 frames later: measure only after that, or it swings.
  - Full size gets about 2.6x less light than binned with the same settings: the still measures once more.
  - Opening the last photo: `n9-cam show` decodes at a quarter of the size in 0.4 s; the preview pauses meanwhile.
  - Which way up is a guess (90 degrees) until someone looks: `/etc/n9/camera-rotation` (0, 90, 180, 270).
  - No video: x264 ultrafast 7.5 frames a second at 640x480, mpeg4 20 with nothing else running.
  - With the drivers loaded there is a folder /dev/media: the app sandbox put /dev/null over it and no app started. Fixed.
  - Standby after use of the camera: 161 mA, 155 before. cam_pwrdm goes to RET.
- Apps: a window now goes to the app whose process drew it (socket peer, process group). GTK sends the app's name late, and
  a slow app's window went to whatever was tapped last (KeePassXC's icon opened Calendar from then on). An app left before
  its window came up opened never again; now it does.
- Wi-Fi: on 5 GHz the firmware hands on every beacon, whatever is in the filter table (tried with each rule and none): 20
  interrupts a second, 247 mA. On 2.4 GHz 6-8, 155 mA. `n9-wifi-ps` moves to the 2.4 GHz side of the same network when the
  screen goes off (signal over -72 dBm, no Bluetooth device connected, at most every 15 minutes).

## 2026-12-24 (night): the front camera
- Toshiba TCM8500MD, 648x488, fixed focus, on CCP2 (CSIPHY1); wiring from Nokia's board file. `patches/camera/0002`: ccs.ko and
  omap3-isp.ko only, no device tree change, nothing flashed. Same I2C address (0x10) as the rear one: only one may be on.
- What it took: no D-PHY setup for CCP2; the link limit of this sensor in ccs-quirk.c is a float register (2.7 = 0x402ccccd);
  CCP2 mode bit (IO_OUT_SEL) in the receiver; width 648.
- Green or purple pictures after the rear camera had run: colours one pixel off, with every ISP register the same. An ISP reset
  each time it is released cures it (3 of 3 switches wrong without it before, none with it).
- `n9-cam -f`: preview mirrored, photo not (640x480, 0.6 s). A switch takes 0.35 s, was 1.6: the waiting helper sets the other
  sensor's autosuspend delay to 0. 34 starts at random moments plus cancelled ones: longest 0.44 s, no stop timeout.
- `/etc/n9/front-camera` turns it on in the shell; its content is the rotation: 90 (the owner looked: 270 was upside down).
  The rear one's 90 is confirmed too. Held sideways, the front picture turns the other way than the rear one (shell c1a930b).
- After use both sensors are off and cam_pwrdm is in RET. Standby current was not measured again.

## 2026-12-25: standby, where the battery goes
The battery ran flat overnight (3.02 V). Measured with the charger paused or unplugged, screen dark with the dim clock, means:
- Unplugged as it was: 127 mA (about 11.5 h from a new 1450 mAh battery). Cable in: about 155, the cable costs power itself.
- Display output really off (DPMS, cable in): 154 -> 130 mA. Not done: the clock goes, and there is no power key if it fails.
- Bluetooth's driver off its port: 127 -> 117 mA. Its open port (also with Bluetooth "off") sets a CPU wake-up limit of 555 us;
  C5 needs 10 ms. Without it C5 60 % of the time and per in RET 80 times a second.
- core never left ON in any test. Not the reason (alone): USB (it does sleep unplugged) and SHA12. That block never reports idle, also
  without omap_sham; with its clock off (`tools/n9-sha12-test`) it does, but core stays on and the current is the same.
  Not tried: all of that with the display off.
- 100 to 15 % in 4.5 h that night needs about 270 mA. None of this explains it; `n9-battery` now keeps a record.

Done:
- `n9-bt`: takes the driver off when Bluetooth is off, and 45 s into standby with nothing connected; back 2-3 s after waking.
  A paired headset cannot connect by itself while the screen is off.
- `n9-battery` (service): a line every 10 minutes and at every plug or unplug in /var/log/n9-battery.csv, 2 x 256 KB at most;
  switches off at 3.40 V (load added back) or 3.20 V as read, four readings in a row 15 s apart, never with the cable in.
  Tried with made-up values only, never down to a real empty battery.
- The text console's cursor no longer blinks: each blink sent the picture to the panel again (display interrupts 9.5 -> 1 a second).
- `n9-standby-cpu`: ondemand looks 10 times a second in standby, not 50; 50 with sound playing or a Bluetooth device connected (at 10
  the player missed 5-7 buffers in a few seconds, before 0-3). No saving measured for these last two.

Wi-Fi in standby (the likely reason for that night, not proven: no record of the band it was on):
- The router steers devices to 5 GHz. It leaves the first knocks on 2.4 GHz unanswered (authentication timed out), and a phone that got
  in went back to 5 GHz 20 s later. `n9-wifi-ps` then waited 15 minutes before the next try. 22 Wi-Fi interrupts a second on 5 GHz, 7 on
  2.4; about 90 mA more (2026-12-24).
- Now: `disable_btm 1` in wpa_supplicant (n9-wifi-up, n9-wifi-ps), up to three knocks a try, next try after 3 minutes, after 15 when three
  tries in a row did not last or there is no 2.4 GHz side. `n9-wifi-watch` runs it every 20 s, as before.
- `n9-wifi-event`: disconnects within 30 s of such a try are no drops. Three of them in half an hour would have turned the radio's power
  save off for two hours.

## 2026-12-26: the always-on clock without the display engine
**Taken back the same night after four kernel panics, back in the same day with the cause fixed.** The panics: external abort in
PollForValueKM < SGXResetInvalDC < SGXReset, 150 to 460 s after each start, when the GPU was powered up to draw the next minute.
- Cause: after a start CM_CLKSEL_SGX reads 4 (192 MHz from DPLL4), while the clock framework believes sgx_fck runs from core_d2 (5, DPLL3).
  Nothing asks for DPLL4 on the GPU's behalf; dss kept it running by accident. With dss off it stops and the GPU's registers do not
  answer. Who writes the 4 is not known: it is there before the shell and the first GPU job.
- Shown with `tools/qa/gpuwake.c` (powers the GPU off and on in a loop) while the display engine was off: source 4 crashed in 3 of 4 runs
  of 60 to 180 wakes; source 5 took 141, 130 and 1000 power cycles without a fault.
- Fixed twice over: `n9_aod` sets the source to 5 when it is loaded (before the GPU is used) and does not park with any other; the shell
  has the output back on before the GPU starts to draw, not only before the frame is shown.
- Then 41 minutes of untouched standby after a fresh restart: 43 rests, no fault, no fallback. 12 of 12 double taps afterwards.
- The first tests missed it: the shell was paused in the link test, and the wake test never rested for long.

The AMOLED panel has its own memory and refreshes itself, but dss stayed on all the time to show a clock that changes once a minute.
- `tools/n9-aod` (kernel module, nothing flashed): with `park` set, switching the output off (DPMS) leaves the panel lit with its last
  picture; dss goes to RET. `idle` adds the panel's own idle mode (8 colours). Supplies and the touch controller are not touched.
- The shell (cheip-os 'the panel holds the always-on clock') switches the output off 0.4 s after each standby frame and on before the next
  one or the wake-up (about 25 ms). It checks `held`; if the panel did not keep the picture the output goes back on and stays on.
  The clock is now white at 8 % instead of grey at 12 %: in idle mode a grey is either white or gone.
- Loaded by 90-cheip-shell.start. Off: `touch /etc/n9/no-panel-rest` and restart, or `echo N` into the module's `park`.

Measured, standby, cable in, charger paused, means:
- Real shell, on and off in turn, 4 minutes each: 170 -> 150 mA (medians 165 -> 141). dss 0 -> 48 RET a second. C5 78 % and interrupts
  the same, core still always ON. Not measured unplugged.
- Shell paused, 56 readings each: output on 167, parked 162, parked + idle mode 149 (medians 164, 149, 136). Fewer rows scanned or a lower
  brightness on top: nothing measurable, left out.

What it took:
- The link must go off through the ultra low power state. When the wires just dropped, 2 to 9 % of the returns left the panel garbling
  everything at full speed while low power commands still worked; starting the link again or a Mark-1 by hand afterwards did not
  cure it, only a panel reset did. With the lanes put to sleep first and woken by hand (Mark-1, as omapdss did up to 4.x):
  650 returns, no error. The module still checks the link at full speed each time and resets the panel if it fails.
- omapdrm's DSI reads return 0 when they work; mipi_dsi_dcs_get_power_mode() takes that for a failure.
- `ignore_loglevel` from the boot loader put every kernel message on the hidden text console, up to 25 ms a line. Off once the shell starts.

Checked: 23 double taps (injected into the touchscreen device) at random moments of the rest, all woke it; shell killed while parked;
a restart. Not checked by eye: how the clock looks on the panel in idle mode.
