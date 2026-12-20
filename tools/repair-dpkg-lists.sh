#!/bin/sh
# Rebuild missing /var/lib/dpkg/info entries (the release image lost them for
# packages late in the alphabet). Takes them from the same version's .deb;
# installed files are not touched. Runs on the phone as root.
set -u
I=/var/lib/dpkg/info; T=$(mktemp -d); cd "$T" || exit 1
chown _apt "$T" 2>/dev/null
dpkg --audit | sed -n 's/^ \([a-z0-9][^ ]*\) .*/\1/p' | sort -u > names
ok=0; bad=
while read -r p; do
	v=$(dpkg-query -W -f '${Version}' "$p" 2>/dev/null); a=$(dpkg-query -W -f '${Architecture}' "$p" 2>/dev/null); s=$(dpkg-query -W -f '${Multi-Arch}' "$p" 2>/dev/null)
	apt-get download -q "${p%%:*}=$v" >/dev/null 2>&1
	d=$(ls "${p%%:*}"_*.deb 2>/dev/null | head -n 1)
	if [ -z "$d" ]; then bad="$bad $p=$v"; continue; fi
	n=${p%%:*}; [ "$s" = same ] && n=$n:$a
	mkdir c && dpkg-deb -e "$d" c
	for f in c/*; do b=${f#c/}; [ "$b" = control ] || [ -e "$I/$n.$b" ] || install -m "$(stat -c %a "$f")" "$f" "$I/$n.$b"; done
	dpkg-deb --fsys-tarfile "$d" | tar -tf - | sed 's|^\./|/|; s|/$||; s|^$|/.|' > "$I/$n.list"
	rm -rf c "$d"; ok=$((ok + 1))
done < names
echo "repaired $ok; not available:$bad"
cd / && rm -rf "$T"; sync
echo "still missing: $(dpkg --audit | grep -c '^ ')"
