import subprocess,time,glob,os,sys
sys.path.insert(0,"/root/qa"); from gest import rows
T="/root/qa/touch.py"
pid=[p for p in glob.glob("/proc/[0-9]*") if b"cheip-shell-glibc" in open(p+"/cmdline","rb").read() and b"ld-linux" in open(p+"/cmdline","rb").read()[:60]][0]
def cpu():
    r={}
    for t in glob.glob(pid+"/task/*/stat"):
        try: s=open(t).read()
        except OSError: continue
        n=s[s.index("(")+1:s.rindex(")")]; f=s[s.rindex(")")+2:].split(); r[t.split("/")[4]+":"+n]=(int(f[11]),int(f[12]))
    return r
def total(): return list(map(int,open("/proc/stat").readline().split()[1:]))
def m(name,*a):
    n=len(rows()); c=cpu(); g=total(); t0=time.monotonic(); subprocess.run(["python3",T,*map(str,a)]); dt=time.monotonic()-t0; d=cpu(); h=total(); fr=len(rows())-n
    print(f"{name}: {fr} frames in {dt:.2f}s; idle {(h[3]-g[3])*10} ms of {sum(h)-sum(g)}0;", " ".join(f"{k}={(d[k][0]-c.get(k,(0,0))[0])*10}u+{(d[k][1]-c.get(k,(0,0))[1])*10}s" for k in d if d[k]!=c.get(k)))
m("long drag","swipe",420,420,60,425,2000)
time.sleep(.6)
m("back","swipe",60,420,420,425,2000)
time.sleep(.6)
m("shade slow","swipe",240,3,240,700,2000)
time.sleep(.6)
m("shade close","swipe",240,800,240,100,300)
