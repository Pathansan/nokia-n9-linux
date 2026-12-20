#!/usr/bin/env bash
# Adds the PowerVR SGX530 kernel driver (openpvrsgx, DDK 1.17.4948957, from
# Maemo Leste's kernel fork, GPL-2.0 OR MIT) to a Linux source tree.
#
#   tools/add-pvrsgx.sh <linux-src>
#
# Idempotent: copies gpu/pvrsgx, applies gpu/patches, hooks Kconfig/Makefile.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
K="${1:?usage: $0 <linux-src>}"
[ -f "$K/Makefile" ] && [ -d "$K/drivers/gpu/drm" ] || { echo "not a kernel tree: $K" >&2; exit 1; }

D="$K/drivers/gpu/drm/pvrsgx"
mkdir -p "$D"
rm -rf "$D"; mkdir -p "$D"; cp -a "$HERE/gpu/pvrsgx/." "$D/"

for p in "$HERE"/gpu/patches/*.patch; do
  [ -e "$p" ] || continue
  if git -C "$K" apply -R --check "$p" >/dev/null 2>&1; then
    echo "already applied: $(basename "$p")"
  else
    git -C "$K" apply "$p"
    echo "applied: $(basename "$p")"
  fi
done

grep -q 'drivers/gpu/drm/pvrsgx/Kconfig' "$K/drivers/gpu/drm/Kconfig" || \
  echo 'source "drivers/gpu/drm/pvrsgx/Kconfig"' >> "$K/drivers/gpu/drm/Kconfig"
grep -q 'pvrsgx/' "$K/drivers/gpu/drm/Makefile" || \
  echo 'obj-y			+= pvrsgx/' >> "$K/drivers/gpu/drm/Makefile"
echo "pvrsgx integrated into $K"

# the driver needs this one symbol exported (see its mm.c)
grep -q '^EXPORT_SYMBOL(__vmalloc_node_range);' "$K/mm/vmalloc.c" || \
  echo 'EXPORT_SYMBOL(__vmalloc_node_range);' >> "$K/mm/vmalloc.c"
