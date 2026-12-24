#!/bin/sh
# pp.sh URLTEXT: address into the dock browser, perf the whole system 16 s, share per library
cd /root/qa; ./wake.sh >/dev/null; python3 touch.py tap 180 822 sleep 1.2; (sleep 0.3; /root/qa/type.sh "$1") &
perf record -a -o /tmp/pp.data -- sleep ${S:-20} >/dev/null 2>&1
perf report -i /tmp/pp.data --sort comm 2>/dev/null | grep -v "^#" | grep . | head -5 | cut -c1-60
echo "-- web process by library"; perf report -i /tmp/pp.data --comm WebKitWebProces --sort dso 2>/dev/null | grep -v "^#" | grep . | head -8 | cut -c1-70
