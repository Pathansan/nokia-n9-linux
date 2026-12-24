#!/bin/sh
# st.sh CMD: seconds from start to the first attached window buffer, for some environments
export HOME=/root XDG_RUNTIME_DIR=/run/user/0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/0/bus WAYLAND_DISPLAY=wayland-1 GDK_BACKEND=wayland GTK_IM_MODULE=wayland GTK_A11Y=none NO_AT_BRIDGE=1 ADW_DISABLE_PORTAL=1 ADW_DEBUG_COLOR_SCHEME=prefer-dark GST_REGISTRY_1_0=/var/cache/gst-apps.bin GSK_RENDERER=cairo GDK_DISABLE=gl,vulkan
one() { n=$1; shift; killall $(basename $C) 2>/dev/null; sleep 1.5; t0=$(cut -d" " -f1 /proc/uptime); env WAYLAND_DEBUG=1 "$@" $C 2>/tmp/st.log & 
 i=0; while [ $i -lt 100 ] && ! grep -q "wl_surface.*attach(wl_buffer" /tmp/st.log; do sleep 0.2; i=$((i+1)); done; t1=$(cut -d" " -f1 /proc/uptime); echo "$n: $t0 -> $t1 i=$i $(awk "BEGIN{print $t1-$t0}") s; $(wc -l </tmp/st.log) lines"; cp /tmp/st.log /tmp/st.$n; killall $(basename $C) 2>/dev/null; wait; }
C=$1
one plain A=1
one plain2 A=1
one portals GDK_DEBUG=portals XDG_CURRENT_DESKTOP=cheip
one nogst GST_REGISTRY_UPDATE=no GST_REGISTRY_FORK=no
one localecheck LC_ALL=C
