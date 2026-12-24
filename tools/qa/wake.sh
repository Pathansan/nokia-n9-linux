#!/bin/sh
# wake.sh: end up on the unlocked home screen whatever the phone shows now
cd /root/qa
px() { python3 scanout.py 2>/dev/null | python3 -c "
import sys,struct
d=sys.stdin.buffer.read(); w,h,p=struct.unpack('<III',d[:12]); b=d[12:]
s=sum(sum(b[y*p+x*4:y*p+x*4+3]) for y in range(5,h,40) for x in (4,474)); print('dark' if s<60 else 'lit')"; }
[ "$(px)" = dark ] && { python3 touch.py dtap 240 420; sleep 1.2; }
python3 touch.py swipe 240 800 240 200 250; sleep 1.5
px
