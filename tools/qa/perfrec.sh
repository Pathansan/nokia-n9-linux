P=$(for p in /proc/[0-9]*; do tr '\0' ' ' < $p/cmdline 2>/dev/null | grep -q '^/opt/sgx-cheip/lib/ld-linux.*cheip-shell-glibc' && echo ${p#/proc/}; done | head -1)
(perf record -e ${EV:-cycles} -F 1200 -p $P -o /tmp/perf.data sleep ${T:-9} >/tmp/perf.log 2>&1 &); sleep 1
sh -c "$1"; sleep 1; while pidof perf >/dev/null; do sleep .5; done; tail -1 /tmp/perf.log
perf script -i /tmp/perf.data -F ip,dso 2>/tmp/perf.err | gzip > /tmp/perf.txt.gz; head -3 /tmp/perf.err; grep -E "r-xp" /proc/$P/maps | awk '{print $1,$3,$6}' > /tmp/perf.maps
