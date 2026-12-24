#!/bin/sh
# op2.sh PROC APP X Y: from the tap to the window, read from the log of the app
cd /root/qa; killall "$1" 2>/dev/null; sleep 3; ./wake.sh >/dev/null; L=/run/user/0/cheip-app-linux.$2.log; rm -f $L
date +%H:%M:%S; python3 touch.py tap $3 $4
i=0; while [ $i -lt 60 ] && ! grep -q "portal monitor" $L 2>/dev/null; do sleep 1; i=$((i+1)); done
grep -o "[0-9:]*\.[0-9]*: [CF][a-z]*" $L; top -bn1 | sed -n 4,9p | cut -c1-90
