# X driver fix for the N9's command-mode panel

Source: https://github.com/maemo-leste/xf86-video-omap (0.8.1, commit fb594bae3f14be8143daa059247083b43557658d).

After a page flip the driver kept the old buffer as its "scanout" buffer, so whatever was drawn
later was never sent to the N9's panel (it only updates when told to): frozen picture.
`0001-n9-scanout-after-flip.patch` follows the flip. With it the shell can flip pages instead of
copying each frame twice.

Build: `build.sh` runs inside a Debian armhf cross container with the patched source in `/src` and,
in `/x`, `pk/x.deb` (Leste's xserver-xorg-dev), `pk/sgx.deb` (the SGX DDK -dev package) and `pl/`
(`libsrv_um`, `libpvr2d`). Link with `-z lazy`: the driver uses functions of `libexa`, which X loads
later; with `-z now` X cannot load it and quits.

Install on the phone: keep `omap_drv.so.orig` and `omap_pvr_drv.so.orig` beside the modules, copy the
new ones in, `echo new > /var/lib/n9-xdrv-trial`, restart. If there is no picture within 2 minutes
`n9-xdrv-trial` puts the old ones back and restarts. When all is well: `rm /var/lib/n9-xdrv-trial`.
`apt-mark hold xserver-xorg-video-omap` keeps a Leste update from replacing it.
