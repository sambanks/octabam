#!/usr/bin/env python3
"""DELAY PINGPONG gate (cross-feed and input slide).

Static checks (menu entry, X is a 128-count knob, poke/detour shape, blend
coefficients), then tools/harness/delay_pingpong_probe.cpp: the complete stock
routine from 0x400031a0 over eight tracks under the CPU + eDMA model, patched
image against stock image. X=0 / 64 are bit-identical to stock OFF / ON;
X=1..63 (1 included: no stored-1-as-ON rule) is the cross blend of stock OFF;
X>64 keeps the dry output of stock ON and writes the slid input.
Then eight tracks at eight X values at once, each bit-identical to the same track with
every track at its X; X = 128..255 (a byte past the knob's range), each finishing with no
sample at full scale and no peak past 1.5x that of X & 127; and the cost: instructions per
frame of the whole routine at eight tracks, patched against stock, held to CEILING (the
measured worst case of each X range), so growth fails.
"""
import json, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import toolpath  # noqa: E402,F401
from remix import registry  # noqa: E402

FAILS = 0

# Extra instructions per frame over stock, whole routine, eight tracks: the measured worst
# case of each X range. Raise one only with the new measurement in the commit.
CEILING = {'none': 128, 'x0': 184, 'blend': 1800, 'x64': 208, 'slide': 1352}

def check(name, ok, detail=''):
    global FAILS
    FAILS += not ok
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f': {detail}' if detail else ''), flush=True)

def frac(a, b):  # EMAC fractional 32x32 -> 32 (truncating), as hook.s computes
    return (a * b) >> 31

def blend(l, r, v):
    cb = v << 25
    ca = 0x80000000 - cb
    s = lambda x: x - (1 << 32) if x >= 1 << 31 else x
    return frac(s(ca), l) + frac(s(cb), r), frac(s(ca), r) + frac(s(cb), l)

def main():
    mod = registry.by_key('DELAY PINGPONG')
    x = mod.params[6]
    check('X is slot 6, a 0..127 knob', x.name == b'X' and x.count == 128)
    check('all twelve slots active', all(p.active for p in mod.params))
    check('replaces stock DELAY (id 8)', mod.menu.fx2_id == 8 and mod.menu.replaces == 'DELAY')
    d = {x.site: x for x in mod.detours}
    check('no pokes; three detours', not mod.pokes and sorted(d) == [0x4000365c, 0x40003704, 0x4000372e])
    check('X test detour covers tst.b / lea / beq', d[0x4000365c].expect.hex() == '4a154be800a06746')
    check('cross detour replays the displaced pair', d[0x40003704].expect.hex() == '226f0060282f0034')
    check('mix detour replays the displaced wet-buffer load', d[0x4000372e].expect.hex() == '2079800000e8')
    ok = True
    for v in range(1, 64):
        for l, r in ((0x40000000, 0), (0, 0x40000000), (0x12345678, -0x23456789)):
            a, b = blend(l, r, v)
            ok &= abs(a - ((l * (64 - v) + r * v) >> 6)) <= 2 and abs(b - ((r * (64 - v) + l * v) >> 6)) <= 2
    check('blend 1..63 follows (1-v/64)*own + v/64*other within 2 LSB', ok)
    # The complete stock routine, patched image against stock image, under the port's CPU + eDMA model.
    for need in ('out/mainos_bus.bin', 'out/platform/runtime.raw', 'out/raw/section_3_MAIN_OS.bin'):
        if not (ROOT / need).is_file():
            raise RuntimeError(f'missing {need}; run make bus REMIX=delay-pingpong')
    def sh(args):
        r = subprocess.run([str(a) for a in args], cwd=ROOT, capture_output=True, text=True)
        if r.returncode:
            print(r.stdout[-3000:], r.stderr[-3000:])
        return r
    cache = ROOT / 'out/emu/CMakeCache.txt'
    if not cache.is_file():
        sh(['cmake', '--fresh', '-S', 'tools/emu/ot_emu', '-B', 'out/emu'])
    b = sh(['cmake', '--build', 'out/emu', '--target', 'ot_delay_pingpong_test', '-j8'])
    check('probe builds', b.returncode == 0)
    if b.returncode == 0:
        layout = json.loads((ROOT / 'out/platform/layout.json').read_text())
        r = sh(['out/emu/ot_delay_pingpong_test', 'out/mainos_bus.bin', 'out/platform/runtime.raw',
                f'{layout["base"]:x}', 'out/raw/section_3_MAIN_OS.bin'])
        print(r.stdout, end='')
        noise = ('write16@', 'read16@', 'write32@', 'read32@', 'updateClock@', 'write8@', 'read8@')
        errs = [l for l in r.stderr.splitlines() if l.strip() and not l.startswith(noise)]
        for l in errs[-20:]:
            print('   ', l)
        check('stock comparison and blend', r.returncode == 0)
        args = ['out/emu/ot_delay_pingpong_test', 'out/mainos_bus.bin', 'out/platform/runtime.raw',
                f'{layout["base"]:x}', 'out/raw/section_3_MAIN_OS.bin']
        m = sh(args + ['--mixed'])
        for l in m.stdout.splitlines():
            if l.startswith('  ['):
                print(l)
        check('mixed X: each track equals its single-X run', m.returncode == 0)
        o = sh(args + ['--robust'])
        summary = [l.strip() for l in o.stdout.splitlines() if l.strip().startswith('summary over X=128..255')]
        check('X 128..255 (past the knob) finish bounded: no full scale, peak within 1.5x of X & 127',
              o.returncode == 0 and len(summary) == 1, summary[0] if summary else 'no summary line')
        c = sh(args + ['--cost'])
        extra = {}
        for l in c.stdout.splitlines():
            if l.startswith('COST '):
                _, key, stock, patched = l.split()
                extra[key] = max(extra.get(key, 0), int(patched) - int(stock))
            elif not l.startswith(noise):
                print('   ', l)
        check('cost measured for every X range', c.returncode == 0 and set(extra) == set(CEILING), str(sorted(extra)))
        for key, ceil in CEILING.items():
            if key in extra:
                check(f'cost {key}: +{extra[key]} instructions a frame over stock, ceiling +{ceil}', extra[key] <= ceil)
    print(f'\n{FAILS} failure(s)' if FAILS else '\nOK: DELAY PINGPONG gates passed; hardware listening still required')
    return int(bool(FAILS))

if __name__ == '__main__':
    raise SystemExit(main())
