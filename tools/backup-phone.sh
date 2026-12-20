#!/usr/bin/env bash
# Full read-only copy of what a single-OS install would erase.
# Usage: tools/backup-phone.sh OUTDIR   (needs a root ssh wrapper in $LSH)
set -euo pipefail
OUT=$1; LSH=${LSH:-$HOME/.cache/n9work/lsh}
get() { # remote-device name
  [ -s "$OUT/$2.zst" ] && { echo "$2 already there"; return; }
  # file systems: used blocks only (free space reads as zeros), compressed on the
  # phone, because its USB network moves only 2-4 MB/s
  "$LSH" "case \$(blkid -o value -s TYPE $1) in ext4) e2image -ra $1 - 2>/dev/null;; *) cat $1;; esac | zstd -q -1 -T1" > "$OUT/$2.part"
  zstd -dc "$OUT/$2.part" | sha256sum | sed "s/-/$2/" > "$OUT/$2.sha256"
  mv "$OUT/$2.part" "$OUT/$2.zst"
  want=$("$LSH" "blockdev --getsize64 $1 2>/dev/null || echo 0"); have=$(zstd -dc "$OUT/$2.zst" | wc -c)
  echo "$2 size on phone $want, in copy $have"; [ "$want" = "$have" ] || { mv "$OUT/$2.zst" "$OUT/$2.incomplete"; return 1; }
}
"$LSH" "dd if=/dev/mmcblk1 bs=1M count=1 2>/dev/null; true" > "$OUT/mmcblk1-first-1M.raw"
"$LSH" "sfdisk -d /dev/mmcblk1 2>/dev/null || fdisk -l /dev/mmcblk1" > "$OUT/partition-table.txt"
get /dev/mmcblk1boot0 boot0; get /dev/mmcblk1boot1 boot1
# mtd4 ("var", MeeGo cache) has unreadable blocks and is never touched by the installer
get /dev/mmcblk1p3 p3-home
get /dev/mmcblk1p2 p2-meego-root
echo DONE
