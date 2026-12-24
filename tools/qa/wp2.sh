#!/bin/sh
# wp.sh ADDRESS SO: the dock browser's engine with this preload; seconds of CPU of the page process till quiet
/root/qa/wake.sh >/dev/null; cd /root/qa
python3 - "$2" <<'P'
import sys
p='/usr/bin/cheip-web'; L=[l for l in open(p) if 'n9-fontmemo' not in l]; so=sys.argv[1]
i=next(i for i,l in enumerate(L) if l.startswith('os.environ.setdefault("GTK_A11Y"'))
if so: L.insert(i,'if os.path.exists("%s"): os.environ["LD_PRELOAD"] = "%s"  # n9-fontmemo\n'%(so,so))
open(p,'w').writelines(L)
P
for p in /proc/[0-9]*; do case "$(tr "\0" " " <$p/cmdline 2>/dev/null)" in "bwrap --die-with-parent"*cheip-web*|"/usr/bin/python3 /usr/bin/cheip-web"*|"/usr/bin/bwrap --args"*WebKit*|/usr/libexec/webkitgtk*) kill -9 ${p#/proc/};; esac; done; sleep 3
python3 touch.py swipe 240 845 240 350 180 sleep 1.5 tap 201 786 sleep 6 tap 180 822 sleep 1.5; ./type.sh $1
i=0; l=0; q=0; while [ $i -lt ${M:-80} ]; do sleep 1; i=$((i+1)); P=$(pidof WebKitWebProcess); s=0; for p in $P; do s=$((s+$(cut -d" " -f14 /proc/$p/stat))); done; [ $((s-l)) -lt 6 ] && [ $s -gt 150 ] && q=$((q+1)) || q=0; l=$s; [ $q -ge 4 ] && break; [ $((i%10)) = 0 ] && python3 touch.py swipe 240 300 240 285 60; done
echo "$1 [$2] quiet after $((i-4)) s, page CPU $l"
