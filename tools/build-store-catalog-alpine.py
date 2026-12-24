#!/usr/bin/env python3
"""Build the Store's list of ARM apps from Alpine's own app metadata.

  build-store-catalog-alpine.py SRCDIR OUTDIR [installed-packages.txt]

SRCDIR has one folder per repository (main, community), each holding
Components-armv7.xml.gz and icons-64x64.tar.gz from
https://appstream.alpinelinux.org/data/edge/REPO/ and APKINDEX.tar.gz from
https://dl-cdn.alpinelinux.org/alpine/edge/REPO/armv7/.
OUTDIR gets linux-apps.json, linux-apps.list (what the helper may install)
and app-icons/PACKAGE.png, in the same format as build-store-catalog.py
(Debian), so the shell reads either.
"pick": shown when browsing (light, fits a 480 px wide screen). The rest is
found by searching and is not tested on this phone.
"""
import sys, gzip, json, re, os, tarfile, io
import xml.etree.ElementTree as ET

src, out = sys.argv[1:3]
system = set(open(sys.argv[3]).read().split()) if len(sys.argv) > 3 else set()
PICKS = {  # Alpine package: group
 **dict.fromkeys("gnome-text-editor gnome-console gnome-calculator warp dialect gnome-clocks gnome-characters gnome-contacts gnome-calendar blanket papers file-roller baobab keepassxc".split(), "Tools"),
 **dict.fromkeys("amberol lollypop gnome-podcasts gnome-sound-recorder g4music celluloid mpv pipeline kasts".split(), "Music and video"),
 **dict.fromkeys("tuba dino polari geary flare".split(), "Social and news"),
 **dict.fromkeys("gnome-chess gnome-mines gnome-sudoku gnome-2048 gnome-taquin lightsoff aisleriot supertux pingus lbreakout2 scummvm mgba".split(), "Games"),
 **dict.fromkeys("loupe drawing".split(), "Photos and drawing"),
 **dict.fromkeys("foliate wike gnome-weather".split(), "Reading and reference"),
 **dict.fromkeys("epiphany netsurf".split(), "Internet"),
}
GROUP = [("Game", "Games"), ("AudioVideo", "Music and video"), ("Audio", "Music and video"), ("Video", "Music and video"), ("Graphics", "Photos and drawing"),
         ("Network", "Internet"), ("Office", "Office"), ("Education", "Learning"), ("Science", "Learning"), ("Development", "Development"), ("System", "System"), ("Utility", "Tools")]
# desktops, session parts, installers: never offered as apps
SKIP_PKG = re.compile(r"^(gdm|lightdm|sddm|plasma-desktop|plasma-workspace|plasma-mobile|gnome-shell|gnome-session|gnome-control-center|phosh|phoc|sxmo|cinnamon|mate-panel|xfce4-panel|xfce4-session|lxqt-session|linux-|grub|calamares|gparted|partition|alpine-|postmarketos-|cheip|mpv$)")

# APKINDEX: what exists for armv7, with its download size
pk = {}
for repo in sorted(os.listdir(src)):
    p = os.path.join(src, repo, "APKINDEX.tar.gz")
    if not os.path.isfile(p):
        continue
    with tarfile.open(p) as t:
        idx = t.extractfile("APKINDEX").read().decode("utf-8", "replace")
    for block in idx.split("\n\n"):
        f = dict(l.split(":", 1) for l in block.splitlines() if len(l) > 2 and l[1] == ":")
        if "P" in f:
            pk[f["P"]] = int(f.get("S", "0") or 0)

def plain(el):
    """AppStream description (p, ul/li) as plain text, bullets kept"""
    if el is None:
        return ""
    parts = []
    for c in el:
        if c.tag == "p":
            parts.append(re.sub(r"\s+", " ", "".join(c.itertext())).strip())
        elif c.tag in ("ul", "ol"):
            parts += ["• " + re.sub(r"\s+", " ", "".join(li.itertext())).strip() for li in c if li.tag == "li"]
    return "\n".join(x for x in parts if x)
def cut(s, n):
    if len(s) <= n: return s
    s = s[:n]; i = max(s.rfind(". "), s.rfind("\n"))
    return s[:i + 1].strip() if i > n // 3 else s.rsplit(" ", 1)[0] + "…"
def untranslated(c, tag):
    for e in c.findall(tag):
        if not e.get("{http://www.w3.org/XML/1998/namespace}lang"):
            return e
    return None

apps, icons = {}, {}
for repo in sorted(os.listdir(src)):
    p = os.path.join(src, repo, "Components-armv7.xml.gz")
    if not os.path.isfile(p):
        continue
    root = ET.parse(gzip.open(p)).getroot()
    for c in root.findall("component"):
        if c.get("type") != "desktop-application":
            continue
        p = (c.findtext("pkgname") or "").strip()
        if p not in pk or SKIP_PKG.match(p): continue
        if p in system and p not in PICKS: continue     # part of the phone: not removable from the Store
        l = c.find("launchable[@type='desktop-id']")
        desk = re.sub(r"\.desktop$", "", (l.text if l is not None else c.findtext("id") or "").strip())
        if not re.fullmatch(r"[A-Za-z0-9._+-]+", desk) or not re.fullmatch(r"[a-z0-9][a-z0-9.+_-]+", p): continue
        cats = [x.text for x in c.findall("categories/category") if x.text]
        if "Settings" in cats and p not in PICKS: continue
        g = PICKS.get(p) or next((n for k, n in GROUP if k in cats), "Other")
        n = untranslated(c, "name"); s = untranslated(c, "summary")
        name = (n.text or p).strip() if n is not None else p
        a = dict(pkg=p, name=name, summary=cut((s.text or "").strip() if s is not None else "", 110), category=g, desktop=desk,
                 about=cut(plain(untranslated(c, "description")), 700), size=pk[p], pick=p in PICKS)
        ic = next((i.text.strip() for i in c.findall("icon[@type='cached']") if i.text and i.get("width") == "64" and i.get("scale", "1") == "1"), None)
        # several programs in one package: keep the one named like the package
        old = apps.get(p)
        score = lambda x: (p in x["desktop"].lower() or x["desktop"].lower().endswith(p.replace("gnome-", "")), -len(x["desktop"]))
        if old and score(old) >= score(a): continue
        apps[p] = a; icons[p] = (repo, ic)

os.makedirs(f"{out}/app-icons", exist_ok=True)
for repo in sorted(os.listdir(src)):
    p = os.path.join(src, repo, "icons-64x64.tar.gz")
    if not os.path.isfile(p):
        continue
    want = {ic: k for k, (r, ic) in icons.items() if ic and r == repo}
    with tarfile.open(p) as t:
        for m in t:
            nm = os.path.basename(m.name)
            if m.isfile() and nm in want and m.size < 200000:
                d = t.extractfile(m).read()
                if d[:4] == b"\x89PNG": open(f"{out}/app-icons/{want[nm]}.png", "wb").write(d)
order = ["Tools", "Internet", "Social and news", "Music and video", "Photos and drawing", "Reading and reference", "Games"]
L = sorted(apps.values(), key=lambda a: (not a["pick"], order.index(a["category"]) if a["category"] in order else 99, a["category"], a["name"].lower()))
json.dump(L, open(f"{out}/linux-apps.json", "w"), ensure_ascii=False, separators=(",", ":"))
# what the helper may install: the apps, plus mpv's YouTube helper
extra = ["yt-dlp"]
open(f"{out}/linux-apps.list", "w").write("".join(x + "\n" for x in [a["pkg"] for a in L] + [e for e in extra if e in pk and e not in apps]))
print(len(L), "apps,", sum(a["pick"] for a in L), "picks,", len(os.listdir(f"{out}/app-icons")), "icons")
print("picks not found:", " ".join(sorted(p for p in PICKS if p not in apps)))
