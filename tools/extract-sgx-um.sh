#!/usr/bin/env bash
set -euo pipefail

IMG=/home/deck/.cache/cheip-n9-sgx-um/leste.ext4
OUT=/home/deck/.cache/cheip-n9-sgx-um/bundle
rm -rf "$OUT"
mkdir -p "$OUT/usr/bin" "$OUT/usr/lib/arm-linux-gnueabihf/dri" "$OUT/lib/arm-linux-gnueabihf" "$OUT/etc/powervr.d" "$OUT/usr/share/glvnd/egl_vendor.d" "$OUT/usr/share/drirc.d"

# Helper to dump a file (dereferencing single symlinks cleanly) via debugfs
dump_file() {
  local src="$1"
  local dst="$OUT$2"
  mkdir -p "$(dirname "$dst")"
  if debugfs -R "dump $src $dst" "$IMG" >/dev/null 2>&1 && [ -s "$dst" ]; then
    return 0
  fi
  rm -f "$dst"
  return 1
}

echo "=== Extracting pvrsrvinit / pvrsrvctl ==="
for b in /usr/bin/pvrsrvinit /usr/bin/pvrsrvctl /usr/bin/pvrsrvctl.ti343x; do
  dump_file "$b" "$b" && chmod +x "$OUT$b" && echo "  OK $b"
done

echo "=== Extracting core SGX530 + Mesa PVR + DRI libs ==="
# Note: in ext4, symlinks inside /usr/lib/arm-linux-gnueabihf point to real files; dump real files
LIBS=$(debugfs -R "ls /usr/lib/arm-linux-gnueabihf" "$IMG" 2>/dev/null | tr ' ' '\n' | grep -E '^(lib(srv_um|pvr|PVR|GLES|EGL|gbm|glslcompiler|usc|IMG|drm|wayland-egl|expat|z\.so|stdc\+\+|gcc_s|c\.so|m\.so|dl\.so|pthread\.so|rt\.so|resolv\.so|elf|ffi|atomic|glapi|GLdispatch|sensors|xcb|X11|Xau|Xdmcp|Xext|Xfixes|Xxf86vm|bsd|md|tinfo|zstd|ncurses)|ld-linux-armhf)' | sort -u)

# Grab exact real files via stat check for SGX/Mesa/core glibc
for name in \
  libEGL.so.1.1.0 libEGL_mesa.so.0.0.0 libGLESv2.so.2.1.0 libGLdispatch.so.0.0.0 \
  libgbm.so.1.0.0 libdrm.so.2.124.0 libdrm_omap.so.1.124.0 \
  libsrv_um.so.1.17.4948957 libpvr_dri_support.so.1.17.4948957 \
  libpvr2d.so.1.17.4948957 libPVRScopeServices.so.1.17.4948957 \
  libGLESv1_PVR_MESA.so.1.17.4948957 libGLESv2_PVR_MESA.so.1.17.4948957 \
  libglslcompiler.so.1.17.4948957 libusc.so.1.17.4948957 \
  libIMGegl.so.1.17.4948957 libsrv_init.so.1.17.4948957 \
  libexpat.so.1 libz.so.1 libgcc_s.so.1 libstdc++.so.6 \
  libc.so.6 libm.so.6 libdl.so.2 libpthread.so.0 librt.so.1 \
  libzstd.so.1 libelf.so.1 libffi.so.8 libatomic.so.1 \
  libwayland-server.so.0 libwayland-client.so.0 libwayland-egl.so.1 \
  libxcb.so.1 libxcb-dri2.so.0 libxcb-dri3.so.0 libxcb-present.so.0 \
  libxcb-sync.so.1 libxcb-randr.so.0 libxcb-shm.so.0 libxcb-xfixes.so.0 \
  libX11.so.6 libX11-xcb.so.1 libXau.so.6 libXdmcp.so.6 libXext.so.6 libXfixes.so.3 \
  libxshmfence.so.1 libsensors.so.5 libbsd.so.0 libmd.so.0 \
  ld-linux-armhf.so.3
do
  if dump_file "/usr/lib/arm-linux-gnueabihf/$name" "/usr/lib/arm-linux-gnueabihf/$name"; then
    echo "  OK $name"
  fi
done

# Also dump all lib*1.17.4948957 files found
for name in $(debugfs -R "ls /usr/lib/arm-linux-gnueabihf" "$IMG" 2>/dev/null | tr ' ' '\n' | grep '1\.17\.4948957' | sort -u); do
  if [ ! -f "$OUT/usr/lib/arm-linux-gnueabihf/$name" ]; then
    dump_file "/usr/lib/arm-linux-gnueabihf/$name" "/usr/lib/arm-linux-gnueabihf/$name" && echo "  OK $name"
  fi
done

echo "=== Extracting DRI pvr_dri.so ==="
dump_file "/usr/lib/arm-linux-gnueabihf/dri/pvr_dri.so" "/usr/lib/arm-linux-gnueabihf/dri/pvr_dri.so" && echo "  OK pvr_dri.so"
ln -sf pvr_dri.so "$OUT/usr/lib/arm-linux-gnueabihf/dri/sgx_dri.so"
ln -sf pvr_dri.so "$OUT/usr/lib/arm-linux-gnueabihf/dri/omapdrm_dri.so"

echo "=== Extracting glvnd/drirc/powervr ==="
dump_file "/usr/share/glvnd/egl_vendor.d/50_mesa.json" "/usr/share/glvnd/egl_vendor.d/50_mesa.json" && echo "  OK 50_mesa.json"
dump_file "/etc/powervr.d/hildon-desktop.ini" "/etc/powervr.d/hildon-desktop.ini" && echo "  OK hildon-desktop.ini"

# Create symlinks for SONAMEs inside /usr/lib/arm-linux-gnueabihf and /lib
cd "$OUT/usr/lib/arm-linux-gnueabihf"
for f in *.so.1.17.4948957; do
  [ -f "$f" ] || continue
  base="${f%.17.4948957}"
  ln -sf "$f" "$base"
  ln -sf "$f" "${f%.1.17.4948957}"
done
[ -f libEGL.so.1.1.0 ] && ln -sf libEGL.so.1.1.0 libEGL.so.1 && ln -sf libEGL.so.1 libEGL.so
[ -f libEGL_mesa.so.0.0.0 ] && ln -sf libEGL_mesa.so.0.0.0 libEGL_mesa.so.0
[ -f libGLESv2.so.2.1.0 ] && ln -sf libGLESv2.so.2.1.0 libGLESv2.so.2 && ln -sf libGLESv2.so.2 libGLESv2.so
[ -f libGLdispatch.so.0.0.0 ] && ln -sf libGLdispatch.so.0.0.0 libGLdispatch.so.0
[ -f libgbm.so.1.0.0 ] && ln -sf libgbm.so.1.0.0 libgbm.so.1 && ln -sf libgbm.so.1 libgbm.so
[ -f libdrm.so.2.124.0 ] && ln -sf libdrm.so.2.124.0 libdrm.so.2 && ln -sf libdrm.so.2 libdrm.so
[ -f libdrm_omap.so.1.124.0 ] && ln -sf libdrm_omap.so.1.124.0 libdrm_omap.so.1
[ -f ld-linux-armhf.so.3 ] && ln -sf ../usr/lib/arm-linux-gnueabihf/ld-linux-armhf.so.3 "$OUT/lib/ld-linux-armhf.so.3"

echo "=== Bundle size ==="
du -sh "$OUT"
