#!/usr/bin/env bash
# Turns the published Maemo Leste N9 image into one this repo's kernel can boot
# from a loop file on MyDocs. Needs no root (e2fsprogs + debugfs only).
#
#   tools/prepare-leste-image.sh <n9-leste-*.img.xz> <modules-dir> <out.ext4> [size-MiB]
#
#   modules-dir  an INSTALL_MOD_PATH tree: <modules-dir>/lib/modules/<release>
#
# What it does to the image:
#   - grows it (the stock one is full; its grow-at-boot step needs a real partition)
#   - adds leste-overlay/ (OpenRC scripts for usb0 + the N9 charger daemon)
#   - adds this kernel's modules
#   - replaces the SSH host keys (the published ones are the same in every copy)
#   - adds your SSH public key to root, and sets a random root password that is
#     written to <out.ext4>.root-password (mode 600)
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
XZ="${1:?image .img.xz}"; MODS="${2:?modules dir}"; OUT="${3:?output .ext4}"; SIZE="${4:-3072}"
PUB="${SSH_PUBKEY:-$HOME/.ssh/id_ed25519.pub}"
for t in xz e2fsck resize2fs debugfs ssh-keygen python3 openssl; do command -v $t >/dev/null || { echo "missing $t" >&2; exit 1; }; done
REL="$(ls "$MODS/lib/modules" | head -1)"; [ -n "$REL" ] || { echo "no modules in $MODS" >&2; exit 1; }

W="$(mktemp -d "${TMPDIR:-/tmp}/leste-prep.XXXXXX")"; trap 'rm -rf "$W"' EXIT
echo ">> unpack"; xz -dc "$XZ" > "$OUT"
echo ">> grow to ${SIZE} MiB"
truncate -s "${SIZE}M" "$OUT"
e2fsck -fy "$OUT" >/dev/null || [ $? -le 1 ]
resize2fs "$OUT" >/dev/null 2>&1

S="$W/stage"; mkdir -p "$S/etc/ssh" "$S/root/.ssh" "$S/lib/modules"
cp -a "$HERE/leste-overlay/." "$S/"
cp -a "$MODS/lib/modules/$REL" "$S/lib/modules/$REL"
rm -f "$S/lib/modules/$REL/build" "$S/lib/modules/$REL/source"

echo ">> new SSH host keys"
for t in rsa ecdsa ed25519; do ssh-keygen -q -N '' -t "$t" -f "$S/etc/ssh/ssh_host_${t}_key" -C "n9-leste"; done
if [ -f "$PUB" ]; then cp "$PUB" "$S/root/.ssh/authorized_keys"; chmod 600 "$S/root/.ssh/authorized_keys"; else echo "(no $PUB, key login not set up)"; fi

echo ">> root password"
PW="$(openssl rand -base64 18 | tr -d '/+=' | cut -c1-16)"
HASH="$(openssl passwd -6 "$PW")"
debugfs -R "cat /etc/shadow" "$OUT" 2>/dev/null > "$W/shadow"
python3 -I - "$W/shadow" "$HASH" <<'E'
import sys
p,h=sys.argv[1],sys.argv[2]
out=[]
for l in open(p).read().splitlines():
    f=l.split(':')
    if f[0]=='root': f[1]=h
    out.append(':'.join(f))
open(p,'w').write('\n'.join(out)+'\n')
E
mkdir -p "$S/etc"; install -m 640 "$W/shadow" "$S/etc/shadow"
(umask 077; echo "$PW" > "$OUT.root-password")

echo ">> write into image"
python3 -I - "$S" "$W/cmds" <<'E'
import os,sys,stat
S,C=sys.argv[1],sys.argv[2]
o=[]
def q(p): return p if ' ' not in p else '"%s"'%p
for d,dn,fn in os.walk(S):
    dn.sort(); fn.sort()
    rel='/'+os.path.relpath(d,S) if d!=S else '/'
    if rel!='/':
        o.append('mkdir %s'%q(rel))
        o.append('sif %s uid 0'%q(rel)); o.append('sif %s gid 0'%q(rel))
    o.append('cd %s'%q(rel))
    for f in fn:
        p=os.path.join(d,f); st=os.lstat(p)
        if stat.S_ISLNK(st.st_mode):
            o.append('rm %s'%q(f)); o.append('symlink %s %s'%(q(f),os.readlink(p)))
            continue
        mode=0o100000|(st.st_mode&0o7777)
        o.append('rm %s'%q(f)); o.append('write %s %s'%(q(p),q(f)))
        o.append('sif %s mode 0%o'%(q(f),mode))
        o.append('sif %s uid 0'%q(f)); o.append('sif %s gid 0'%q(f))
open(C,'w').write('\n'.join(o)+'\n')
print(len(o),'debugfs commands')
E
# Leste's connection manager fights n9-wifi over wpa_supplicant
echo "rm /etc/runlevels/default/icd2" >> "$W/cmds"
debugfs -w -f "$W/cmds" "$OUT" > "$W/debugfs.log" 2>&1 || true
grep -i -E "fail|no space|error" "$W/debugfs.log" | grep -v -i "File not found\|already exists" | head -5 || true
e2fsck -fn "$OUT" 2>&1 | tail -3
echo ">> done: $OUT  (root password in $OUT.root-password)"
