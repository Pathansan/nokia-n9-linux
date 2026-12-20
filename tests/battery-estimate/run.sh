#!/usr/bin/env bash
# Runs the battery estimate of the kernel patch (bq27xxx_ocv_step) on this
# computer against a simulated battery. The code is taken out of the patch,
# so what is tested is what is built. Needs only a C compiler.
set -euo pipefail
cd "$(dirname "$0")"
PATCH=../../patches/nokia-n9-display-touch.patch
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
sed -n '/^+.*bq27xxx_ocv_step: begin/,/^+.*bq27xxx_ocv_step: end/s/^+//p' "$PATCH" > "$T/step.h"
sed -n '/^+struct bq27xxx_ocv_state {/,/^+};/s/^+//p' "$PATCH" > "$T/state.h"
grep -A20 'ocv-capacity-table-0' "$PATCH" | grep -oE '<[0-9]+ [0-9]+>' | tr '<> ' '{},' | sed 's/$/,/' > "$T/table.h"
[ -s "$T/step.h" ] && [ -s "$T/state.h" ] && [ "$(wc -l < "$T/table.h")" = 31 ] || { echo "could not find the code in $PATCH" >&2; exit 1; }
"${CC:-cc}" -std=gnu11 -O1 -Wall -Wextra -Werror -I"$T" -o "$T/sim" sim.c -lm
"$T/sim"
