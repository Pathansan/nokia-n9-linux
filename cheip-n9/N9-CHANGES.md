# Cheip shell on the Nokia N9

This folder is a modified copy of the shell of [Cheip OS](https://github.com/cheipstudio-cmyk/cheip-os)
(commit in `UPSTREAM-COMMIT`), GPL-3.0-or-later, see `LICENSE`. Changed files, December 2026:

- `shell/src/keys.rs`: only the touchscreen counts as activity; double tap wakes a dark screen (the N9's power key may be dead).
- `shell/src/ctl_rotate.rs`: auto-rotate is handed to the N9's `n9-rotate` service.
- `shell/src/linux_apps.rs`, `ctl_store.rs`: the Store lists Debian/Leste packages.

The shell is built with upstream's `desktop` feature: an X11 window drawn with OpenGL ES 2 on the SGX530.
`nmcli`, `doas`, `amixer` and `cheip-helper` are small replacements in `leste-overlay/`, on top of
wpa_supplicant, sudo and PipeWire.

- `shell/vendor/femtovg-0.28.0` (MIT/Apache-2.0, patched): one small GL program per kind of draw, built on first use; transforms per vertex; clips done by glScissor where they fall on whole pixels. Same picture, made for the SGX530.
- `shell/ui/standby.slint`, `system.rs::set_standby_light`, `controller.rs::standby_clock`: always-on display (Settings > Display & touch, on by default on the N9).
- femtovg: draws that cover their pixels whole no longer blend. `style.rs::fitted` / `Wallpaper` in `screens.slint`: the upright wallpaper is pre-scaled to 480x854 with its usual veil in it, so it is one 1:1 pass.
- Redraws (r4-r5): icons write `down` and sliding pages write `visible` only when the value changes; hero widget, widget tiles, dock, status bar, quick settings and settings pages are cached layers while they move; the opening splash needs no rounded clip.
- r6, on the N9 only (`Sys.has-android` false, `ctl_rotate::n9()`): no Phone, Messages, Android pages, system update, USB file-transfer hint, nor tiles without hardware.
- r9: `shell/vendor/i-slint-backend-winit-1.19.1` (patched): finger moves are handled once per frame and not a second time as mouse moves; on the N9 the window has no alpha channel, so X can flip pages. `controller.rs::update_rows`: opening an app changes one icon, not the whole icon list. `ctl_wl.rs`: apps are not told to draw with OpenGL, which they have only in software here. `screens.slint`: no veil over a black wallpaper.
