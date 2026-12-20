#!/usr/bin/env python3
"""Build the Store's list of ARM apps from Debian's own app metadata.

  build-store-catalog.py DEP11DIR OUTDIR [installed-packages.txt]

DEP11DIR holds Components-armhf.yml.gz, icons-64x64.tar.gz and Packages.xz of
the release (dists/trixie/main). OUTDIR gets linux-apps.json, linux-apps.list
(what the helper may install) and app-icons/PACKAGE.png.
"pick": shown when browsing (light, fits a 480 px wide screen). The rest is
found by searching and is marked as not tested on this phone.
"""
import sys, gzip, lzma, json, re, html, tarfile, os, yaml
src, out = sys.argv[1:3]
system = set(open(sys.argv[3]).read().split()) if len(sys.argv) > 3 else set()
PICKS = {  # package: group
 **dict.fromkeys("gnome-text-editor gnome-console gnome-calculator warp dialect gnome-clocks gnome-characters iotas apostrophe gnome-decoder gnome-contacts gnome-calendar endeavour solanum blanket papers evince file-roller baobab gnome-font-viewer keepassxc secrets khronos metadata-cleaner curtail gnome-connections".split(), "Tools"),
 **dict.fromkeys("amberol shortwave lollypop gnome-music gnome-podcasts gnome-sound-recorder g4music quodlibet audacious vlc celluloid showtime mpv".split(), "Music and video"),
 **dict.fromkeys("tuba dino-im fractal polari geary gnome-feeds newsflash gfeeds pidgin hexchat telegram-desktop".split(), "Social and news"),
 **dict.fromkeys("gnome-chess gnome-mines gnome-sudoku gnome-2048 gnome-mahjongg gnome-tetravex gnome-nibbles gnome-robots gnome-taquin gnome-klotski four-in-a-row iagno lightsoff quadrapassel swell-foop five-or-more hitori aisleriot gnome-crosswords supertux frozen-bubble pingus lbreakout2 ltris lmarbles chromium-bsu xmoto dosbox scummvm retroarch mgba-qt mednafen openttd".split(), "Games"),
 **dict.fromkeys("loupe eog gthumb drawing".split(), "Photos and drawing"),
 **dict.fromkeys("foliate gnome-dictionary wike gnome-weather kiwix".split(), "Reading and reference"),
 **dict.fromkeys("epiphany-browser netsurf-gtk".split(), "Internet"),
}
GROUP = [("Game", "Games"), ("AudioVideo", "Music and video"), ("Audio", "Music and video"), ("Video", "Music and video"), ("Graphics", "Photos and drawing"),
         ("Network", "Internet"), ("Office", "Office"), ("Education", "Learning"), ("Science", "Learning"), ("Development", "Development"), ("System", "System"), ("Utility", "Tools")]
SKIP_PKG = re.compile(r"^(hildon|maemo|xserver|task-|gdm|lightdm|sddm|plasma-desktop|plasma-workspace|gnome-shell|phosh|phoc|cinnamon|mate-panel|xfce4-panel|xfce4-session|lxqt-session|linux-|grub|calamares|synaptic|gparted|partition)")

pk, cur = {}, {}
for line in lzma.open(f"{src}/Packages.xz", "rt"):
    if line == "\n":
        if cur: pk[cur["Package"]] = cur
        cur = {}
    elif line[0] != " ":
        k, _, v = line.partition(": ")
        if k in ("Package", "Size", "Installed-Size", "Version"): cur[k] = v.strip()
if cur: pk[cur["Package"]] = cur

def text(s):
    s = re.sub(r"<li>\s*", "• ", s); s = re.sub(r"</(p|li|ul|ol)>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    s = "\n".join(re.sub(r"\s+", " ", l).strip() for l in re.split(r"\n\s*\n|\n(?=•)", s))
    return re.sub(r"\n{2,}", "\n", s).strip()
def cut(s, n):
    if len(s) <= n: return s
    s = s[:n]; i = max(s.rfind(". "), s.rfind("\n"))
    return s[:i + 1].strip() if i > n // 3 else s.rsplit(" ", 1)[0] + "…"

apps, icons = {}, {}
with gzip.open(f"{src}/Components-armhf.yml.gz", "rt") as f:
    for c in yaml.load_all(f, Loader=yaml.CSafeLoader):
        if c.get("Type") != "desktop-application" or "Package" not in c: continue
        p = c["Package"]
        if p not in pk or SKIP_PKG.match(p): continue
        if p in system and p not in PICKS: continue     # part of the phone: not removable from the Store
        desk = (c.get("Launchable") or {}).get("desktop-id") or [c["ID"]]
        desk = re.sub(r"\.desktop$", "", desk[0])
        if not re.fullmatch(r"[A-Za-z0-9._+-]+", desk) or not re.fullmatch(r"[a-z0-9][a-z0-9.+-]+", p): continue
        cats = c.get("Categories") or []
        if "Settings" in cats and p not in PICKS: continue
        g = PICKS.get(p) or next((n for k, n in GROUP if k in cats), "Other")
        name = str(c["Name"].get("C", p))
        a = dict(pkg=p, name=name, summary=cut(str((c.get("Summary") or {}).get("C", "")), 110), category=g, desktop=desk,
                 about=cut(text(str((c.get("Description") or {}).get("C", ""))), 700), size=int(pk[p]["Size"]), pick=p in PICKS)
        ic = next((i["name"] for i in (c.get("Icon") or {}).get("cached", []) if i.get("width") == 64 and i.get("scale", 1) == 1), None)
        # several programs in one package: keep the one named like the package
        old = apps.get(p)
        score = lambda x: (p in x["desktop"].lower() or x["desktop"].lower().endswith(p.replace("gnome-", "")), -len(x["desktop"]))
        if old and score(old) >= score(a): continue
        apps[p] = a; icons[p] = ic
os.makedirs(f"{out}/app-icons", exist_ok=True)
want = {v: k for k, v in icons.items() if v}
with tarfile.open(f"{src}/icons-64x64.tar.gz") as t:
    for m in t:
        n = os.path.basename(m.name)
        if m.isfile() and n in want and m.size < 200000:
            d = t.extractfile(m).read()
            if d[:4] == b"\x89PNG": open(f"{out}/app-icons/{want[n]}.png", "wb").write(d)
order = ["Tools", "Internet", "Social and news", "Music and video", "Photos and drawing", "Reading and reference", "Games"]
L = sorted(apps.values(), key=lambda a: (not a["pick"], order.index(a["category"]) if a["category"] in order else 99, a["category"], a["name"].lower()))
json.dump(L, open(f"{out}/linux-apps.json", "w"), ensure_ascii=False, separators=(",", ":"))
open(f"{out}/linux-apps.list", "w").write("".join(a["pkg"] + "\n" for a in L))
print(len(L), "apps,", sum(a["pick"] for a in L), "picks,", len(os.listdir(f"{out}/app-icons")), "icons")
print("picks not found:", " ".join(sorted(p for p in PICKS if p not in apps)))
print("picks in browse:", " ".join(a["pkg"] for a in L if a["pick"]))
