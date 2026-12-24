#!/bin/sh
# open.sh URL: hand the page to the running browser; CPU of its web processes from first work to quiet
export HOME=/root/.local/share/cheip-apps/linux.epiphany XDG_RUNTIME_DIR=/run/user/0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/0/bus WAYLAND_DISPLAY=wayland-1 GDK_BACKEND=wayland NO_AT_BRIDGE=1 GTK_A11Y=none
. /run/cheip-debug.env
(epiphany "$1" >/dev/null 2>&1 &)
t() { s=0; for p in $(pidof WebKitWebProcess); do set -- $(sed 's/.*) //' /proc/$p/stat); s=$((s+${12}+${13})); done; echo $s; }
a=$(t); i=0; q=0; on=0; l=""
while [ $i -lt 45 ]; do sleep 1; b=$(t); d=$((b-a)); a=$b; i=$((i+1))
 [ $d -gt 15 ] && on=1; [ $on = 1 ] && l="$l $d"; [ $on = 1 ] && [ $d -lt 10 ] && q=$((q+1)) || q=0; [ $q -ge 3 ] && break
 [ $((i%12)) = 0 ] && python3 /root/qa/touch.py swipe 240 300 240 290 50; done
echo "web CPU % each second:$l"
