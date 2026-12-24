#!/bin/sh
# go.sh ADDRESS: in the open dock browser; page CPU per second until quiet
cd /root/qa; ./wake.sh >/dev/null; python3 touch.py tap 180 822 sleep 1.3; ./type.sh "$1"
c() { s=0; for p in $(pidof WebKitWebProcess); do s=$((s+$(cut -d" " -f14 /proc/$p/stat))); done; echo $s; }
l=$(c); i=0; q=0; on=0; while [ $i -lt 26 ]; do sleep 1; i=$((i+1)); s=$(c); d=$((s-l)); l=$s; o="$o $d"; [ $d -gt 20 ] && on=1; [ $on = 1 ] && [ $d -lt 8 ] && q=$((q+1)) || q=0; [ $q -ge 3 ] && break; done; echo "$1:$o"
