#!/bin/bash
# Sweep CSI2a lane positions/polarities by patching the DTB (no rebuild) and RAM-booting through NOLO.
# usage: n9-cam-sweep.sh "<clk> <d1> <d2> <pol-clk> <pol-d1> <pol-d2>" ...   (Leste must be up on the camera2 kernel)
# The NOLO watcher is started BEFORE the reboot so it catches the flasher window; nothing is written to flash.
set -u
R=$(cd "$(dirname "$0")/.." && pwd); B=$R/out/builds/20261219-camera2
DTC=$R/linux-src/scripts/dtc/dtc; L=${LSH:-$HOME/.cache/n9work/lsh}; OUT=${SWEEP_LOG:-/tmp/sweep.log}
mkdir -p /tmp/sweep
$DTC -I dtb -O dts -o /tmp/sweep/base.dts $B/omap3-n9.dtb 2>/dev/null
for v in "$@"; do
  set -- $v; c=$1; d1=$2; d2=$3; pc=$4; p1=$5; p2=$6; tag="c${c}d${d1}${d2}p${pc}${p1}${p2}"
  sed -e "s/clock-lanes = <0x02>;/clock-lanes = <$c>;/" -e "s/data-lanes = <0x01 0x03>;/data-lanes = <$d1 $d2>;/" \
      -e "s/lane-polarities = <0x01 0x01 0x01>;/lane-polarities = <$pc $p1 $p2>;/" /tmp/sweep/base.dts > /tmp/sweep/$tag.dts
  $DTC -I dts -O dtb -o /tmp/sweep/$tag.dtb /tmp/sweep/$tag.dts 2>/dev/null || { echo "$tag dtc-failed" >> $OUT; continue; }
  cat $B/zImage /tmp/sweep/$tag.dtb > /tmp/sweep/$tag.zimg
  # safety: never reboot with a wedged module or a D-state task
  if [ -n "$($L 'lsmod | awk "\$3<0"; ps -eo stat | grep -c ^D | grep -v "^0$"')" ]; then echo "$tag ABORT wedged/D-state" >> $OUT; exit 3; fi
  pkill -x 0xFFFF 2>/dev/null
  (timeout 200 $R/tools/ram-boot.sh /tmp/sweep/$tag.zimg > /tmp/sweep/$tag.rb.log 2>&1 &)
  sleep 2; $L 'sync; nohup sh -c "sleep 2; reboot" >/dev/null 2>&1 &'
  up=""; for i in $(seq 1 40); do sleep 8; o=$($L "uname -r" 2>&1 | tail -n 1); case "$o" in 6.6*) up=1; break;; esac; done
  [ -z "$up" ] && { echo "$tag NOT-BACK (watcher missed NOLO?) $(tail -c 150 /tmp/sweep/$tag.rb.log | tr '\r\n' '  ')" >> $OUT; exit 4; }
  sleep 6
  res=$($L 'modprobe leds-as3645a; modprobe ccs; sleep 2; modprobe omap3-isp; sleep 3; /root/n9-cam-test.sh 1 2>&1 | grep -E "^csi2@|^frame|TIMEOUT|^frames|CCDC stop"; grep -c . /dev/null; grep "OMAP3 ISP" /proc/interrupts' 2>&1 | tr '\n' ' ')
  echo "$tag $res" >> $OUT
done
