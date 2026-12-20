#!/bin/bash
# Relink the kernel with the normal and the rescue startup image. Runs in localhost/nokia-n9-builder with the repo at /work.
set -e
cd /work/linux-src; export ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf-
mk() { # name rescue
  T=$(mktemp -d); cp -a /work/initramfs/. $T/; cp /work/configs/initramfs-init $T/init; cp /work/configs/busybox-armhf $T/bin/busybox; chmod 755 $T/init $T/bin/busybox; chown -R 0:0 $T
  [ "$2" = 1 ] && : > $T/rescue
  (cd $T && find . -print0 | cpio --null -o --format=newc 2>/dev/null) > /work/out/initramfs.cpio
  make -j6 zImage ti/omap/omap3-n9.dtb > /tmp/mk.log 2>&1 || { tail -20 /tmp/mk.log; exit 1; }
  D=/work/out/builds/$1; mkdir -p $D
  cp arch/arm/boot/zImage $D/; cp arch/arm/boot/dts/ti/omap/omap3-n9.dtb $D/; cp .config $D/config
  cat $D/zImage $D/omap3-n9.dtb > $D/zImage-dtb; (cd $D && sha256sum zImage-dtb > SHA256SUMS); ls -l $D/zImage-dtb
}
mk 20261219-rescue 1
mk 20261219-solo 0
echo KB-OK
