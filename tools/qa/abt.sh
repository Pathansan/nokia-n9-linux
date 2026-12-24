#!/bin/sh
# abt.sh LIST.json: fresh browser with this list; seconds and CPU until the compile is done
D=/root/.local/share/cheip-apps/linux.epiphany/.cache/epiphany/adblock; F=/usr/share/n9/adblock.json
for p in $(pidof epiphany); do kill -9 $p; done; sleep 1.5; rm -rf $D; cp $1 $F
cd /root/qa; ./wake.sh >/dev/null; python3 touch.py swipe 240 845 240 350 180 sleep 1.5 tap 69 130
i=0; n=0; while [ $i -lt 55 ]; do sleep 1; i=$((i+1)); [ -d $D ] || continue; P=$(pidof epiphany|cut -d" " -f1); c=$(cut -d" " -f14 /proc/$P/stat)
 echo "$i s cpu $c files $(ls $D/compiled | wc -l) info $(ls $D/*info 2>/dev/null | wc -l) size $(du -k $D | tail -1 | cut -f1) $(for t in /proc/$P/task/*; do echo "$(cat $t/comm):$(sed 's/.*) //' $t/stat | cut -d' ' -f12)"; done | sort -t: -k2 -rn | head -2 | tr '\n' ' ')"
 [ $((c-${l:-0})) -lt 12 ] && n=$((n+1)) || n=0; l=$c; [ $n -ge 3 ] && break; done
