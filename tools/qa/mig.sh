#!/bin/sh
# one time: settings kept in /tmp (shell started without HOME) move to /root
for p in /proc/[0-9]*; do c=$(tr '\0' ' ' < $p/cmdline 2>/dev/null)
 case "$c" in "/bin/sh /etc/local.d/90-cheip-shell.start "*) kill ${p#/proc/} ;; esac; done
sleep 0.3
for p in /proc/[0-9]*; do c=$(tr '\0' ' ' < $p/cmdline 2>/dev/null)
 case "$c" in "/opt/sgx-cheip/lib/ld-linux-armhf.so.3 "*cheip-shell-glibc*) kill ${p#/proc/} ;; esac; done
sleep 2
D=/root/.local/share/cheip
mkdir -p /root/settings-old; cp -a $D/. /root/settings-old/; cp /root/.config/cheip/display-size /root/settings-old/
cp -a /tmp/.local/share/cheip/data.json /tmp/.local/share/cheip/vault.json $D/
echo 1 > /root/.config/cheip/display-size
mv /tmp/.local/share/cheip /root/settings-old/from-tmp
/root/qa/shell-restart.sh
