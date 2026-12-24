#!/bin/sh
cd /root/qa; ./wake.sh >/dev/null; python3 touch.py tap 201 786
i=0; q=0; l=0; while [ $i -lt 40 ]; do sleep 1; i=$((i+1)); s=0; for p in $(pidof WebKitWebProcess); do s=$((s+$(cut -d" " -f14 /proc/$p/stat))); done; [ $((s-l)) -lt 6 ] && [ $s -gt 100 ] && q=$((q+1)) || q=0; l=$s; o="$o $s"; [ $q -ge 3 ] && break; done; echo "page cpu:$o"
