#!/bin/sh
# restart the Cheip shell; matches the start script by cmdline of its own process only
for p in /proc/[0-9]*; do
  c=$(tr '\0' ' ' < $p/cmdline 2>/dev/null)
  case "$c" in "/bin/sh /etc/local.d/90-cheip-shell.start "*) kill ${p#/proc/} ;; esac
done
sleep 0.3
for p in /proc/[0-9]*; do
  c=$(tr '\0' ' ' < $p/cmdline 2>/dev/null)
  case "$c" in "/opt/sgx-cheip/lib/ld-linux-armhf.so.3 "*cheip-shell-glibc*|/usr/bin/cheip-shell*) kill ${p#/proc/} ;; esac
done
sleep 2
mv -f /var/log/cheip-shell.log /var/log/cheip-shell.log.1 2>/dev/null
/etc/local.d/90-cheip-shell.start </dev/null >/dev/null 2>&1
