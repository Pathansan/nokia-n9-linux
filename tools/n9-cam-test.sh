#!/bin/sh
# On the phone (camera2 kernel loaded, modules ccs/omap3-isp inserted): route rear sensor -> ISP CCDC -> /dev/video2, grab raw frames.
# usage: n9-cam-test.sh [frames]
M=/dev/media0; N=${1:-2}; W=3572; H=2464; VW=3568   # CCDC output width is 16-pixel aligned
media-ctl -d $M -l '"OMAP3 ISP CSI2a":1->"OMAP3 ISP CCDC":0[1]' 2>&1 | tail -n 1
media-ctl -d $M -l '"OMAP3 ISP CCDC":1->"OMAP3 ISP CCDC output":0[1]' 2>&1 | tail -n 1
for p in 'smiapp pixel_array 1-0010":0' 'smiapp binner 1-0010":0' 'smiapp binner 1-0010":1' 'smiapp scaler 1-0010":0' 'smiapp scaler 1-0010":1' 'OMAP3 ISP CSI2a":0' 'OMAP3 ISP CSI2a":1' 'OMAP3 ISP CCDC":0'; do
  media-ctl -d $M -V "\"$p [fmt:SRGGB10_1X10/${W}x${H}]" 2>&1 | tail -n 1
done
media-ctl -d $M -V "\"OMAP3 ISP CCDC\":1 [fmt:SRGGB10_1X10/${VW}x${H}]" 2>&1 | tail -n 1
echo "--- before"; grep -iE "csi" /proc/interrupts
python3 /root/n9-cam-grab.py /dev/video2 $VW $H "$N"
echo "--- after"; grep -iE "csi" /proc/interrupts
dmesg | tail -n 6
