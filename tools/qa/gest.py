"""gest.py: scripted gestures on the live shell; frames per second while moving, from glprof lines and drm vblanks"""
import subprocess,time,sys
T="/root/qa/touch.py"
def t(*a): subprocess.run(["python3",T,*map(str,a)])
def rows():
    try: return [ (float(l.split()[0]),l) for l in open("/tmp/glprof.txt") if l[:1].isdigit()]
    except OSError: return []
def meas(name,*a,settle=0.8):
    n=len(rows()); t0=time.monotonic(); t(*a); time.sleep(settle); r=rows()[n:]
    if len(r)<3: print(f"{name:14s} frames {len(r)}"); return
    ts=[x[0] for x in r]; g=[b-a for a,b in zip(ts,ts[1:])]; mv=[x for x in g if x<250]
    f=[x[1].split() for x in r]; col=lambda k: sum(float(y[y.index(k)+1]) for y in f)/len(f)
    print(f"{name:14s} frames {len(r):3d} fps {1000*len(mv)/max(sum(mv),1):5.1f} worst {max(g):5.0f} ms  draw {col('draw'):5.1f} swap {col('swap'):5.1f} draws {col('n'):4.0f} fbo {col('fbo'):4.1f} texkb {col('texkb'):5.0f}")
if __name__=="__main__":
    meas("wake/unlock","swipe",240,800,240,200,250)
    time.sleep(1)
    meas("drawer up","swipe",240,700,240,150,300)
    meas("drawer scroll","swipe",240,650,240,250,300)
    meas("drawer down","swipe",240,250,240,800,300)
    meas("page left","swipe",420,420,60,420,250)
    meas("page right","swipe",60,420,420,420,250)
    meas("shade open","swipe",240,3,240,600,300)
    meas("shade close","swipe",240,800,240,150,300)
