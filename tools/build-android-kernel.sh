#!/bin/bash
# Kernel with what Android in a container (Waydroid) needs. Own copy of the
# tree at /src and own version name, so its modules live beside the current ones.
# Output: /work/out/builds/$1 (zImage-dtb, modules.tgz)
set -e
cd /src; export ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf-
./scripts/config --set-str LOCALVERSION "-n9a" --disable LOCALVERSION_AUTO \
  --enable ANDROID_BINDER_IPC --enable ANDROID_BINDERFS --set-str ANDROID_BINDER_DEVICES "" \
  --enable PSI --disable PSI_DEFAULT_DISABLED --module VETH --module OVERLAY_FS \
  --enable DMABUF_HEAPS --enable DMABUF_HEAPS_SYSTEM --enable BPF_SYSCALL --enable CGROUP_BPF \
  --enable CGROUP_FREEZER --enable CGROUP_DEVICE --enable CGROUP_PIDS --enable CPUSETS \
  --module BRIDGE --module IP_NF_TARGET_MASQUERADE --module NF_TABLES --module NFT_MASQ --module NFT_NAT --module NFT_CHAIN_NAT --module NFT_CT
make olddefconfig >/dev/null
for o in ANDROID_BINDER_IPC ANDROID_BINDERFS PSI VETH OVERLAY_FS DMABUF_HEAPS_SYSTEM CGROUP_BPF CGROUP_FREEZER CGROUP_DEVICE CPUSETS NFT_MASQ SGX_OMAP SND_SOC_NOKIA_N950; do grep -E "^CONFIG_$o=" .config || echo "MISSING $o"; done
make -j"${J:-6}" zImage modules ti/omap/omap3-n9.dtb > /tmp/mk.log 2>&1 || { grep -iE "error" /tmp/mk.log | head; exit 1; }
D=/work/out/builds/$1; mkdir -p "$D"; V=$(make -s kernelrelease)
rm -rf /tmp/m; make -s INSTALL_MOD_PATH=/tmp/m INSTALL_MOD_STRIP=1 modules_install >/dev/null; rm -f /tmp/m/lib/modules/"$V"/{build,source}
tar -C /tmp/m -czf "$D/modules.tgz" --owner=0 --group=0 lib
cp arch/arm/boot/zImage arch/arm/boot/dts/ti/omap/omap3-n9.dtb "$D/"; cp .config "$D/config"
cat "$D/zImage" "$D/omap3-n9.dtb" > "$D/zImage-dtb"; (cd "$D" && sha256sum zImage-dtb modules.tgz | tee SHA256SUMS); ls -l "$D"; echo "KERNEL-OK $V"
