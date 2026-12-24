# apps.sh PAGE WAIT x,y,name ...: open each app on a home page, photograph it, swipe home
T="python3 /root/qa/touch.py"; P=$1; WT=$2; shift 2; mkdir -p /tmp/ap
sh /root/qa/wake.sh >/dev/null
for a in "$@"; do IFS=, read x y n <<X
$a
X
$T swipe 240 850 240 400 180; sleep 1.2; $T swipe 240 850 240 400 180; sleep 0.8; for k in 1 2; do $T swipe 60 560 420 560 200; sleep 0.8; done; i=1; while [ $i -lt $P ]; do $T swipe 420 560 60 560 200; sleep 0.8; i=$((i+1)); done
$T tap $x $y; sleep $WT; python3 /root/qa/scanout.py 2>/dev/null | gzip -1 > /tmp/ap/$n.gz; done
$T swipe 240 850 240 400 180
free -m | awk 'NR==2{print "avail",$7}NR==3{print "swap used",$3}'
