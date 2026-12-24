#!/bin/sh
# optime.sh PROC X Y: kill PROC, tap the icon at X Y, seconds until the app's first window frame (its portal-monitor/log) seen as non-loader centre
cd /root/qa; killall "$1" 2>/dev/null; sleep 2; ./wake.sh >/dev/null
python3 - "$2" "$3" <<'P'
import subprocess,sys,time
def px():
    d=subprocess.run(["python3","scanout.py"],capture_output=True).stdout
    import struct
    w,h,p=struct.unpack('<III',d[:12]); b=d[12:]
    # share of lit samples off the loader area
    n=0
    for y in range(60,h-60,16):
        if 380<y<490: continue
        for x in range(8,w,24):
            o=y*p+x*4
            if max(b[o:o+3])-min(b[o:o+3])<14 and max(b[o:o+3])<=24: n+=1
    return n
t=time.time(); subprocess.run(["python3","touch.py","tap",sys.argv[1],sys.argv[2]])
seen=False
while time.time()-t<70:
    n=px(); 
    if n>780: seen=True
    elif seen: print("window after %.1f s"%(time.time()-t)); break
    time.sleep(.4)
else: print("none",n,seen)
P
