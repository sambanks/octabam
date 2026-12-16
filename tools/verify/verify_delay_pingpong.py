#!/usr/bin/env python3
"""DELAY PINGPONG gate (signed X: OFF, ON, slide and cross blend).

X is one stored byte shown as -64..+63 (modules/delay-pingpong/x_curve.py): 0 and 1 are stock
OFF and ON, 2..63 slide the input, 64..127 (shown -64..-1) blend on the curve, and FUNC + turn
walks the curve's stops.

Static checks (menu entry, X's three descriptor words, the detours, the table against
x_curve.py), the panel under the emulator (X's formatter prints every stored byte signed, the
widget prints shown + 64 back as the shown value, the turn handler steps the shown value one a
detent and seven pushed, held to -64..63, and with FUNC held walks the stops), then tools/harness/delay_pingpong_probe.cpp: the complete stock routine from
0x400031a0 over eight tracks under the CPU + eDMA model, patched image against stock image.
Stored 0 / 1 are bit-identical to stock OFF / ON; 64..127 are the cross blend of stock OFF at
the curve's b; 2..63 keep the dry output of stock ON and write the slid input. Then eight
tracks at eight X values at once, each bit-identical to the same track with every track at its
X; bytes 128..255 (past the knob), each finishing with no sample at full scale and no peak past
1.5x that of X & 127; and the cost: instructions per frame of the whole routine at eight
tracks, patched against stock, held to CEILING (the measured worst case of each X range).
"""
import json, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import toolpath  # noqa: E402,F401
from remix import registry  # noqa: E402

FAILS = 0

# Extra instructions per frame over stock, whole routine, eight tracks: the measured worst
# case of each X range. Raise one only with the new measurement in the commit.
CEILING = {'none': 128, 'x0': 224, 'blend': 1864, 'on': 240, 'slide': 1408}

def check(name, ok, detail=''):
    global FAILS
    FAILS += not ok
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f': {detail}' if detail else ''), flush=True)

def x_curve():
    spec = __import__('importlib.util').util.spec_from_file_location(
        'x_curve', ROOT / 'modules/delay-pingpong/x_curve.py')
    m = __import__('importlib.util').util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

def panel(xc):
    """X's formatter, widget and turn handler under the emulator: the stock image booted, the
    built runtime written at its base, each routine called as the editors call it."""
    import emu_bringup as emu
    if not emu.HAVE_UNICORN:
        check('panel: unicorn present (make emu-setup)', False)
        return
    r = emu.boot()
    uc = r.uc
    layout = json.loads((ROOT / 'out/platform/layout.json').read_text())
    uc.mem_write(layout['base'], (ROOT / 'out/platform/runtime.raw').read_bytes())
    nm = subprocess.check_output(['m68k-elf-nm', str(ROOT / 'out/platform/runtime/runtime.elf')], text=True)
    sym = {l.split()[2]: int(l.split()[0], 16) for l in nm.splitlines() if len(l.split()) == 3}
    BUF = 0x47f00000
    bad = []
    for v in range(128):
        uc.mem_write(BUF, bytes(16))
        emu._call(uc, sym['dpp_xfmt'], (BUF, v))
        if emu._cstr(uc, BUF, 16) != str(xc.shown(v)):
            bad.append((v, emu._cstr(uc, BUF, 16)))
    check('panel: X prints every stored byte as its shown value (0..63, -64..-1)', not bad, str(bad[:4]))
    # The turn: stock's generic handler (0x4003240c) adds 256 a detent (x7 while the encoder is held)
    # to the encoder's tally and steps once per step size; set both, and the held flag, per call.
    ENC = 0
    tally, step = 0x46c7d244 + 20 * ENC, 0x46c7dede + 20 * ENC + 8
    held = 0x46c7d8ee + 24 * (0x38 + ENC)
    FUNC_HELD, FUNC_ENC_OFF = 0x46c7dd26, 0x800000a0
    def turn(v, detents, pushed=False, func=False, func_off=False):
        uc.mem_write(tally, (0).to_bytes(4, 'big'))
        uc.mem_write(step, (256).to_bytes(4, 'big'))
        uc.mem_write(held, (1 if pushed else 0).to_bytes(4, 'big'))
        uc.mem_write(FUNC_HELD, (1 if func else 0).to_bytes(4, 'big'))
        uc.mem_write(FUNC_ENC_OFF, (1 if func_off else 0).to_bytes(4, 'big'))
        emu._call(uc, sym['dpp_xknob'], (ENC, detents, v))
        return uc.reg_read(emu.UC_M68K_REG_D0) & 0xffffffff
    bad = []
    for v in range(128):
        for d, pushed in ((1, False), (-1, False), (1, True), (-1, True), (3, False)):
            want = max(-64, min(63, xc.shown(v) + d * (7 if pushed else 1))) & 127
            got = turn(v, d, pushed)
            if got != want:
                bad.append((v, d, pushed, got, want))
    check('panel: a turn steps the shown value (1 a detent, 7 pushed), held to -64..63, stored back',
          not bad, str(bad[:4]))
    bad = []
    for v in range(128):
        for d in (1, -1, 2, -3, 12, -12):
            want = xc.func_turn(xc.shown(v), d) & 127
            got = turn(v, d, func=True)
            if got != want:
                bad.append((xc.shown(v), d, xc.shown(got), xc.shown(want)))
        if turn(v, 1, func=True, func_off=True) != max(-64, min(63, xc.shown(v) + 1)) & 127:
            bad.append((xc.shown(v), 'func with PERSONALIZE off'))
    check('panel: FUNC + turn walks the stops one a detent, and stays past the ends; PERSONALIZE off turns plainly',
          not bad, str(bad[:4]))
    walk, v = [], 64
    for _ in range(14):
        walk.append(xc.shown(v)); v = turn(v, 1, func=True)
    check('panel: FUNC + turn right from -64 visits every stop in order', walk[:12] == list(xc.STOPS)
          and walk[12:] == [63, 63], str(walk))
    turn(0, 0)                       # FUNC released for the walk below
    walk, v = [], 64                 # shown -64
    for _ in range(130):
        walk.append(xc.shown(v)); v = turn(v, 1)
    check('panel: turning right walks -64, -63 .. -1, 0, 1, 2 .. 63 and stops',
          walk[:128] == list(range(-64, 64)) and set(walk[128:]) == {63}, str(walk[60:70]))
    # The widget: the FX SETUP loop calls it with (where, row, slot, value, flags, formatter A, ...) and
    # the knob widget prints the value through that formatter. dpp_xwidget hands it shown + 64 and
    # dpp_xfmt64; so dpp_xfmt64 must print every shown + 64 as the shown value.
    bad = []
    for p in range(128):
        uc.mem_write(BUF, bytes(16))
        emu._call(uc, sym['dpp_xfmt64'], (BUF, p))
        if emu._cstr(uc, BUF, 16) != str(p - 64):
            bad.append((p, emu._cstr(uc, BUF, 16)))
    check('panel: the widget prints shown + 64 back as the shown value', not bad, str(bad[:4]))
    code = bytes(uc.mem_read(sym['dpp_xwidget'], 26)).hex()
    lea = (sym['dpp_xfmt64'] - (sym['dpp_xwidget'] + 12 + 2)) & 0xffff
    want = ('202f0010' '7240' 'b380' '2f400010'          # value ^= 64 (shown + 64)
            f'41fa{lea:04x}' '2f480018'                   # formatter argument := dpp_xfmt64
            '4ef9400479b4')                               # stock's knob widget
    check('panel: the widget rewrites the value (shown + 64) and the formatter (dpp_xfmt64), then the knob widget',
          code == want, code)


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
    xd = {p_: getattr(x, p_) for p_ in ('formatter_word', 'widget_word', 'word_12a')}
    check("X's slot: dpp_xfmt, dpp_xwidget, dpp_xknob", xd == {'formatter_word': ('dpp', 'dpp_xfmt'),
          'widget_word': ('dpp', 'dpp_xwidget'), 'word_12a': ('dpp', 'dpp_xknob')}, str(xd))
    xc = x_curve()
    t = xc.hook_table()
    check('hook.s table is x_curve.py (64 entries)', t == xc.table(), f'{len(t)} entries')
    hs = xc.HOOK.read_text()
    stops = hs[hs.index('dpp_xstops:'):hs.index('dpp_xstops_end:')].split('.long', 1)[1].split('\n')[0]
    check("hook.s FUNC stops are x_curve.py's STOPS", tuple(int(v) for v in stops.split(',')) == xc.STOPS
          and f'DPP_NSTOPS, {len(xc.STOPS)}' in hs, stops.strip())
    bs = [xc.blend(k) for k in range(1, 65)]
    check('curve: -1 is the swapped mirror of -64; -32 is mono; b rises every step',
          abs(bs[0] + bs[63] - 1) < 1e-12 and abs(bs[31] - 0.5) < 1e-12 and all(a < b for a, b in zip(bs, bs[1:])))
    st = [abs(xc.c(64 * b) - xc.c(64 * a)) for a, b in zip(bs, bs[1:])]     # dB steps, k 1..64
    check(f'curve: the steps grow from {xc.SLOPE_DB} dB at each end to the largest beside -32',
          all(a < b for a, b in zip(st[:31], st[1:31])) and all(a > b for a, b in zip(st[31:], st[32:]))
          and abs(st[0] - xc.SLOPE_DB) < 0.01 and abs(st[-1] - xc.SLOPE_DB * 31 / 32) < 0.02,
          f'{st[0]:.2f} .. {max(st):.2f} .. {st[-1]:.2f} dB')
    # The complete stock routine, patched image against stock image, under the port's CPU + eDMA model.
    for need in ('out/mainos_bus.bin', 'out/platform/runtime.raw', 'out/raw/section_3_MAIN_OS.bin'):
        if not (ROOT / need).is_file():
            raise RuntimeError(f'missing {need}; run make bus REMIX=delay-pingpong')
    def sh(args):
        r = subprocess.run([str(a) for a in args], cwd=ROOT, capture_output=True, text=True)
        if r.returncode:
            print(r.stdout[-3000:], r.stderr[-3000:])
        return r
    panel(xc)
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
        check('stock comparison, slide and blend', r.returncode == 0)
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
    print(f'\n{FAILS} failure(s)' if FAILS else '\nOK: DELAY PINGPONG gates passed')
    return int(bool(FAILS))

if __name__ == '__main__':
    raise SystemExit(main())
