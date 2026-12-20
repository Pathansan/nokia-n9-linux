#!/bin/bash
# n9-shell build helper (SteamOS has no make).  Usage: ./build.sh test|stage|package
set -e
cd "$(dirname "$0")"
VERSION=$(python3 -I -c "import re;print(re.search(r'\"(.+)\"',open('n9shell/__init__.py').read().split('__version__')[1]).group(1))")
OVERLAY=../leste-overlay
clean() { find . "$OVERLAY/usr/local/lib" -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true; }
case "${1:-test}" in
  test)    python3 -I -m compileall -q n9shell tests >/dev/null; clean
           dbus-run-session -- python3 -I tests/test_services.py; clean ;;
  stage)   "$0" test
           rm -rf "$OVERLAY/usr/local/lib/n9shell"; mkdir -p "$OVERLAY/usr/local/lib"
           cp -r n9shell "$OVERLAY/usr/local/lib/n9shell"; clean
           echo "staged n9shell $VERSION into $OVERLAY/usr/local/lib/n9shell" ;;
  package) "$0" stage
           mkdir -p ../out; tar -C "$OVERLAY" -czf "../out/n9-shell-$VERSION.tar.gz" usr/local/lib/n9shell
           echo "../out/n9-shell-$VERSION.tar.gz" ;;
  *) echo "usage: $0 test|stage|package"; exit 1 ;;
esac
