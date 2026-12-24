#!/bin/sh
# rot.sh X Y Z: pretend the motion sensor reads this (a file over the sysfs one)
F=/sys/devices/platform/lis3lv02d/position; [ -f /tmp/pos ] || echo "(0,0,1000)" > /tmp/pos
grep -q lis3lv02d/position /proc/mounts || mount --bind /tmp/pos $F
[ "$1" = off ] && { umount $F; exit; }; echo "($1,$2,$3)" > /tmp/pos; cat $F
