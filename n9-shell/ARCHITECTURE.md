# n9-shell architecture

Target: Nokia N9, 480x854, 1 GB RAM, Leste (Devuan), X11 + openbox, PowerVR SGX530 (GLES2 via pvr).

## Why X11 + GTK3 and not Wayland + GTK4
The SGX530 EGL lacks `EGL_EXT_image_dma_buf_import`; wlroots 0.18 / phoc refuse to start without it
(tested, see DEV_LOG.md). X11 is the stack where the GPU works. GTK4's GL renderer needs the same
extension on Wayland and is too heavy for an 800 MHz Cortex-A8. GTK3 + Python gives a ~46 MB shell.

## Layout
- `n9shell/services/` event-driven backends (no timers): `power` (UPower D-Bus, else kernel uevents),
  `network` (rtnetlink), `audio` (`pactl subscribe`), `backlight` (sysfs), `notifications` (Gio D-Bus server).
- `n9shell/ui/` windows (status bar, nav bar, launcher, quick settings, switcher, lock). Phase 2+ moves
  these out of the legacy `usr/local/bin/n9-shell` one at a time.
- `tests/` unit tests (private D-Bus session) and offscreen renders.
- `build.sh` `test | stage | package` (stage copies into `leste-overlay/`, package writes `out/n9-shell-<ver>.tar.gz`).

## Mapping from the generic brief
| Brief | Here |
|---|---|
| layer-shell windows | `_NET_WM_WINDOW_TYPE_DOCK` + `_NET_WM_STRUT_PARTIAL` (openbox) |
| NetworkManager | wpa_supplicant + rtnetlink (the Wi-Fi watchdog depends on wpa_cli) |
| PipeWire | PulseAudio |
| BlueZ | planned; off until `nokia/ti1273.bin` firmware exists |
| Wayland text-input | Onboard over its D-Bus API |
| < 150 MB RAM | 46 MB today |

## Phases
1. Structure, build, services (done: services + tests + packaging).
2. Status bar and nav bar on the services (replace polling in the legacy shell).
3. Launcher + dock (`.desktop` parser, search field).
4. Quick settings + notification list + gestures.
5. Lock screen with PIN, task switcher, packaging into the image.
