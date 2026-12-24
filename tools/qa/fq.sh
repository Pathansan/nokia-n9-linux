for f in sans-serif serif monospace Arial Georgia "Courier New" "Segoe UI" emoji system-ui; do echo "$f = $(fc-match "$f")"; done
for l in en ar hi zh-cn zh-tw ja ko th ru el he; do echo "$l = $(fc-match "sans-serif:lang=$l" family) | $(fc-match "serif:lang=$l" family)"; done
for c in 4e2d 0627 0905 1f600 05d0 0e01 ac00 3042; do echo "U+$c = $(fc-match "sans-serif:charset=$c" family)"; done
