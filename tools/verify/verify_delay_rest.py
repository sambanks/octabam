#!/usr/bin/env python3
"""DELAY REST gate: the complete stock delay routine, patched against stock, under the port's CPU + eDMA model.

Static checks (the four detours, the conflict with TAPE ECHO), then tools/harness/delay_rest_probe.cpp: the
routine from 0x400031a0 over eight tracks, frame by frame, on the patched image and on the stock image:

- no track on DELAY, and DELAY with SEND 0 from the start: audio, ring writes and state records bit-identical
  to stock over more than one ring lap, with every track resting at the end;
- DELAY fed, then shut with feedback: audio within the floor (2,048 counts, -120 dBFS) of stock, every track
  resting once its delay has died away;
- SEND opening and shutting at seeded random frames while tracks rest: audio within the floor, every track
  resting again at the end.

Check silent scan cost during the first lap. After one lap: instructions and eDMA transfers a frame of the whole routine, stock against
patched, for no DELAY, unfed DELAY (resting: no transfers) and SEND open everywhere (never resting: the
patched routine's extra instructions held to CEILING). The model moves bytes at once; it proves bytes and
order, not transfer time.
"""
import json
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import toolpath  # noqa: E402,F401
from remix import registry  # noqa: E402

FAILS = 0
# Extra instructions a frame over stock with SEND open on every track (no rest), the whole routine, eight
# tracks. Raise only with the new measurement in the commit.
CEILING_OPEN = 260
CEILING_SCAN = 1400  # added instructions across all eight tracks before rest


def check(name, ok, detail=''):
    global FAILS
    FAILS += not ok
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f': {detail}' if detail else ''), flush=True)


def sh(args):
    r = subprocess.run([str(a) for a in args], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-3000:], r.stderr[-3000:])
    return r


def main():
    remix = os.environ.get('REMIX') or (sys.argv[1] if len(sys.argv) > 1 else None)
    if remix and 'DELAY REST' not in registry.remix(remix).modules:
        print('  [SKIP] verify_delay_rest: the remix has no DELAY REST')
        return 0
    mod = registry.by_key('DELAY REST')
    d = {x.site: x for x in mod.detours}
    check('four detours: track 0 read, next read, the seam, the ring write',
          sorted(d) == [0x4000332a, 0x400035b2, 0x4000362a, 0x4000377a])
    check('conflicts with TAPE ECHO', 'TAPE ECHO' in {k for k, _ in mod.conflicts})
    for need in ('out/mainos_bus.bin', 'out/platform/runtime.raw', 'out/raw/section_3_MAIN_OS.bin'):
        if not (ROOT / need).is_file():
            raise RuntimeError(f'missing {need}; run make bus REMIX=test/delay-rest')
    nm = sh(['m68k-elf-nm', ROOT / 'out/platform/runtime/runtime.elf'])
    sym = {l.split()[2]: int(l.split()[0], 16) for l in nm.stdout.splitlines() if len(l.split()) == 3}
    check('drest_state is in the runtime', 'drest_state' in sym)
    if 'drest_state' not in sym:
        return 1
    if not (ROOT / 'out/emu/CMakeCache.txt').is_file():
        sh(['cmake', '--fresh', '-S', 'tools/emu/ot_emu', '-B', 'out/emu'])
    b = sh(['cmake', '--build', 'out/emu', '--target', 'ot_delay_rest_test', '-j8'])
    check('probe builds', b.returncode == 0)
    if b.returncode:
        return 1
    layout = json.loads((ROOT / 'out/platform/layout.json').read_text())
    args = ['out/emu/ot_delay_rest_test', 'out/mainos_bus.bin', 'out/platform/runtime.raw', f'{layout["base"]:x}',
            'out/raw/section_3_MAIN_OS.bin', f'{sym["drest_state"]:x}']
    noise = ('write16@', 'read16@', 'write32@', 'read32@', 'updateClock@', 'write8@', 'read8@')
    r = sh(args)
    print(r.stdout, end='')
    for l in [l for l in r.stderr.splitlines() if l.strip() and not l.startswith(noise)][-20:]:
        print('   ', l)
    check('patched routine against stock', r.returncode == 0)
    c = sh(args + ['--cost'])
    first = {}
    got = {}
    for l in c.stdout.splitlines():
        if l.startswith('FIRST '):
            _, key, stock, patched = l.split()
            first[key] = int(patched) - int(stock)
        if l.startswith('COST '):
            _, key, si, pi, sm, pm = l.split()
            got[key] = (int(si), int(pi), float(sm), float(pm))
            print(f'    {key:6} stock {si} instructions, {sm} transfers; patched {pi} instructions, {pm} transfers')
    for key in ('none', 'unfed'):
        extra = first.get(key)
        check(f'{key}: first lap silent scan', extra is not None and extra <= CEILING_SCAN,
              f'{extra} extra instructions a frame, ceiling {CEILING_SCAN}')
    check('cost measured for none, unfed and open', set(got) == {'none', 'unfed', 'open'}, str(sorted(got)))
    if set(got) == {'none', 'unfed', 'open'}:
        for key in ('none', 'unfed'):
            si, pi, sm, pm = got[key]
            check(f'{key}: resting tracks start no transfer ({pm:.1f} a frame against stock {sm:.1f}) and run fewer '
                  f'instructions ({pi} against {si})', pm == 0 and sm > 0 and pi < si)
        si, pi, sm, pm = got['open']
        check(f'SEND open on every track: the same transfers ({pm:.1f}), +{pi - si} instructions a frame, ceiling '
              f'+{CEILING_OPEN}', pm == sm and pi - si <= CEILING_OPEN)
    print(f'\n{FAILS} failure(s)' if FAILS else '\nOK: DELAY REST gates passed')
    return int(bool(FAILS))


if __name__ == '__main__':
    raise SystemExit(main())
