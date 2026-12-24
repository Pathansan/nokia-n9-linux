# ab.sh "ENV LINES" [mode]: restart the shell with the environment, unlock, measure long drags
printf 'CHEIP_LDOPTS="--preload /root/qa/glprof.so"\nexport GLPROF_OUT=/tmp/glprof.txt\n%s\n' "$1" > /run/cheip-debug.env
rm -f /tmp/glprof.mode; sh /root/qa/shell-restart.sh; sleep 8; python3 /root/qa/touch.py dtap 240 420; sleep 1; python3 /root/qa/touch.py swipe 240 800 240 200 250; sleep 1.5
[ -n "$2" ] && echo $2 > /tmp/glprof.mode
python3 - <<P
import sys; sys.path.insert(0,"/root/qa")
from gest import meas
for i in range(2):
    meas("page slow L","swipe",420,420,60,425,1500); meas("page slow R","swipe",60,420,420,425,1500)
P
tail -30 /tmp/glprof.txt | awk '{s+=\$NF; n++} END{print "finish ms avg", s/n}' 2>/dev/null
