"""n9-video's helper: turns a web video page into a stream the phone can play.

Loading yt-dlp takes 8 s and preparing YouTube's player script a minute on this CPU,
so this stays loaded for a while and keeps the prepared script (one per player version).
Socket $XDG_RUNTIME_DIR/n9-video.sock: one line {"url": ...} -> {"stream","title"} or {"error"}.
"""
import json, os, socket, sys, threading, time
RUN = os.environ.get("XDG_RUNTIME_DIR", "/run/user/0")
SOCK = RUN + "/n9-video.sock"
IDLE = 20 * 60
CACHE = "/var/cache/yt-dlp"
WARM = "https://www.youtube.com/watch?v=jNQXAC9IVRw"
OPTS = {
    "quiet": True, "no_warnings": True, "noplaylist": True, "skip_download": True, "cachedir": CACHE,
    "js_runtimes": {"node": {}},
    "format": "18/b[height<=360][vcodec^=avc1]/b[height<=480][protocol^=http]/b[height<=480]/b",
    "extractor_args": {"youtube": {"skip": ["hls", "dash", "translated_subs"]}},
}
os.makedirs(CACHE, exist_ok=True)
srv = socket.socket(socket.AF_UNIX)
try:
    os.unlink(SOCK)
except OSError:
    pass
srv.bind(SOCK)
os.chmod(SOCK, 0o600)
srv.listen(4)
import yt_dlp  # noqa: E402  (slow: the socket is there before it)
try:
    from yt_dlp.extractor.youtube.jsc._builtin.ejs import EJSBaseJCP
    EJSBaseJCP._ENABLE_PREPROCESSED_PLAYER_CACHE = True
except Exception as e:
    print("no player cache:", e, file=sys.stderr)
lock = threading.Lock()
done = {}
last = time.monotonic()

def resolve(url):
    hit = done.get(url)
    if hit and time.monotonic() - hit[0] < 3 * 3600:
        return hit[1]
    with lock, yt_dlp.YoutubeDL(OPTS) as y:
        i = y.extract_info(url, download=False)
    if "entries" in i:
        i = next(iter(i["entries"]))
    r = {"stream": i["url"], "title": i.get("title") or ""}
    done[url] = (time.monotonic(), r)
    return r

def serve(c):
    global last
    with c:
        url = json.loads(c.makefile().readline() or "{}").get("url")
        if url:
            os.setpriority(os.PRIO_PROCESS, 0, 0)
            try:
                r = resolve(url)
            except Exception as e:
                r = {"error": str(e).split("] ")[-1][:200]}
            c.sendall((json.dumps(r) + "\n").encode())
    last = time.monotonic()

def warm():
    try:
        resolve(WARM)
    except Exception as e:
        print("warm:", e, file=sys.stderr)

threading.Thread(target=warm, daemon=True).start()
srv.settimeout(60)
while time.monotonic() - last < IDLE:
    try:
        c, _ = srv.accept()
    except TimeoutError:
        continue
    threading.Thread(target=serve, args=(c,), daemon=True).start()
os.unlink(SOCK)
