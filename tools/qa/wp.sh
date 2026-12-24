#!/bin/sh
# wp.sh ADDRESS SO: the dock browser's engine with this preload; seconds of CPU of the page process till quiet
/root/qa/wake.sh >/dev/null; cd /root/qa
for p in /proc/[0-9]*; do case "$(tr "\0" " " <$p/cmdline 2>/dev/null)" in "bwrap --die-with-parent"*cheip-web*|"/usr/bin/python3 /usr/bin/cheip-web"*|"/usr/bin/bwrap --args"*WebKit*|/usr/libexec/webkitgtk*) kill -9 ${p#/proc/};; esac; done; sleep 3
sed -i '/n9-fontmemo/d' /usr/bin/cheip-web; [ "$2" ] && sed -i "0,/^os.environ.setdefault(\"GTK_A11Y\"/s||if os.path.exists(\"$2\"): os.environ[\"LD_PRELOAD\"] = \"$2\"  # n9-fontmemo\n&|" /usr/bin/cheip-web
python3 touch.py swipe 240 845 240 350 180 sleep 1.5 tap 201 786 sleep 3 tap 180 822 sleep 1.5; ./type.sh $1
i=0; l=0; q=0; while [ $i -lt ${M:-80} ]; do sleep 1; i=$((i+1)); P=$(pidof WebKitWebProcess); s=0; for p in $P; do s=$((s+$(cut -d" " -f14 /proc/$p/stat))); done; [ $((s-l)) -lt 6 ] && [ $s -gt 150 ] && q=$((q+1)) || q=0; l=$s; [ $q -ge 4 ] && break; [ $((i%10)) = 0 ] && python3 touch.py tap 240 8; done
echo "$1 [$2] quiet after $((i-4)) s, page CPU $l"
