set -e
apt-get -qq update >/dev/null 2>&1 || true
apt-get -qq install -y --no-install-recommends libpixman-1-dev:armhf libxfont-dev:armhf libdrm-dev:armhf libudev-dev:armhf libpciaccess-dev:armhf mesa-common-dev:armhf libxkbfile-dev:armhf libgl-dev:armhf >/tmp/apt.log 2>&1 || tail -5 /tmp/apt.log
dpkg-deb -x /x/pk/x.deb /; dpkg-deb -x /x/pk/sgx.deb /
find / -name "sgx*.pc" 2>/dev/null | grep -v proc; P=$(find / -name "sgx-ddk-um.pc" 2>/dev/null | head -1); cat $P
cd /src/src; export PKG_CONFIG_PATH=/usr/lib/pkgconfig PKG_CONFIG_LIBDIR=/usr/lib/arm-linux-gnueabihf/pkgconfig:/usr/share/pkgconfig:/usr/lib/pkgconfig
C="$(pkg-config --cflags xorg-server xproto libdrm libdrm_omap xf86driproto fontsproto 2>/tmp/pc.err)" || cat /tmp/pc.err
V='-DPACKAGE_VERSION_MAJOR=0 -DPACKAGE_VERSION_MINOR=8 -DPACKAGE_VERSION_PATCHLEVEL=1 -DPACKAGE_VERSION="0.8.1" -DPACKAGE_NAME="xf86-video-omap" -DPACKAGE_STRING="xf86-video-omap 0.8.1" -include xorg-server.h'
echo "int x;" > /dev/null; touch /tmp/config.h
F="-O2 -g -fPIC -shared -march=armv7-a -mfpu=vfpv3-d16 -I/tmp -DHAVE_CONFIG_H -Wl,-z,lazy"
for s in drmmode_display omap_exa omap_exa_null omap_exa_utils omap_xv omap_dri2 omap_driver; do A="$A $s.c"; done
arm-linux-gnueabihf-gcc $F -DPACKAGE_VERSION_MAJOR=0 -DPACKAGE_VERSION_MINOR=8 -DPACKAGE_VERSION_PATCHLEVEL=1 '-DPACKAGE_VERSION="0.8.1"' '-DPACKAGE_NAME="xf86-video-omap"' '-DPACKAGE_STRING="xf86-video-omap 0.8.1"' -include xorg-server.h $C -o /x/omap_drv.so $A $(pkg-config --libs libdrm libdrm_omap) && echo DRV-OK
for s in omap_pvr_helpers omap_pvr_use omap_pvr_sgx_443x omap_pvr_sgx_343x omap_pvr_sgx_wrap omap_exa_pvr; do Q="$Q $s.c"; done
arm-linux-gnueabihf-gcc $F -DPACKAGE_VERSION_MAJOR=0 -DPACKAGE_VERSION_MINOR=8 -DPACKAGE_VERSION_PATCHLEVEL=1 -include xorg-server.h $C $(pkg-config --cflags sgx-ddk-um) -DLINUX -DSGX540 -DSUPPORT_DMABUF -o /x/omap_pvr_drv.so $Q -L/x/pl -lsrv_um -lpvr2d -Wl,--allow-shlib-undefined $(pkg-config --libs libdrm libdrm_omap) && echo PVR-OK
