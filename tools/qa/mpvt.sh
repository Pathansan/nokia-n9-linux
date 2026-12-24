export XDG_RUNTIME_DIR=/run/user/0 WAYLAND_DISPLAY=wayland-1 HOME=/root DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/0/bus
cd /root/qa
for o in "--vo=gpu" "--vo=wlshm" "--vo=wlshm --sws-scaler=fast-bilinear --sws-fast=yes --zimg-fast=yes --vd-lavc-fast --vd-lavc-skiploopfilter=nonref --video-sync=audio"; do
 timeout 28 mpv --no-config --volume=20 --length=9 --msg-level=all=error --term-status-msg='S ${time-pos} drop-vo ${frame-drop-count} drop-dec ${decoder-frame-drop-count} avsync ${avsync} fps ${estimated-vf-fps}' $o v360.mp4 > mpv.out 2>&1; echo "$o rc=$?"; tr '\r' '\n' < mpv.out | sed 's/\x1b\[[0-9;]*[a-zA-Z]//g' | grep '^S' | tail -1; tr '\r' '\n' < mpv.out | grep -v '^S\|^$\|\[K' | head -3
done
