"""n9-video's helper: turns a web video page into a stream the phone can play.

Loading yt-dlp takes 8 s and preparing YouTube's player script a minute on this CPU,
so this is started after boot (--boot), stays loaded and keeps the prepared script (one per player version).
Socket $XDG_RUNTIME_DIR/n9-video.sock: one line {"url": ...} -> {"stream","title"} or {"error"}.
"""
import json, os, select, socket, subprocess, sys, threading, time
RUN = os.environ.get("XDG_RUNTIME_DIR", "/run/user/0")
SOCK = RUN + "/n9-video.sock"
IDLE = 12 * 3600  # then a fresh one (yt-dlp may have been updated)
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

class Solver:
    """One node with YouTube's prepared player script loaded. yt-dlp starts a new one for
    every video, which reads the 5 MB again: 8 to 11 s each time. Same rights: none."""
    JS = """const f = {};
let buf = [];
process.stdin.setEncoding('utf8');
process.stdin.on('data', d => { let i; while ((i = d.indexOf('\\n')) >= 0) { buf.push(d.slice(0, i)); d = d.slice(i + 1); line(buf.join('')); buf = []; } buf.push(d); });
function line(l) { let o; try { const q = JSON.parse(l);
  if (q.player) { Function('_result', q.player)(f); o = {ok: 1}; }
  else o = {data: q.requests.map(r => Object.fromEntries(r.challenges.map(c => [c, f[r.type](c)])))};
 } catch (e) { o = {error: String(e)}; } process.stdout.write(JSON.stringify(o) + '\\n'); }"""

    def __init__(self):
        self.p = self.url = None
        self.used = 0
        self.lock = threading.RLock()

    def ask(self, msg, wait=60):
        self.p.stdin.write(json.dumps(msg) + "\n")
        self.p.stdin.flush()
        if not select.select([self.p.stdout], [], [], wait)[0]:
            raise TimeoutError("node")
        o = json.loads(self.p.stdout.readline())
        if "error" in o:
            raise RuntimeError(o["error"])
        return o

    def load(self, url, player):
        with self.lock:
            if self.p and self.p.poll() is None and self.url == url:
                return
            self.stop()
            self.p = subprocess.Popen(["node", "--permission", "-e", self.JS], text=True, stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            self.ask({"player": player})
            self.url, self.used = url, time.monotonic()

    def solve(self, requests):
        with self.lock:
            self.used = time.monotonic()
            data = self.ask({"requests": requests})["data"]
        for q, d in zip(requests, data, strict=True):
            for c in q["challenges"]:
                if not isinstance(d.get(c), str) or not d[c]:
                    raise ValueError("no answer")
        return data

    def stop(self):
        with self.lock:
            if self.p:
                self.p.kill()
                self.p.communicate()
            self.p = self.url = None

solver = Solver()

def fast_solve():
    import yt_dlp.extractor.youtube.jsc._builtin.node as node
    from yt_dlp.extractor.youtube.jsc.provider import (
        JsChallengeProviderResponse, JsChallengeResponse, JsChallengeType, NChallengeOutput, SigChallengeOutput)
    slow = node.NodeJCP._real_bulk_solve

    def solve(self, requests):
        try:
            url, = {q.input.player_url for q in requests}
            if solver.url != url:
                player = self.ie.cache.load(self._CACHE_SECTION, "player:" + url)
                if not player:
                    raise LookupError("new player version")
                solver.load(url, player)
            data = solver.solve([{"type": q.type.value, "challenges": q.input.challenges} for q in requests])
        except Exception as e:
            print("usual way:", repr(e)[:200], file=sys.stderr, flush=True)
            solver.stop()
            yield from slow(self, requests)
            return
        for q, d in zip(requests, data):
            out = NChallengeOutput if q.type is JsChallengeType.N else SigChallengeOutput
            yield JsChallengeProviderResponse(q, JsChallengeResponse(q.type, out(d)))

    node.NodeJCP._real_bulk_solve = solve

try:
    fast_solve()
except Exception as e:
    print("no quick solver:", e, file=sys.stderr)
lock = threading.Lock()
asked = threading.Event()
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
            asked.set()
            os.setpriority(os.PRIO_PROCESS, 0, 0)
            try:
                r = resolve(url)
            except Exception as e:
                r = {"error": str(e).split("] ")[-1][:200]}
            c.sendall((json.dumps(r) + "\n").encode())
        elif not solver.p and done and not lock.locked():  # --warm: Pipeline was opened
            done.pop(WARM, None)
            threading.Thread(target=warm, daemon=True).start()
    last = time.monotonic()

def warm():
    # a video somebody waits for goes first: it does the same preparing
    asked.clear()
    if asked.wait(1.5):
        return
    for wait in (0, 30, 60, 120, 300):  # no Wi-Fi yet after boot
        if asked.wait(wait) or asked.is_set():
            return
        try:
            resolve(WARM)
            return
        except Exception as e:
            print("warm:", e, file=sys.stderr)

threading.Thread(target=warm, daemon=True).start()
srv.settimeout(60)
while time.monotonic() - last < IDLE:
    try:
        c, _ = srv.accept()
    except TimeoutError:
        if solver.p and time.monotonic() - solver.used > 1800:
            solver.stop()  # 60 MB
        continue
    threading.Thread(target=serve, args=(c,), daemon=True).start()
os.unlink(SOCK)
