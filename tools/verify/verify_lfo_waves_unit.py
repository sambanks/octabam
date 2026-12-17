#!/usr/bin/env python3
"""LFO WAVES' unit.s on its own under Unicorn: every handler's output against
the integer model (modules/lfo-waves/lfo_waves_ref.py), the registers a
handler must leave alone, the formatter's two ways out, and the icon data.

    python3 tools/verify/verify_lfo_waves_unit.py

unit.s is assembled and linked at a scratch address; no OS image, project or
boot is used. A handler is entered as the engines enter it (a0 = a 28-byte
state record, d0 = the restart flag, the engine's two stack arguments above
the return address) and must return with d2-d7, a2-a6 and the stack as they
were, having written nothing in the record but what its waveform owns.
  1. SIN and the + and - of TRI, SIN, SAW and SQR: over the cycle (every
     1021st phase, the phases round the quarter points, the two rests) the
     output is the model's, to the bit. SIN, +SIN and -SIN stay within 0.2 %
     of full scale of a float sine; a + shape runs exactly 0..0x800000 and
     a - shape 0..-0x800000.
  2. +RND, -RND and SRND: three LFOs' worth of passes (a free run with its
     wraps, a restart in mid step, a run into a rest on 0x800000 and on
     0x400000) leave the output, the step and the generator's two words as
     the model's after every pass; +RND and -RND keep to their side, and
     SRND never moves between two passes by more than a step's slope allows.
  3. The formatter: 19..30 leave for sprintf with the caller's buffer and
     the value's label as the format; -1, 0, 18, 31 and 127 leave for
     stock's next instruction (0x4003be52) with d0 the value and d1 19.
  4. The icons: lw_icons is stock's 19 records then the module's twelve;
     each of those is 17 x 9 with stock's all-set mask and a pixel in every
     column, is the picture drawn in unit.s's comment above its columns,
     keeps to the top five rows for a + shape and the bottom five for a -
     one, and a - icon is its + twin upside down.
  5. The manual's diagram (docs/site/img/lfo-waves/waves.svg) is what
     tools/site/gen_lfo_waves_diagram.py draws from the model now.

Control: a handler entered on another's phase (+TRI's model against +SQR's
handler) must fail check 1's comparison.

SKIPs without unicorn or the m68k binutils. What it cannot see: that the
engines reach these handlers, the labels and icons as the page draws them,
a project load (verify_lfo_waves, under the port); the sound.
"""
import math
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401
import gatekit  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "modules/lfo-waves"), str(ROOT / "tools/site")]
import gen_lfo_waves_diagram as diagram  # noqa: E402
import lfo_waves_ref as ref  # noqa: E402
from lfo_waves_ref import FULL, HALF  # noqa: E402

try:
    from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
    from unicorn import m68k_const as M
except ImportError:
    print("  [SKIP] verify_lfo_waves_unit: no unicorn (the .venv: make emu-setup)")
    sys.exit(0)

SRC = ROOT / "modules/lfo-waves/unit.s"
AT = 0x40300000                 # the unit, linked here
STATE = 0x40320000              # the LFO's state record
STACK = 0x40330000
STOP = 0x40340000               # a handler's return address
SPRINTF, STOCK_FORMAT = 0x40013a08, 0x4003be52
STOCK_ICONS, DESIGN_ICONS, MASK = 0x400bde5a, 0x400bb9d0, 0x400c5656
KEPT = {**{f"d{n}": getattr(M, f"UC_M68K_REG_D{n}") for n in range(2, 8)},
        **{f"a{n}": getattr(M, f"UC_M68K_REG_A{n}") for n in range(2, 7)}}
GUARD = bytes(range(0xa0, 0xa0 + 28))                  # round the record: a handler writes inside it only
ROWS = {1: 0x0f800000, -1: 0xf8000000, 0: 0xff800000}  # an icon's rows by side: bit 23 the top row, bit 31 the bottom

GATE = gatekit.Gate()
check = GATE.check


def assemble(d):
    d = pathlib.Path(d)
    o, e, b = d / "u.o", d / "u.elf", d / "u.bin"
    subprocess.run(["m68k-elf-as", "-mcpu=54455", "-o", str(o), str(SRC)], check=True)
    subprocess.run(["m68k-elf-ld", "-N", "-Ttext", hex(AT), "-e", "lw_format", "-o", str(e), str(o)],
                   check=True, capture_output=True)
    subprocess.run(["m68k-elf-objcopy", "-O", "binary", str(e), str(b)], check=True)
    nm = subprocess.check_output(["m68k-elf-nm", str(e)], text=True)
    return b.read_bytes(), {ln.split()[2]: int(ln.split()[0], 16) for ln in nm.splitlines() if len(ln.split()) == 3}


class Unit:
    def __init__(self, code, syms):
        self.code, self.syms = code, syms
        uc = self.uc = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
        uc.ctl_set_cpu_model(M.UC_CPU_M68K_CFV4E)
        uc.mem_map(AT, STOP + 0x1000 - AT)              # the unit, the record, the stack, the return address
        for stock in (SPRINTF, STOCK_FORMAT):
            uc.mem_map(stock & ~0xfff, 0x1000)
        uc.mem_write(AT, code)
        self.left = None
        for stop in (STOP, SPRINTF, STOCK_FORMAT):
            uc.hook_add(UC_HOOK_CODE, self._stop, begin=stop, end=stop)

    def _stop(self, uc, addr, _size, _data):
        self.left = addr
        uc.emu_stop()

    def long(self, at):
        return struct.unpack(">I", self.uc.mem_read(at, 4))[0]

    def enter(self, symbol, stack, d0=0, a0=0):
        """Run from `symbol` with `stack` (longs, the return address first) until it leaves -> where it left."""
        uc = self.uc
        sp = STACK - 4 * len(stack)
        uc.mem_write(sp, struct.pack(f">{len(stack)}I", *(v & 0xffffffff for v in stack)))
        uc.reg_write(M.UC_M68K_REG_SR, 0x2000)          # supervisor first: a7 written after it is the stack in use
        for n, reg in enumerate(KEPT.values()):
            uc.reg_write(reg, 0x5a000000 + n)
        uc.reg_write(M.UC_M68K_REG_D0, d0 & 0xffffffff)
        uc.reg_write(M.UC_M68K_REG_D1, 0xdeadbeef)
        uc.reg_write(M.UC_M68K_REG_A0, a0)
        uc.reg_write(M.UC_M68K_REG_A1, 0xdeadbeef)
        uc.reg_write(M.UC_M68K_REG_A7, sp)
        self.left = None
        uc.emu_start(self.syms[symbol], 0, count=10_000)
        return self.left

    def kept(self):
        """The names of the registers a handler must keep that it changed."""
        return [name for n, (name, reg) in enumerate(KEPT.items()) if self.uc.reg_read(reg) != 0x5a000000 + n]

    def handler(self, name, state, restart=False):
        """One pass of waveform `name` over `state` -> (the State the handler left, what it broke)."""
        uc = self.uc
        record = struct.pack(">7I", state.phase, state.out & 0xffffffff, 0x11111111, state.step, state.last, state.before, 0x22222222)
        uc.mem_write(STATE - 28, GUARD + record + GUARD)
        left = self.enter(ref.SYMBOLS[name], [STOP, 0x1234, 7], d0=1 if restart else 0, a0=STATE)
        after = bytes(uc.mem_read(STATE - 28, 84))
        p, out, used, step, last, before, acc = struct.unpack(">7I", after[28:56])
        broke = self.kept()
        if left != STOP:
            broke.append(f"left at {left}")
        if uc.reg_read(M.UC_M68K_REG_A7) != STACK - 8:
            broke.append("the stack")
        if after[:28] != GUARD or after[56:] != GUARD or (p, used, acc) != (state.phase, 0x11111111, 0x22222222):
            broke.append("bytes of the record that are not its own")
        return ref.State(p, out - (1 << 32) if out & 0x80000000 else out, step, last, before), broke


def shapes(unit):
    quarter = HALF // 2
    phases = sorted(set(range(0, FULL, 1021)) | {q + d for q in (0, quarter, HALF, HALF + quarter, FULL) for d in (-2, -1, 0, 1, 2)
                                                  if 0 <= q + d <= FULL})
    for name in (n for n in ref.WAVES if n not in ref.RANDOM):
        wrong, broke, outs, off = [], set(), [], 0.0
        for p in phases:
            got, b = unit.handler(name, ref.State(phase=p, out=0x7777, step=3, last=5, before=6))
            broke |= set(b)
            if (got.step, got.last, got.before) != (3, 5, 6):
                broke.add("RND's words")
            want = ref.shape(name, p)
            if got.out != want:
                wrong.append((p, got.out, want))
            outs.append(got.out)
            if name == "SIN":
                off = max(off, abs(got.out - FULL * math.sin(2 * math.pi * p / FULL)))
            elif name[1:] == "SIN":
                off = max(off, abs(got.out - ref.side(name) * FULL * (1 - math.cos(2 * math.pi * p / FULL)) / 2))
        check(f"{name} is the model's at {len(phases)} phases", not wrong,
              "; ".join(f"phase {p:#x}: {g:#x}, want {w:#x}" for p, g, w in wrong[:3]))
        check(f"{name} keeps the registers, the stack and the rest of the record", not broke, ", ".join(sorted(broke)))
        if name.endswith("SIN"):
            check(f"{name} is a sine within 0.2 % of full scale", off <= 0.002 * FULL, f"{100 * off / FULL:.3f} %")
        if ref.side(name):
            ends = (0, FULL) if ref.side(name) > 0 else (-FULL, 0)
            check(f"{name} is one-sided and reaches both ends", (min(outs), max(outs)) == ends, f"{min(outs):#x}..{max(outs):#x}")
    # the control: another waveform's handler must not pass for +TRI
    miss = sum(unit.handler("+SQR", ref.State(phase=p))[0].out != ref.shape("+TRI", p) for p in phases)
    check("control: +SQR's handler is not +TRI's model", miss > len(phases) // 2, f"{miss} of {len(phases)} phases differ")


def passes():
    """(phase, restart) of the passes an LFO makes: a free run with wraps, a restart, then into each rest."""
    out, p = [], 0x12345
    for _ in range(1600):                                # free, 37 passes a step, about 2.7 cycles
        p += 0x37c1
        out.append((p % FULL, p >= FULL))
        p %= FULL
    out.append((0, True))                                # a trig in mid step
    for rest in (FULL, HALF):                            # ONE and HALF: run to the rest and stay
        p = rest - 0x60000
        while p < rest:
            out.append((p, False))
            p += 0x2f00
        out += [(rest, False)] * 5
        out.append((0, True))
    return out


def randoms(unit):
    run = passes()
    for name in ref.RANDOM:
        model = ref.State(out=0, step=0, last=0x012d3d16, before=0x29a)     # 0 stands until the first draw
        real = ref.State(**vars(model))
        wrong, broke, outs, jump = [], set(), [], 0
        for n, (p, restart) in enumerate(run):
            model.phase = real.phase = p
            before = real.out
            model.run(name, restart)
            real, b = unit.handler(name, real, restart)
            broke |= set(b)
            if vars(real) != vars(model) and len(wrong) < 3:
                wrong.append(f"pass {n} (phase {p:#x}{', restart' if restart else ''}): {vars(real)}, want {vars(model)}")
                real = ref.State(**vars(model))
            outs.append(real.out)
            if n and not restart and not run[n - 1][1]:
                jump = max(jump, abs(real.out - before))
        check(f"{name} follows the model over {len(run)} passes", not wrong, "; ".join(wrong))
        check(f"{name} keeps the registers, the stack and the rest of the record", not broke, ", ".join(sorted(broke)))
        if name == "SRND":
            # a step's line covers at most 2^24 over 2^19 of phase; the fastest pass above moves 0x37c1 of it
            slope = (1 << 24) * 0x37c1 // (1 << 19) + 0x400
            check("SRND never jumps between passes", jump <= slope, f"the largest move {jump:#x}, a step's slope allows {slope:#x}")
            check("SRND goes both ways", min(outs) < -FULL // 4 and max(outs) > FULL // 4, f"{min(outs):#x}..{max(outs):#x}")
        else:
            low, high = (0, FULL - 1) if ref.side(name) > 0 else (1 - FULL, 0)
            check(f"{name} keeps to its side", low <= min(outs) and max(outs) <= high, f"{min(outs):#x}..{max(outs):#x}")
            check(f"{name} takes many values", len(set(outs)) > 30, f"{len(set(outs))}")


def formatter(unit):
    uc = unit.uc
    out = STATE + 0x100
    ours = range(ref.FIRST, ref.FIRST + len(ref.WAVES))
    for v in (-1, 0, 18, *ours, ours[-1] + 1, 127):
        left = unit.enter("lw_format", [STOP, out, v])
        sp = uc.reg_read(M.UC_M68K_REG_A7)
        if v in ours:
            label = bytes(uc.mem_read(unit.long(sp + 8), 8)).split(b"\0")[0].decode("latin1")
            want = ref.WAVES[v - ref.FIRST]
            check(f"the formatter hands sprintf WAVE {v}'s label", (left, sp, unit.long(sp + 4), label) == (SPRINTF, STACK - 12, out, want),
                  f"left at {left and hex(left)} with {label!r}, want {want!r}")
        else:
            d0, d1 = uc.reg_read(M.UC_M68K_REG_D0), uc.reg_read(M.UC_M68K_REG_D1)
            check(f"the formatter leaves WAVE {v} to stock", (left, sp, d0, d1, unit.long(sp + 8)) == (STOCK_FORMAT, STACK - 12, v & 0xffffffff, 19, v & 0xffffffff),
                  f"left at {left and hex(left)} with d0 {d0:#x}, d1 {d1}")


def pictures():
    """{icon data label: its 17 column longs as the comment above it in unit.s draws them}."""
    out = {}
    for art, label in re.findall(r"((?:^\|       [.#]{17}\n){9})(lw_d_\w+):", SRC.read_text(), flags=re.M):
        rows = [line[8:] for line in art.splitlines()]
        out[label] = tuple(sum(1 << (23 + r) for r in range(9) if rows[r][c] == "#") for c in range(17))
    return out


def upside_down(cols):
    return tuple(sum(1 << (31 - r) for r in range(9) if c >> (23 + r) & 1) for c in cols)


def icons(unit):
    table = unit.syms["lw_icons"]
    got = [unit.long(table + 4 * i) for i in range(ref.FIRST + len(ref.WAVES))]
    stock = [STOCK_ICONS + 20 * i for i in range(11)] + [DESIGN_ICONS + 20 * i for i in range(8)]
    check("the icon table starts with stock's 19 records", got[:ref.FIRST] == stock)
    drawn, data = pictures(), {}
    for name, record in zip(ref.WAVES, got[ref.FIRST:]):
        inside = AT <= record < AT + len(unit.code) - 20
        w, h, n, at, mask = struct.unpack(">5I", unit.uc.mem_read(record, 20)) if inside else (0,) * 5
        cols = data[name] = struct.unpack(">17I", unit.uc.mem_read(at, 68)) if AT <= at <= AT + len(unit.code) - 68 else ()
        label = "lw_d_" + ref.SYMBOLS[name][3:]
        ok = (w, h, n, mask, at) == (17, 9, 1, MASK, unit.syms.get(label)) and len(cols) == 17 \
            and all(c and not c & ~ROWS[ref.side(name)] for c in cols)
        check(f"{name}'s icon is 17 x 9, every column drawn, inside its rows", ok, f"record {record:#x}: {w} x {h}, mask {mask:#x}")
        check(f"{name}'s icon is the picture in unit.s's comment", cols == drawn.get(label), f"{label}: {len(drawn)} pictures read")
    twins = [n for n in ref.WAVES if ref.side(n) < 0 and data[n] != upside_down(data.get("+" + n[1:], ()))]
    check("a - icon is its + twin upside down", not twins, ", ".join(twins))


def main():
    if not shutil.which("m68k-elf-as"):
        GATE.skip("verify_lfo_waves_unit", "no m68k-elf binutils (make setup-mac / make setup-linux)")
        return 0
    with tempfile.TemporaryDirectory() as d:
        unit = Unit(*assemble(d))
    shapes(unit)
    randoms(unit)
    formatter(unit)
    icons(unit)
    check("the manual's diagram is the model's", not diagram.stale(), f"{diagram.OUT.relative_to(ROOT)}: python3 tools/site/gen_lfo_waves_diagram.py")
    print(f"verify_lfo_waves_unit: {len(GATE.fails)} failed of {GATE.checks} checks")
    return GATE.exit_code()


if __name__ == "__main__":
    sys.exit(main())
