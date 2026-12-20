#!/usr/bin/env bash
# Brings a Linux tree to the current patches/nokia-n9-display-touch.patch:
# applies it, or first takes an older version of it back out.
#
#   tools/apply-kernel-patch.sh <linux-src>
#
# The older version comes from the copy left in the tree by the last run or,
# failing that, from this repo's history. Changes of your own are never thrown
# away: if nothing fits, it stops and the tree stays as it was.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
K="${1:?usage: $0 <linux-src>}"
REL=patches/nokia-n9-display-touch.patch
NEW="$HERE/$REL"
[ -f "$K/Makefile" ] && [ -d "$K/.git" ] || { echo "not a kernel git tree: $K" >&2; exit 1; }
USED="$K/.git/n9-applied.patch"
fits() { git -C "$K" apply "$@" >/dev/null 2>&1; }

if fits --reverse --check "$NEW"; then
  echo "Patch already applied: $REL"
  cp "$NEW" "$USED"; exit 0
fi
if fits --check "$NEW"; then
  git -C "$K" apply "$NEW"; cp "$NEW" "$USED"
  echo "Applied: $REL"; exit 0
fi

T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
old=
if [ -s "$USED" ] && fits --reverse --check "$USED"; then
  old="$USED"
else
  # safe.directory: in the build container the repo may belong to another user
  for c in $(git -c safe.directory='*' -C "$HERE" log --format=%H -- "$REL" 2>/dev/null); do
    git -c safe.directory='*' -C "$HERE" show "$c:$REL" > "$T/old.patch" 2>/dev/null || continue
    if fits --reverse --check "$T/old.patch"; then old="$T/old.patch"; echo "The tree has the version of $(git -c safe.directory='*' -C "$HERE" log -1 --format='%h, %as' "$c")"; break; fi
  done
fi
[ -n "$old" ] || { echo "STOP: $REL does not fit $K and no older version of it was found there (changes of your own?). Nothing was changed." >&2; exit 1; }
git -C "$K" apply --reverse "$old"
if ! fits --check "$NEW"; then
  git -C "$K" apply "$old"
  echo "STOP: $REL does not fit $K. The older version was put back." >&2; exit 1
fi
git -C "$K" apply "$NEW"; cp "$NEW" "$USED"
echo "Replaced an older version: $REL"
