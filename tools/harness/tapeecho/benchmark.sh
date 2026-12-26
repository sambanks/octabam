#!/usr/bin/env bash
# Leave the generated audio, temporary code and reports together outside git.
set -euo pipefail
unset PYTHONOPTIMIZE  # the checks use Python assertions
cd "$(dirname "$0")"
oracle="$(cd ../../../modules/tapeecho && pwd)"
out="$(mktemp -d "${TMPDIR:-/tmp}/tapeecho.XXXXXXXX")"
echo "Results in $out"
cc -O3 -Wall -Wextra -std=c11 -DTE_HOST=1 -fwrapv -fPIC -shared -I"$oracle" \
    probe.c "$oracle/cpu.c" -lm -o "$out/probe.so"
export TAPE_RESULTS="$out"
for step in study verify cases audition; do
    python3 -B "$step.py"
done
