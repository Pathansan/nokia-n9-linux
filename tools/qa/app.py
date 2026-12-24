"""app.py DESKTOP-ID...: start each app like the shell does, on its Wayland socket; report window, time, exit, errors"""
import os,subprocess,sys,time,glob,shlex,signal
R="/run/user/0"; sock=[s for s in sorted(glob.glob(R+"/wayland-*")) if not s.endswith(".lock")][-1]
for d in sys.argv[1:]:
    f=[p for p in glob.glob("/usr/share/applications/*.desktop") if os.path.basename(p)==d+".desktop"]
    if not f: print(d,"NO DESKTOP FILE"); continue
    ex=[l[5:].strip() for l in open(f[0]) if l.startswith("Exec=")][0]
    a=[x for x in shlex.split(ex) if not x.startswith("%")]
    e=dict(os.environ,WAYLAND_DISPLAY=os.path.basename(sock),XDG_SESSION_TYPE="wayland",GDK_BACKEND="wayland",MOZ_ENABLE_WAYLAND="1",XDG_RUNTIME_DIR=R,DBUS_SESSION_BUS_ADDRESS=f"unix:path={R}/bus",GTK_IM_MODULE="wayland",GTK_A11Y="none",NO_AT_BRIDGE="1",ADW_DISABLE_PORTAL="1",GSK_RENDERER="cairo",GDK_DISABLE="gl,vulkan",WAYLAND_DEBUG="client",HOME="/root")
    e.pop("DISPLAY",None); log=open("/tmp/app.log","wb"); t=time.monotonic()
    p=subprocess.Popen(a,env=e,stdout=log,stderr=log,preexec_fn=os.setsid); win=None; rc=None
    while time.monotonic()-t<40:
        time.sleep(.5); rc=p.poll(); s=open("/tmp/app.log",errors="replace").read()
        if win is None and "attach(wl_buffer" in s and "get_toplevel" in s: win=time.monotonic()-t
        if rc is not None or (win and time.monotonic()-t>win+4): break
    rss=0
    for q in glob.glob("/proc/[0-9]*"):
        try:
            if os.getpgid(int(q[6:]))==p.pid: rss+=int([l for l in open(q+"/status") if l.startswith("VmRSS")][0].split()[1])
        except Exception: pass
    if "--shot" in os.environ.get("QA",""): pass
    s=open("/tmp/app.log",errors="replace").read(); err=[l for l in s.splitlines() if l and not l.lstrip().startswith("[") and "->" not in l][-4:]
    print(f"{d}: "+(f"window after {win:.1f}s, {rss//1024} MB" if win else "NO WINDOW")+(f", ended rc={rc}" if rc is not None else ""),flush=True)
    if not win or rc: print("   ","\n    ".join(x[:200] for x in err))
    if os.environ.get("KEEP")!="1":
        try: os.killpg(p.pid,signal.SIGTERM); time.sleep(.7); os.killpg(p.pid,signal.SIGKILL)
        except OSError: pass
