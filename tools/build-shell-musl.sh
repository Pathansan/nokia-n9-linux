#!/usr/bin/env bash
set -euo pipefail

CACHE_DIR=/cache
SRC=/src
SYSROOT="$CACHE_DIR/sysroot-alpine-armv7"
OUT="$CACHE_DIR/out"
mkdir -p "$CACHE_DIR" "$CACHE_DIR/cargo-home" "$CACHE_DIR/target" "$OUT"

echo "=== [1/4] Checking tools inside container ==="
export DEBIAN_FRONTEND=noninteractive
if ! command -v lld >/dev/null 2>&1 || ! command -v llvm-ar >/dev/null 2>&1 || ! command -v ninja >/dev/null 2>&1; then
  apt-get update -qq
  apt-get install -y -qq --no-install-recommends lld llvm libclang-dev ninja-build curl ca-certificates file python3 pkg-config
fi

echo "=== [2/4] Ensuring rust target armv7-unknown-linux-musleabihf ==="
rustup target add armv7-unknown-linux-musleabihf

echo "=== [3/4] Ensuring Alpine edge armv7 musl sysroot ==="
if [ ! -f "$SYSROOT/usr/lib/libc.so" ] && [ ! -f "$SYSROOT/lib/ld-musl-armhf.so.1" ]; then
  M=https://dl-cdn.alpinelinux.org/alpine/edge
  APKNAME=$(curl -fsSL "$M/main/x86_64/" | grep -o 'apk-tools-static-[0-9][^"]*\.apk' | head -1)
  curl -fsSL "$M/main/x86_64/$APKNAME" | tar -xz -C /tmp sbin/apk.static
  mkdir -p "$SYSROOT"
  /tmp/sbin/apk.static --arch armv7 -X "$M/main" -X "$M/community" -U --allow-untrusted \
    --root "$SYSROOT" --initdb --no-scripts \
    add musl-dev gcc g++ libgcc libstdc++-dev eudev-dev libinput-dev libdrm-dev mesa-dev \
        libxkbcommon-dev fontconfig-dev freetype-dev libseat-dev gstreamer-dev gst-plugins-base-dev
  C=$(dirname "$(dirname "$(find "$SYSROOT/usr/include/c++" -path '*/bits/c++config.h' | head -1)")")
  V=$(dirname "$C")
  for t in armv7-unknown-linux-musleabihf armv7-linux-musleabihf arm-unknown-linux-musleabihf; do
    [ -e "$V/$t" ] || ln -s "$(basename "$C")" "$V/$t"
  done
  G=$(ls -d "$SYSROOT"/usr/lib/gcc/*/ | head -1)
  for t in armv7-unknown-linux-musleabihf armv7-linux-musleabihf arm-unknown-linux-musleabihf; do
    [ -e "$SYSROOT/usr/lib/gcc/$t" ] || ln -s "$(basename "$G")" "$SYSROOT/usr/lib/gcc/$t"
  done
fi

echo "=== [4/4] Cross-compiling cheip-shell for Cortex-A8 (+neon,+vfp3,-vfp4) ==="
T=armv7-alpine-linux-musleabihf
RTARGET=armv7-unknown-linux-musleabihf
CPUFLAGS="-mcpu=cortex-a8 -mfpu=neon -mfloat-abi=hard"
RUSTCPU="-C target-cpu=cortex-a8 -C target-feature=+neon,+vfp3,-vfp4"

for c in clang clang++; do
  o=/tmp/cc-n9; [ "$c" = clang++ ] && o=/tmp/cxx-n9
  cat > "$o" <<EOF
#!/bin/sh
for a do shift; case "\$a" in --target=*|-march=*|-mfpu=*|-mcpu=*) ;; *) set -- "\$@" "\$a" ;; esac; done
exec $c --target=$T --sysroot=$SYSROOT $CPUFLAGS -fuse-ld=lld "\$@"
EOF
  chmod +x "$o"
done

export CC_armv7_unknown_linux_musleabihf=/tmp/cc-n9
export CXX_armv7_unknown_linux_musleabihf=/tmp/cxx-n9
export AR_armv7_unknown_linux_musleabihf=llvm-ar
export CARGO_TARGET_ARMV7_UNKNOWN_LINUX_MUSLEABIHF_LINKER=/tmp/cc-n9
export RUSTFLAGS="-C target-feature=-crt-static $RUSTCPU"
export CARGO_PROFILE_RELEASE_STRIP=false
export CARGO_PROFILE_RELEASE_LTO=false
export CARGO_PROFILE_RELEASE_CODEGEN_UNITS=16
export CARGO_BUILD_JOBS=2
export CARGO_TARGET_DIR="$CACHE_DIR/target"
export CARGO_HOME="$CACHE_DIR/cargo-home"
export CARGO_PROFILE_RELEASE_OPT_LEVEL=2
export PKG_CONFIG_ALLOW_CROSS=1
export PKG_CONFIG_SYSROOT_DIR="$SYSROOT"
export PKG_CONFIG_LIBDIR="$SYSROOT/usr/lib/pkgconfig:$SYSROOT/usr/share/pkgconfig"
export SDKTARGETSYSROOT="$SYSROOT"
export BINDGEN_EXTRA_CLANG_ARGS="--target=$T --sysroot=$SYSROOT"

cd "$SRC/shell"
cargo build --release --target "$RTARGET" --no-default-features --features device --bin cheip-shell
cp "$CACHE_DIR/target/$RTARGET/release/cheip-shell" "$OUT/cheip-shell"
llvm-strip "$OUT/cheip-shell"
command -v file >/dev/null && file "$OUT/cheip-shell" || true
ls -lh "$OUT/cheip-shell"
echo "=== BUILD DONE ==="
