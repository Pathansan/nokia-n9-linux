#!/usr/bin/env bash
# Make Cheip/Leste the only system on an N9 (RM-696): one ext4 partition on the eMMC.
#
#   tools/install-solo.sh image   SRC.ext4 OUT.ext4   prepare the image on this computer (erases nothing)
#   tools/install-solo.sh check   OUT.ext4            everything the install would check (erases nothing)
#   tools/install-solo.sh install OUT.ext4 ERASE-MEEGO   ERASES the phone's eMMC (MeeGo, MyDocs)
#
# The phone must be in rescue mode (n9-rescue on the phone, or the out/builds/*-rescue kernel) for check and install.
# Only /dev/mmcblk1 OF THE PHONE is written, over its USB network address.
# Never touched: the bootloader, calibration ("config"), "log", "var" and "moslo" flash areas.
set -euo pipefail
cd "$(dirname "$0")/.."
PHONE=192.168.42.1; PORT=4242
BACKUP=${BACKUP:-backup/emmc-20261219}
SECTORS=31047680          # 15523840 KiB, the 16 GB N9
START=8192
TARGET=/dev/mmcblk1        # on the PHONE
die() { echo "STOP: $*" >&2; exit 1; }

# run a command in the rescue shell, print its output
rsh() {
  { sleep 0.5; printf '%s\n' "$1"; sleep "${2:-2}"; } |
    socat -t2 - "TCP:$PHONE:23,connect-timeout=5" | tr -d '\r' | sed 's/\xff...//g'
}

image() {
  local src=$1 out=$2
  [ -f "$src" ] || die "no $src"; [ ! -e "$out" ] || die "$out exists"
  cp --sparse=always "$src" "$out"
  e2fsck -fy "$out" >/dev/null || [ $? -le 1 ] || die "file system errors in $src"
  tune2fs -L cheip "$out" >/dev/null
  local t; t=$(mktemp -d)
  debugfs -R "dump /etc/fstab $t/fstab" "$out" 2>/dev/null
  grep -v 'MyDocs\|mmcblk' "$t/fstab" > "$t/new" || true
  grep -q '[[:space:]]/[[:space:]]' "$t/new" || die "no root line left in fstab"
  # the rm/write pair keeps mode and owner: both files are root's, 0644
  debugfs -w -f - "$out" >/dev/null 2>&1 <<EOF
rm /etc/fstab
write $t/new /etc/fstab
sif /etc/fstab mode 0100644
sif /etc/fstab uid 0
sif /etc/fstab gid 0
rm /var/lib/n950/root-resized
rm /var/lib/n9/boot-tries
rm /var/lib/n9/rescue
EOF
  debugfs -R "cat /etc/fstab" "$out" 2>/dev/null | cmp - "$t/new" || die "fstab was not written"
  e2fsck -fn "$out" >/dev/null || die "image does not check clean"
  rm -r "$t"
  # write only what is used: the first start grows the file system to the whole storage
  resize2fs -M "$out" >/dev/null 2>&1 || die "could not shrink the image"
  local blocks mib
  blocks=$(dumpe2fs -h "$out" 2>/dev/null | awk '/^Block count/{print $3}')   # 4 KiB each
  mib=$(((blocks + 255) / 256 + 256))                    # some room to start in
  truncate -s "${mib}M" "$out"; resize2fs "$out" >/dev/null 2>&1 || die "could not size the image"
  e2fsck -fy "$out" >/dev/null || [ $? -le 1 ] || die "image does not check clean after shrinking"
  sha256sum "$out" | tee "$out.sha256"
}

check() {
  local img=$1 f
  [ -f "$img" ] || die "no $img"
  [ "$(e2label "$img")" = cheip ] || die "$img is not labelled cheip (run: image)"
  sha256sum --quiet -c "$img.sha256" || die "image changed since it was prepared"
  for f in partition-table.txt p2-meego-root.zst p3-home.zst mydocs.tar.zst; do [ -s "$BACKUP/$f" ] || die "backup $BACKUP/$f is missing"; done
  for f in p2-meego-root p3-home; do
    [ "$(zstd -dc "$BACKUP/$f.zst" | sha256sum | cut -d' ' -f1)" = "$(cut -d' ' -f1 "$BACKUP/$f.sha256")" ] || die "backup $f is damaged"
  done
  local r; r=$(rsh "ls /udhcpd.conf; cat /sys/block/mmcblk1/size; grep -c mmcblk1 /proc/mounts; cat /sys/block/mmcblk1/device/type; cat /proc/cmdline")
  grep -q '^/udhcpd.conf' <<<"$r" || die "the phone is not in rescue mode"
  grep -q "^$SECTORS\$" <<<"$r" || die "the phone's eMMC is not the expected size"
  grep -q '^MMC$' <<<"$r" || die "mmcblk1 is not the built-in eMMC"
  grep -q 'product_name=RM-696' <<<"$r" || die "not an RM-696"
  grep -q '^0$' <<<"$r" || die "mmcblk1 is in use on the phone"
  echo "all checks passed"
}

install_() {
  local img=$1 bytes want got t
  [ "${2:-}" = ERASE-MEEGO ] || die "this erases MeeGo and MyDocs; add ERASE-MEEGO"
  check "$img"; rsh "touch /stay; rm -f /done /sum /mbr" 1 >/dev/null
  bytes=$(stat -c %s "$img"); [ $((bytes % 1048576)) = 0 ] || die "image size is not whole MiB"
  t=$(mktemp); truncate -s 1M "$t"
  # partition table made here on an empty file: no partition tool is needed on the phone
  truncate -s $((SECTORS * 512)) "$t"
  echo "start=$START, size=$((SECTORS - START)), type=83" | sfdisk -q --label dos "$t"
  echo "writing the system ($((bytes / 1048576)) MiB)..."
  rsh "setsid sh -c 'nc -l -p $PORT | gunzip | dd of=$TARGET bs=1M seek=$((START / 2048)) conv=notrunc; sync; echo done > /done' >/dev/null 2>&1 &" 1 >/dev/null
  gzip -1 -c "$img" | socat -u - "TCP:$PHONE:$PORT,connect-timeout=10,retry=10,interval=1"
  got=; until [ "$got" = "done" ]; do sleep 2; got=$(rsh "cat /done" 1 | grep -x "done" || true); done
  want=$(sha256sum < "$img" | cut -d' ' -f1)
  echo "reading it back..."
  rsh "setsid sh -c 'dd if=$TARGET bs=1M skip=$((START / 2048)) count=$((bytes / 1048576)) | sha256sum > /sum.t; mv /sum.t /sum' >/dev/null 2>&1 &" 1 >/dev/null
  until got=$(rsh "cat /sum" 1 | grep -oE '^[0-9a-f]{64}'); do sleep 3; done
  [ "$got" = "$want" ] || die "read-back differs; the partition table was NOT changed. Run install again."
  # last, so an interrupted copy never looks like a finished system
  rsh "setsid sh -c 'nc -l -p $PORT > /mbr' >/dev/null 2>&1 &" 1 >/dev/null
  head -c 512 "$t" | socat -u - "TCP:$PHONE:$PORT,connect-timeout=10,retry=10,interval=1"; sleep 1
  [ "$(rsh "sha256sum /mbr" 1 | grep -oE '^[0-9a-f]{64}')" = "$(head -c 512 "$t" | sha256sum | cut -d' ' -f1)" ] || die "partition table arrived damaged; not written"
  rsh "dd if=/mbr of=$TARGET bs=512 count=1 conv=notrunc; sync; blockdev --rereadpt /dev/mmcblk1; sleep 1; dd if=/dev/mmcblk1p1 bs=1 skip=1144 count=5" 3
  rm -f "$t"
  echo "DONE. Restart the phone with: reboot -f (in telnet)"
}

case "${1:-}" in
  image) image "$2" "$3" ;;
  check) check "$2" ;;
  install) install_ "$2" "${3:-}" ;;
  *) sed -n 2,12p "$0"; exit 1 ;;
esac
