#!/usr/bin/env bash
set -euo pipefail

CACHE=/cache
SRC=/src
OUT="$CACHE/out"
mkdir -p "$OUT" "$CACHE/target"

echo "=== [1/2] Checking tools & linker ==="
export PKG_CONFIG_ALLOW_CROSS=1
export PKG_CONFIG_PATH=/usr/lib/arm-linux-gnueabihf/pkgconfig:/usr/share/pkgconfig
export PKG_CONFIG_LIBDIR=/usr/lib/arm-linux-gnueabihf/pkgconfig:/usr/share/pkgconfig
export CARGO_TARGET_ARMV7_UNKNOWN_LINUX_GNUEABIHF_LINKER=arm-linux-gnueabihf-gcc
export CC_armv7_unknown_linux_gnueabihf=arm-linux-gnueabihf-gcc
export CXX_armv7_unknown_linux_gnueabihf=arm-linux-gnueabihf-g++
export AR_armv7_unknown_linux_gnueabihf=arm-linux-gnueabihf-ar
export RUSTFLAGS="-C target-cpu=cortex-a8 -C target-feature=+neon,+vfp3,-vfp4,+thumb-mode -C relocation-model=static"
export CARGO_PROFILE_RELEASE_STRIP=false
export CARGO_PROFILE_RELEASE_LTO=off
export CARGO_PROFILE_RELEASE_CODEGEN_UNITS=32
export CARGO_PROFILE_RELEASE_OPT_LEVEL=s
export CARGO_BUILD_JOBS=${JOBS:-2}
export CARGO_TARGET_DIR="$CACHE/target"
export CARGO_HOME="$CACHE/cargo-home"
export BINDGEN_EXTRA_CLANG_ARGS="--target=arm-linux-gnueabihf -I/usr/include/arm-linux-gnueabihf"

echo "=== [2/2] Building glibc armhf cheip-shell (device + patched SGX530 femtovg) ==="
cd "$SRC/shell"
cargo build --release --target armv7-unknown-linux-gnueabihf \
  --no-default-features --features device --bin cheip-shell
# Thumb-2, -Os, fixed address: the Cortex-A8 has 32 KB of instruction cache and the shell waits on it
cp "$CACHE/target/armv7-unknown-linux-gnueabihf/release/cheip-shell" "$OUT/cheip-shell-glibc"
arm-linux-gnueabihf-strip "$OUT/cheip-shell-glibc"
command -v file >/dev/null && file "$OUT/cheip-shell-glibc" || true
ls -lh "$OUT/cheip-shell-glibc"
echo "=== GLIBC BUILD DONE ==="
