#!/usr/bin/env python3
"""Check a 500 open / 500 muted / 500 reopened OTFX block dump.

The card fixture must put VOID on T5 with SRC=TRCK, KEY=T1 and keep T1
playing. This checks MAIN, since the stock mixer cut is after T5's DSP
readback. A silent T1 makes the result invalid.
"""

import collections
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
FIXTURE = pathlib.Path(__file__).resolve().parent / "fixtures" / "void_stockcut_otfx.bin"
sys.path.insert(0, str(ROOT / "tools/harness"))
import blockdump

if len(sys.argv) < 2:
    if not FIXTURE.is_file():
        print("  [SKIP] verify_void_stockcut_playback: no fixture "
              f"({FIXTURE.name}); pass a blockdump path or add the OTFX capture")
        sys.exit(0)
    dump = FIXTURE
else:
    dump = pathlib.Path(sys.argv[1])
log = dump.with_suffix(".log")
assert "frames run : 1500 since transport start (target 1500), run ended REACHED" in log.read_text(), "run did not reach 1500 frames"
rows = list(blockdump.read(dump))
last = max(f for d, f, ch, core, ram, w in rows if d == "<" and ram == 0x80005E60)
start = last - 1499
main = collections.defaultdict(list)
t1 = collections.defaultdict(int)
for direction, frame, channel, core, ram, words in rows:
    if direction != "<" or not start <= frame <= last:
        continue
    phase = min(2, (frame - start) // 500)
    if ram == 0x80005E60:
        main[phase].extend(
            ((words[i] << 16) | words[i + 1]) - (0x100000000 if words[i] & 0x8000 else 0)
            for i in range(0, 64, 2)
        )
    elif ram in (0x80003190, 0x80003590):
        t1[phase] = max(t1[phase], *(abs(x - 65536 if x >= 32768 else x)
                                      for x in words[:64:2]))

def fast_rms(samples):
    return math.sqrt(sum((samples[i] - samples[i - 2]) ** 2
                         for i in range(2, len(samples))) / (len(samples) - 2))

assert all(len(main[p]) == 16000 for p in range(3)), "MAIN capture incomplete"
assert all(t1[p] > 100 for p in range(3)), f"T1 was not active: {dict(t1)}"
fast = [fast_rms(main[p]) for p in range(3)]
assert fast[0] > 1e7 and fast[2] > 1e7, f"VOID did not open: {fast}"
assert fast[1] < 0.4 * min(fast[0], fast[2]), f"VOID leaked into MAIN: {fast}"
print("verify_void_stockcut_playback: PASS")
print("T1 peaks:", [t1[p] for p in range(3)])
print("MAIN fast RMS open/muted/reopen:", [round(x) for x in fast])
