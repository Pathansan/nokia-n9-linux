M=/dev/media0; mc(){ media-ctl -d $M "$@" 2>&1 | grep -v "^$"; }
mc -r
mc -l '"OMAP3 ISP CSI2a":1->"OMAP3 ISP CCDC":0[1]'; mc -l '"OMAP3 ISP CCDC":2->"OMAP3 ISP preview":0[1]'; mc -l '"OMAP3 ISP preview":1->"OMAP3 ISP resizer":0[1]'; mc -l '"OMAP3 ISP resizer":1->"OMAP3 ISP resizer output":0[1]'
F=SRGGB10_1X10
mc -V "\"imx125 pixel_array 1-0010\":0 [crop:(2,0)/3568x2464]"
mc -V "\"imx125 binner 1-0010\":0 [fmt:$F/3568x2464 compose:(0,0)/1784x1232]"
mc -V "\"imx125 binner 1-0010\":1 [fmt:$F/1784x1232]"
mc -V "\"imx125 scaler 1-0010\":0 [fmt:$F/1784x1232]"; mc -V "\"imx125 scaler 1-0010\":1 [fmt:$F/1784x1232]"
W=$(media-ctl -d $M --get-v4l2 '"imx125 scaler 1-0010":1' | sed -n 's/.*fmt:\([^ @\/]*\)\/\([0-9x]*\).*/\1 \2/p'); echo "sensor out: $W"; set -- $W
mc -V "\"OMAP3 ISP CSI2a\":0 [fmt:$1/$2]"; mc -V "\"OMAP3 ISP CSI2a\":1 [fmt:$1/$2]"; mc -V "\"OMAP3 ISP CCDC\":0 [fmt:$1/$2]"; mc -V "\"OMAP3 ISP CCDC\":2 [fmt:$1/$2]"
C=$(media-ctl -d $M --get-v4l2 '"OMAP3 ISP CCDC":2' | sed -n 's/.*fmt:[^\/]*\/\([0-9x]*\).*/\1/p'); set -- $1 $C
C=$(media-ctl -d $M --get-v4l2 '"OMAP3 ISP CCDC":2' | sed -n 's/.*fmt:[^\/]*\/\([0-9x]*\).*/\1/p'); echo "ccdc out $C"; set -- $1 $C
mc -V "\"OMAP3 ISP preview\":0 [fmt:$1/$2]"; mc -V "\"OMAP3 ISP preview\":1 [fmt:UYVY/$2]"
P=$(media-ctl -d $M --get-v4l2 '"OMAP3 ISP preview":1' | sed -n 's/.*fmt:[^\/]*\/\([0-9x]*\).*/\1/p'); echo "preview out $P"
mc -V "\"OMAP3 ISP resizer\":0 [fmt:UYVY/$P crop:(68,0)/1632x1223]"; mc -V "\"OMAP3 ISP resizer\":1 [fmt:UYVY/640x480]"
media-ctl -d $M --get-v4l2 '"OMAP3 ISP resizer":1'
V=$(media-ctl -d $M -e "OMAP3 ISP resizer output"); echo $V
P=$(media-ctl -d $M -e "imx125 pixel_array 1-0010"); v4l2-ctl -d $P -C exposure,vertical_blanking,horizontal_blanking,pixel_rate
v4l2-ctl -d $P -c exposure=1200 -c analogue_gain=200
(sleep 1.5; python3 -I /tmp/sreg.py) & python3 -I /tmp/vfgrab.py $V 640 480 45 /tmp/vf1.yuv; wait
