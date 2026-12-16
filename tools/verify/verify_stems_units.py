#!/usr/bin/env python3
"""STEM REC's ColdFire routines, one at a time, in Unicorn: no boot, no DSP.

    python3 tools/verify/verify_stems_units.py [test ...]

Loads the built runtime (out/platform/runtime/runtime.bin at its .text
base, inside the platform's DRAM reserve), maps the memory the routines read
(the SRAM at 0x80000000, the page holding the input ring's index, a stack),
and calls one routine with its registers set. The image's gain-table words
are deliberately not mapped: the OS reuses that RAM after the upload
(docs/firmware/STEM_REC.md 18.4), so a routine that reads them faults here.
The Unicorn is the one tools/emu/emu_bringup.py selects: the repository's
patched build, whose EMAC multiplies in fractional mode as the MCF5445x
does. The harness refuses to run when that self-test fails. Each test
compares a routine with tools/verify/stems_gain.py or a reference beside
it (git show 4d2d6456:docs/superpowers/plans/2026-10-01-stem-rec-sources.md, "Testing")."""
import pathlib
import random  # noqa: F401  (the tests that follow draw their inputs from it)
import struct
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
for p in ("tools/emu", "tools", "tools/verify"):
    sys.path.insert(0, str(ROOT / p))
import toolpath  # noqa: E402,F401
import emu_bringup  # noqa: E402  (exports LIBUNICORN_PATH before unicorn loads)
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_INTR  # noqa: E402
from unicorn import m68k_const as K  # noqa: E402
import stems_gain as sg  # noqa: E402,F401

# The constants of modules/stems/stems.s these tests depend on. Each task
# that adds one to stems.s copies its value here.
GQ_N = 4
GQ_SLOT, GQ_FRAME = 0x80, 0x400                         # stems.s: a slot is its flag, its largest gain, then 16
GQ_FLAT, GQ_BOUND, GQ_GAINS = 0, 4, 8                   # stems.s: a flat slot writes only the first gain (20.10)
GQ_BYTES = GQ_GAINS + 64                                # stems.s: a slot's bytes the mirror can write
LIM_FREE = 0x200000                                     # stems.s: gains in 0..this never limit (design 1.3)
RING_SIZE, UNCACHED = 0x800000, 0x08000000              # stems.s: the ring region; the uncached alias
ZC_SLACK, ZC_MARGIN = 2048, 512                         # stems.s: zero copy (STEM_REC.md 20.7)
SRC_BITS = 0xfff                                        # stems.s: every source (Task 8)
OUT_BITS = 0xf000                                       # stems.s: A, B, C, D left out of a mono pair
FILE_KINDS = ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "MAIN", "CUE", "AB", "CD", "A", "B", "C", "D"]
GAIN_LAG, TRACK_HALF, TRACK_DELAY = 1, 1, 0             # stems.s: staged a frame early (perf design 1.1)
IN_RING, IN_IDX = 0x80005660, 0x46104d00                # STEM_REC.md 18.7: eight frame pages, the index
IN_AB_OFF, IN_CD_OFF, IN_A_IS_LEFT = 0x80, 0x00, 1      # STEM_REC.md 18.7: within a page

RESERVE = (0x40a95000, 0x41496000)        # the platform reserve, page-aligned (docs/contributing/PLACEMENT.md)
SRAM = (0x80000000, 0x10000)
IDX_PAGE = (IN_IDX & ~0xfff, 0x1000)
TABLE = 0x400ea18a                        # X:0x6c00's words in the stock slice, 3 bytes LE (18.4)
STOP, STACK = 0x00010000, 0x00030000
fails = 0
UNITS = []


def check(label, ok, detail=""):
    global fails
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f"  {detail}" if detail else ""))
    fails += 0 if ok else 1


def unit(f):
    UNITS.append(f)
    return f


_asm_cache = {}


def assemble(src):
    """ColdFire text -> bytes, assembled as the platform assembles a DRAM
    unit (-mcpu=54455), in a private scratch directory (AGENTS.md: never a
    fixed /tmp name)."""
    if src not in _asm_cache:
        import shutil
        import tempfile
        d = pathlib.Path(tempfile.mkdtemp(prefix="stems_units_"))
        try:
            (d / "s.s").write_text(src)
            subprocess.run(["m68k-elf-as", "-mcpu=54455", "-o", str(d / "s.o"), str(d / "s.s")], check=True)
            subprocess.run(["m68k-elf-objcopy", "-O", "binary", "-j", ".text", str(d / "s.o"), str(d / "s.bin")],
                           check=True)
            _asm_cache[src] = (d / "s.bin").read_bytes()
        finally:
            shutil.rmtree(d, ignore_errors=True)
    return _asm_cache[src]


class Rt:
    REGS = {**{f"d{i}": getattr(K, f"UC_M68K_REG_D{i}") for i in range(8)},
            **{f"a{i}": getattr(K, f"UC_M68K_REG_A{i}") for i in range(7)}}

    def __init__(self):
        ok, why = emu_bringup.emac_selftest()
        if not ok:
            sys.exit(f"the EMAC self-test fails ({why}): run scripts/build_unicorn.sh (plan Task 4b)")
        rt = ROOT / "out/platform/runtime"
        nm = subprocess.check_output(["m68k-elf-nm", str(rt / "runtime.elf")], text=True)
        self.s = {f[2]: int(f[0], 16) for f in (line.split() for line in nm.splitlines()) if len(f) == 3}
        hdr = subprocess.check_output(["m68k-elf-objdump", "-h", str(rt / "runtime.elf")], text=True)
        base = int(next(line.split()[3] for line in hdr.splitlines()
                        if len(line.split()) > 3 and line.split()[1] == ".text"), 16)
        self.uc = uc = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
        uc.ctl_set_cpu_model(K.UC_CPU_M68K_CFV4E)
        uc.mem_map(RESERVE[0], RESERVE[1] - RESERVE[0])
        uc.mem_write(base, (rt / "runtime.bin").read_bytes())
        uc.mem_map(*SRAM)
        uc.mem_map(*IDX_PAGE)
        uc.mem_map(STOP & ~0xfff, STACK - (STOP & ~0xfff))
        img = (ROOT / "out/raw/section_3_MAIN_OS.bin").read_bytes()
        t0 = TABLE - 0x40000400
        self.table = [int.from_bytes(img[t0 + 3 * i:t0 + 3 * i + 3], "little") for i in range(258)]
        uc.reg_write(K.UC_M68K_REG_SR, 0x2700)
        self.trap = None
        uc.hook_add(UC_HOOK_INTR, self._on_intr)

    def _on_intr(self, uc, intno, user):
        self.trap = (intno, uc.reg_read(K.UC_M68K_REG_PC))
        uc.emu_stop()

    def _start(self, pc, until, count=2_000_000):
        """emu_start with the ISA C instructions Unicorn's CFV4E lacks (bitrev,
        byterev, ff1: vector 4) emulated by emu_bringup's shim, as the port
        runs them; any other trap is an error."""
        while True:
            self.trap = None
            self.uc.emu_start(pc, until, count=count)
            if self.trap is None:
                return
            npc = emu_bringup._isa_c_shim(self.uc, self)
            if npc is None:
                raise RuntimeError(f"trap vector {self.trap[0]} at {self.trap[1]:#x}")
            pc = npc

    def call(self, name, *args, **regs):
        """Call a routine with its registers set and its stack arguments
        (longs, the first nearest the return address), as a C caller."""
        uc = self.uc
        for r, v in regs.items():
            uc.reg_write(self.REGS[r], v & 0xffffffff)
        top = STACK - 4 * len(args)
        uc.reg_write(K.UC_M68K_REG_A7, top - 4)
        uc.mem_write(top - 4, struct.pack(f">{1 + len(args)}I", STOP, *(a & 0xffffffff for a in args)))
        self._start(self.s[name], STOP)
        assert uc.reg_read(K.UC_M68K_REG_PC) == STOP, f"{name} did not return"
        sp = uc.reg_read(K.UC_M68K_REG_A7)
        assert sp == top, f"{name}: the stack is off by {sp - top}"
        return {r: uc.reg_read(n) for r, n in self.REGS.items()}

    def wmem(self, a, b):
        self.uc.mem_write(a, bytes(b))

    def rmem(self, a, n):
        return bytes(self.uc.mem_read(a, n))

    def w32(self, a, v):
        self.wmem(a, (v & 0xffffffff).to_bytes(4, "big"))

    def r32(self, a):
        return int.from_bytes(self.rmem(a, 4), "big")

    def r32s(self, a):
        return int.from_bytes(self.rmem(a, 4), "big", signed=True)

    CODE, SAVE = 0x00020000, 0x00021000     # scratch code and its results, inside the stack's mapping

    def run(self, code):
        self.uc.mem_write(self.CODE, code)
        self._start(self.CODE, self.CODE + len(code))

    def set_emac(self, macsr, acc0, acc1, accext01):
        """The interrupted code's EMAC state, as the hook finds it: written in
        integer mode, then its MACSR."""
        self.run(assemble(f"""
        moveq   #0,%d0
        move.l  %d0,%macsr
        move.l  #{acc0:#x},%d0
        move.l  %d0,%acc0
        move.l  #{acc1:#x},%d0
        move.l  %d0,%acc1
        move.l  #{accext01:#x},%d0
        move.l  %d0,%accext01
        move.l  #{macsr:#x},%d0
        move.l  %d0,%macsr
"""))

    def get_emac(self):
        """(MACSR, ACC0, ACC1, ACCEXT01), the accumulators read in integer mode."""
        self.run(assemble(f"""
        move.l  %macsr,%d0
        move.l  %d0,{self.SAVE:#x}
        moveq   #0,%d1
        move.l  %d1,%macsr
        move.l  %acc0,%d1
        move.l  %d1,{self.SAVE + 4:#x}
        move.l  %acc1,%d1
        move.l  %d1,{self.SAVE + 8:#x}
        move.l  %accext01,%d1
        move.l  %d1,{self.SAVE + 12:#x}
        move.l  %d0,%macsr
"""))
        return tuple(self.r32(self.SAVE + 4 * i) for i in range(4))


def main():
    names = sys.argv[1:]
    rt = Rt()
    for f in UNITS:
        if not names or f.__name__ in names:
            print(f"== {f.__name__}")
            f(rt)
    print(f"verify_stems_units: {fails} failure(s)")
    return 1 if fails else 0


def layout_ref(src, fmt):
    """The file table a source word and a format should latch (spec section 3).
    A pair in mono records A and B (C and D) but those its bit 12-15 leaves
    out; both left out reads as neither, so a pair that's on has a file."""
    out = (src & OUT_BITS) >> 12
    src &= SRC_BITS
    src = src or 1
    w = 48 if fmt & 1 else 32
    files = []
    for k in range(12):
        if not src >> k & 1:
            continue
        if k >= 10 and not fmt >> (k - 9) & 1:
            a = 12 + 2 * (k - 10)
            left = out >> 2 * (k - 10) & 3
            left = 0 if left == 3 else left
            files += [((a + i) << 24) | 0x10000 | w for i in (0, 1) if not left >> i & 1]
        else:
            files.append((k << 24) | 0x20000 | 2 * w)
    fb = sum(f & 0xffff for f in files)
    return files, fb, (RING_SIZE - len(files) * ZC_SLACK) // fb


def rings_ref(files, rframes, ring, zlead=0):
    """Each file's ring (STEM_REC.md 20.7): (base through the uncached alias,
    size, the hook's place, the writer's place), one after another with a
    margin between, sector 0 at the ring's start or zlead sectors before
    its end."""
    base, out = (ring + UNCACHED + 511) & ~511, []
    for f in files:
        size = (rframes * (f & 0xffff) + 44 + 511) & ~511
        lead = zlead * 512
        ph = size - lead if 0 < lead < size else 0
        out.append((base, size, ph + 44, ph))
        base += size + ZC_MARGIN
    return out


def rings_read(rt, nf):
    s = rt.s
    return [tuple(rt.r32(s[a] + 4 * i) for a in ("stems_rbase", "stems_rsize", "stems_wpos", "stems_rpos"))
            for i in range(nf)]


@unit
def layout(rt):
    """stems_layout against layout_ref for every source word and format, and
    each file's ring against rings_ref: inside the region, a capacity the
    hook can't outrun (rframes x bytes <= size - 44), whole sectors."""
    s = rt.s
    bad = badfn = badz = None
    rt.w32(s["stems_zlead"], 0)
    for src in range(4096):
        for fmt in range(8):
            rt.w32(s["stems_tracks"], src)
            rt.w32(s["stems_fmt"], fmt)
            rt.call("stems_layout")
            nf = rt.r32(s["stems_nf"])
            got = ([rt.r32(s["stems_ftab"] + 4 * i) for i in range(nf)], rt.r32(s["stems_fbytes"]),
                   rt.r32(s["stems_rframes"]))
            ref = layout_ref(src, fmt)
            if got != ref:
                bad = (hex(src), fmt, got, ref)
                break
            rings, want = rings_read(rt, nf), rings_ref(ref[0], ref[2], s["stems_ring"])
            end = rings[-1][0] + rings[-1][1] + ZC_MARGIN if rings else 0
            fits = all(ref[2] * (f & 0xffff) <= z[1] - 44 and z[1] % 512 == 0 and z[0] % 512 == 0
                       for f, z in zip(ref[0], rings))
            if badz is None and (rings != want or end > s["stems_ring"] + UNCACHED + RING_SIZE or not fits):
                badz = (hex(src), fmt, [tuple(map(hex, z)) for z in rings[:2]], end, fits)
            # each file's routine and argument, and the tracks' part (perf design 1.4)
            w = "24" if fmt & 1 else "16"
            want = ([s[f"stems_track{w}"] if f >> 24 < 8 else s[f"stems_bus{w}"] for f in ref[0]],
                    [(f >> 24) * 0x80 if f >> 24 < 8 else f >> 24 for f in ref[0]],
                    sum(1 for f in ref[0] if f >> 24 < 8), sum(f & 0xffff for f in ref[0] if f >> 24 < 8),
                    sum(1 << (f >> 24) for f in ref[0] if f >> 24 < 8))
            have = ([rt.r32(s["stems_ffn"] + 4 * i) for i in range(nf)],
                    [rt.r32(s["stems_farg"] + 4 * i) for i in range(nf)],
                    rt.r32(s["stems_ntrk"]), rt.r32(s["stems_tbytes"]), rt.r32(s["stems_lsrc"]) & 0xff)
            if badfn is None and have != want:
                badfn = (hex(src), fmt, have, want)
        if bad:
            break
    check("layout: every source word and format (32,768 cases)", bad is None,
          f"first difference {bad}" if bad else "")
    check("layout: each file's routine and argument, the track files, their bytes and gain slots", badfn is None,
          f"first difference {badfn}" if badfn else "")
    check("layout: each file's ring, 512-aligned, inside the region, its capacity safe, whole sectors", badz is None,
          f"first difference {badz}" if badz else "")
    # A, B, C, D left out of a mono pair (Yves's one-row pairs, 27 Oct 2026), with
    # either pair on or off, a track or none, MASTER TRACK off, in every format
    bad = None
    for low in (0, 0x001, 0x400, 0x800, 0xc00, 0xc01, 0xfff):
        for out in range(16):
            for fmt in range(8):
                src = low | out << 12
                rt.w32(s["stems_tracks"], src)
                rt.w32(s["stems_fmt"], fmt)
                rt.call("stems_layout")
                nf = rt.r32(s["stems_nf"])
                got = [rt.r32(s["stems_ftab"] + 4 * i) for i in range(nf)]
                if (got, rt.r32(s["stems_fbytes"]), rt.r32(s["stems_rframes"])) != layout_ref(src, fmt):
                    bad = bad or (hex(src), fmt, [FILE_KINDS[f >> 24] for f in got])
    check("layout: a mono pair records only the inputs left in (A alone, D alone, ...)", bad is None,
          f"first difference {bad}" if bad else "")
    for src, fmt, want in ((0x2400, 0b000, ["A"]), (0x1400, 0b000, ["B"]), (0x8800, 0b000, ["C"]),
                           (0x4800, 0b000, ["D"]), (0x6c00, 0b000, ["A", "D"]), (0x3400, 0b000, ["A", "B"]),
                           (0x2400, 0b010, ["AB"]), (0xf001, 0b000, ["T1"])):
        rt.w32(s["stems_tracks"], src)
        rt.w32(s["stems_fmt"], fmt)
        rt.call("stems_layout")
        got = [FILE_KINDS[rt.r32(s["stems_ftab"] + 4 * i) >> 24] for i in range(rt.r32(s["stems_nf"]))]
        check(f"layout: sources {src:#06x}, format {fmt:03b}: {' '.join(want)}", got == want, f"{got}")
    # the test seam: sector 0 a few sectors before each ring's end, or at its start past the end
    rt.w32(s["stems_tracks"], 0x3ff)
    rt.w32(s["stems_fmt"], 1)
    for lead in (1, 3, 1 << 20):
        rt.w32(s["stems_zlead"], lead)
        rt.call("stems_layout")
        nf = rt.r32(s["stems_nf"])
        ref = layout_ref(0x3ff, 1)
        rings, want = rings_read(rt, nf), rings_ref(ref[0], ref[2], s["stems_ring"], lead)
        check(f"layout: stems_zlead {lead} puts sector 0 where rings_ref does", rings == want,
              f"{[tuple(map(hex, z)) for z in rings[:1]]} vs {[tuple(map(hex, z)) for z in want[:1]]}")
    rt.w32(s["stems_zlead"], 0)


@unit
def zframe(rt):
    """stems_zframe: a file's frame at the hook's place in its ring; one that
    crosses the ring's end has its tail moved to the start and the place
    wraps; one that ends at the end exactly wraps to 0 with nothing moved.
    MAIN at 16 bits (stems_bus16, 64 bytes) into a 512-byte ring."""
    s = rt.s
    rng = random.Random(21)
    bus = [rng.randrange(1 << 32) & 0xffffff00 for _ in range(64)]
    rt.wmem(0x80005e60, b"".join(v.to_bytes(4, "big") for v in bus))
    rt.call("stems_bus16", d5=8, a1=s["stems_ring"])
    frame = rt.rmem(s["stems_ring"], 64)                 # what stems_bus16 writes, as unit-tested
    ring = s["stems_ring"] + 0x1000
    for wpos, want_pos in ((100, 164), (448, 0), (480, 32), (508, 60)):
        rt.wmem(ring, b"\xee" * (512 + ZC_MARGIN))
        rt.w32(s["stems_ffn"], s["stems_bus16"])
        rt.w32(s["stems_farg"], 8)
        rt.w32(s["stems_rbase"], ring)
        rt.w32(s["stems_rsize"], 512)
        rt.w32(s["stems_wpos"], wpos)
        regs = rt.call("stems_zframe", a4=s["stems_ffn"])
        mem = rt.rmem(ring, 512)
        got = (mem[wpos:] + mem[:want_pos])[:64] if wpos + 64 > 512 else mem[wpos:wpos + 64]
        untouched = mem[want_pos:wpos] if wpos + 64 > 512 else mem[:wpos] + mem[wpos + 64:]
        check(f"zframe: a frame at {wpos} of a 512-byte ring, the place after it {want_pos}",
              got == frame and rt.r32(s["stems_wpos"]) == want_pos and set(untouched) <= {0xee}
              and regs["a4"] == s["stems_ffn"] + 4,
              f"place {rt.r32(s['stems_wpos'])}, frame {'equal' if got == frame else 'differs'}, "
              f"a4 {regs['a4'] - s['stems_ffn']}")


@unit
def header(rt):
    """stems_hdr_fill for 16 and 24 bits, mono and stereo."""
    s = rt.s
    for fmt, entry, ch, bits in ((0, 0x00020040, 2, 16), (0, 0x0c010020, 1, 16),
                                 (1, 0x08020060, 2, 24), (1, 0x0d010030, 1, 24)):
        rt.w32(s["stems_lfmt"], fmt)
        rt.w32(s["stems_ftab"], entry)
        rt.call("stems_hdr_fill", d3=0, a2=s["stems_buf"])
        h = rt.rmem(s["stems_buf"], 44)
        got = struct.unpack_from("<HIIHH", h, 22)
        want = (ch, 44100, 44100 * ch * bits // 8, ch * bits // 8, bits)
        check(f"header: {ch} channel(s), {bits} bits", got == want and h[:4] == b"RIFF" and h[36:40] == b"data",
              f"{got}")


LV_PAGES, LV_SENT = 0x80005460, 0x80004804      # STEM_REC.md 18.1: four pages, the index sent
DIRTY_EMAC = (0x40, 0x5a5a5a5a, 0x3c3c3c3c, 0x00a5005a)   # an interrupted task's EMAC: MACSR, ACC0, ACC1, ACCEXT01


def random_page(rng):
    page = [0] * 64
    for k in range(8):
        page[4 * k + 1] = rng.choice((0, 0x4000, 0x7f00, 0x8000, rng.randrange(0x10000)))
        page[4 * k + 2] = rng.choice((0x7f00, 0, rng.randrange(0x8000)))
        page[4 * k + 3] = rng.randrange(16) if rng.random() < 0.4 else 0
    page[0x29] = rng.choice((0x40, 0x7f, 0x80, rng.randrange(0x100)))
    return page


def send_page(rt, idx, page):
    rt.wmem(LV_PAGES + 0x80 * idx, b"".join(w.to_bytes(2, "big") for w in page))
    rt.w32(LV_SENT, idx)


def mirror_reset(rt, state=1):
    s = rt.s
    rt.w32(s["stems_state"], state)                 # ARMED (1): the gains are written
    rt.w32(s["stems_lvlast"], 0xffffffff)
    rt.w32(s["stems_gqn"], 0)
    rt.w32(s["stems_gqok"], 0)
    rt.w32(s["stems_lvskip"], 0)
    rt.wmem(s["stems_gstate"], bytes(192))          # both states
    rt.w32(s["stems_gsel"], 0)
    rt.wmem(s["stems_gcache"], b"\xff" * 64)
    rt.w32(s["stems_gw29"], 0xffffffff)
    rt.w32(s["stems_gfix"], 0)                      # no fixed point to skip to


def gq_frame(rt, back=1):
    """The address of the gains' frame `back` frames before the next one."""
    return rt.s["stems_gq"] + ((rt.r32(rt.s["stems_gqn"]) - back) % GQ_N) * GQ_FRAME


def mirror_read(rt, flats=False):
    """The current state's eight slots, and the newest frame's gains: each
    slot's 16 (a flat slot's first, 16 times: the mirror writes no other),
    and the largest the mirror wrote before them. `flats`: also each slot's
    flag, True when it is flat."""
    s = rt.s
    cur = s["stems_gstate"] + rt.r32(s["stems_gsel"])
    state = [[rt.r32s(cur + 12 * k + 4 * f) for f in range(3)] for k in range(8)]
    q = gq_frame(rt)
    flat = [rt.r32(q + GQ_SLOT * k + GQ_FLAT) != 0 for k in range(8)]
    gq = [[rt.r32s(q + GQ_SLOT * k + GQ_GAINS + (0 if flat[k] else 4 * j)) for j in range(16)] for k in range(8)]
    tops = [rt.r32(q + GQ_SLOT * k + GQ_BOUND) for k in range(8)]
    return (state, gq, tops, flat) if flats else (state, gq, tops)


@unit
def mirror(rt, n=4000, seed=5):
    """stems_mirror against stems_gain.Mirror: n random pages through the
    four-page ring, a third of them repeated (the target cache), with the
    edges of the arithmetic (levels 0, 0x4000, 0x7f00, 0x8000 = -1.0, any;
    the MAIN level 0x40, 0x7f, 0x80 = -1.0, any; splits 0-15). Before every
    call the EMAC holds an interrupted task's state, ACC0 not zero. After
    every page: the state of all eight slots and their 16 gains equal the
    model's, the caller's EMAC state reads back as it went in, and every
    register is as it was."""
    s = rt.s
    model = sg.Mirror(rt.table)
    mirror_reset(rt)
    rt.set_emac(*DIRTY_EMAC)
    caller = rt.get_emac()
    regs = {r: (0x10203040 + 0x01010101 * i) & 0xffffffff for i, r in enumerate(rt.REGS)}
    rng = random.Random(seed)
    page, first, emac, kept, low, free = [0] * 64, None, None, None, None, 0
    for i in range(n):
        if i == 0 or rng.random() > 0.33:
            page = random_page(rng)
        send_page(rt, i % 4, page)
        rt.set_emac(*DIRTY_EMAC)
        out = rt.call("stems_mirror", **regs)
        if emac is None and rt.get_emac() != caller:
            emac = (i, rt.get_emac(), caller)
        if kept is None and any(out[r] != v for r, v in regs.items()):
            kept = (i, {r: hex(out[r]) for r, v in regs.items() if out[r] != v})
        want = model.step(page)
        state, gq, tops = mirror_read(rt)
        if state != model.state or gq != want:
            first = (i, state[0], model.state[0], gq[0][:4], want[0][:4])
            break
        for k in range(8):
            if tops[k] <= LIM_FREE:
                free += 1
                if low is None and not all(0 <= g <= LIM_FREE for g in gq[k]):
                    low = (i, k, hex(tops[k]), [hex(g & 0xffffffff) for g in gq[k]])
    check(f"mirror: {n} pages, every slot's state and gains equal the model", first is None,
          f"first difference (page, mirror, model, gains, model's): {first}" if first else "")
    check("mirror: a slot's bound is at most LIM_FREE only when all its gains are in 0..LIM_FREE",
          low is None and free > 0,
          f"first: page, slot, bound, gains {low}" if low else f"{free} of {8 * n} slots at most LIM_FREE")
    check("mirror: the caller's MACSR, ACC0, ACC1 and ACCEXT01 come back", emac is None,
          f"page, after, before: {emac}" if emac else f"{tuple(hex(v) for v in caller)}")
    check("mirror: every register comes back", kept is None, f"page, changed: {kept}" if kept else "")
    check("mirror: no page index jump counted", rt.r32(s["stems_lvskip"]) == 0)


@unit
def mirror_cache_mark(rt):
    """The target cache marks every entry stale with the key 0xffffffff when
    the MAIN level changes. A slot whose level and index words are both
    0xffff has that key for real: it must still get its own target (0: the
    index is below the table), not the stale one."""
    model = sg.Mirror(rt.table)
    mirror_reset(rt)
    page = [0] * 64
    for k in range(8):
        page[4 * k + 1], page[4 * k + 2] = 0x7f00, 0x7f00
    page[0x29] = 0x40
    send_page(rt, 0, page)
    rt.call("stems_mirror")
    model.step(page)
    page = list(page)
    page[1], page[2], page[0x29] = 0xffff, 0xffff, 0x7f      # slot 0's key is the stale mark
    send_page(rt, 1, page)
    rt.call("stems_mirror")
    model.step(page)
    state, _, _ = mirror_read(rt)
    check("mirror_cache_mark: a real key of 0xffffffff gets its own target", state[0] == model.state[0],
          f"mirror {state[0]}, model {model.state[0]}")


TRANSPORT = 0x800065b8                          # stems.s: 1 = the sequencer plays


@unit
def mirror_idle(rt, n=60, seed=12):
    """IDLE while the sequencer plays (perf design 1.2): the state still
    follows every page, but no gains are written and stems_gqok stays 0;
    armed, each page writes a frame of gains and counts it, IDLE again
    clears the count; IDLE with the sequencer stopped writes and counts
    them, so the frame before a take's first playing frame has them."""
    s = rt.s
    model = sg.Mirror(rt.table)
    mirror_reset(rt, state=0)
    rt.w32(TRANSPORT, 1)
    rng = random.Random(seed)
    for i in range(n):
        page = random_page(rng)
        send_page(rt, i % 4, page)
        rt.call("stems_mirror")
        model.step(page)
    state, _, _ = mirror_read(rt)
    check("mirror_idle: IDLE follows every page", state == model.state, f"slot 0 {state[0]} vs {model.state[0]}")
    check("mirror_idle: IDLE writes no gains and counts nothing",
          rt.r32(s["stems_gqn"]) == 0 and rt.r32(s["stems_gqok"]) == 0,
          f"gqn {rt.r32(s['stems_gqn'])}, gqok {rt.r32(s['stems_gqok'])}")
    rt.w32(s["stems_state"], 1)
    for i in range(n, n + 3):
        page = random_page(rng)
        send_page(rt, i % 4, page)
        rt.call("stems_mirror")
        want = model.step(page)
    state, gq, _ = mirror_read(rt)
    check("mirror_idle: armed, three pages write three frames, counted, equal to the model",
          rt.r32(s["stems_gqn"]) == 3 and rt.r32(s["stems_gqok"]) == 3 and gq == want and state == model.state,
          f"gqn {rt.r32(s['stems_gqn'])}, gqok {rt.r32(s['stems_gqok'])}")
    rt.w32(s["stems_state"], 0)
    page = random_page(rng)
    send_page(rt, (n + 3) % 4, page)
    rt.call("stems_mirror")
    model.step(page)
    check("mirror_idle: IDLE again clears the count", rt.r32(s["stems_gqok"]) == 0 and rt.r32(s["stems_gqn"]) == 3)
    for t in (0, 2):                                # stopped: 0 at the end or rewind, 2 after STOP
        rt.w32(TRANSPORT, t)
        page = random_page(rng)
        send_page(rt, (n + 4 + (t // 2)) % 4, page)
        rt.call("stems_mirror")
        want = model.step(page)
    state, gq, _ = mirror_read(rt)
    check("mirror_idle: IDLE with the sequencer stopped writes the gains and counts them",
          rt.r32(s["stems_gqn"]) == 5 and rt.r32(s["stems_gqok"]) == 2 and gq == want and state == model.state,
          f"gqn {rt.r32(s['stems_gqn'])}, gqok {rt.r32(s['stems_gqok'])}")
    rt.w32(TRANSPORT, 0)


@unit
def mirror_mask(rt, n=40, seed=13):
    """Recording or finishing, the mirror writes the gains of the slots the
    take's track files read (stems_lsrc's T1-T8, as stems_layout latched
    them; its other bits set here) and no others: those equal the model,
    the other slots' words stay as they were, and every slot's state still
    follows the model. Armed, every slot is written again."""
    s = rt.s
    rt.w32(TRANSPORT, 1)
    rng = random.Random(seed)
    for state, mask in ((2, 0x01), (2, 0xa5), (3, 0x7e), (2, 0x00)):
        mirror_reset(rt, state=state)
        model = sg.Mirror(rt.table)
        rt.w32(s["stems_lsrc"], 0xf300 | mask)          # MAIN, CUE and the OUT bits besides
        junk = bytes(rng.randrange(256) for _ in range(GQ_N * GQ_FRAME))
        rt.wmem(s["stems_gq"], junk)
        bad = None
        for i in range(n):
            page = random_page(rng)
            send_page(rt, i % 4, page)
            rt.call("stems_mirror")
            want = model.step(page)
            st, gq, _ = mirror_read(rt)
            if st != model.state:
                bad = (i, "state")
                break
            q = gq_frame(rt) - s["stems_gq"]
            slot = next((k for k in range(8) if not (
                gq[k] == want[k] if mask >> k & 1
                else rt.rmem(s["stems_gq"] + q + GQ_SLOT * k, GQ_BYTES)
                == junk[q + GQ_SLOT * k:q + GQ_SLOT * k + GQ_BYTES])),
                None)
            if slot is not None:
                bad = (i, slot)
                break
        check(f"mirror_mask: state {state}, slots {mask:#04x}: only those slots' gains, every slot's state",
              bad is None, f"first difference at page, slot {bad}" if bad else "")
    mirror_reset(rt, state=1)
    model = sg.Mirror(rt.table)
    rt.w32(s["stems_lsrc"], 0x01)
    for i in range(3):
        page = random_page(rng)
        send_page(rt, i % 4, page)
        rt.call("stems_mirror")
        want = model.step(page)
    _, gq, _ = mirror_read(rt)
    check("mirror_mask: armed, every slot's gains whatever the mask", gq == want, "")
    rt.w32(TRANSPORT, 0)


@unit
def mirror_settle(rt, n=400, seed=17):
    """IDLE while the sequencer plays, a page that repeats: once a page has
    left every slot's increment 0, the same page again changes nothing, and
    the mirror skips it (stems_gfix). Pages repeated 1-8 times, some changing
    only the MAIN level or one slot's split: the state equals the model's
    after every page, skipped or not, and some pages were skipped. Armed
    after a run of skipped pages, the take's first gains equal the model's."""
    s = rt.s
    model = sg.Mirror(rt.table)
    mirror_reset(rt, state=0)
    rt.w32(TRANSPORT, 1)
    rng = random.Random(seed)
    page, bad, skips, idx = random_page(rng), None, 0, 0
    for i in range(n):
        r = rng.random()
        if r < 0.15:
            page = random_page(rng)
        elif r < 0.25:
            page = list(page)
            page[0x29] = rng.choice((0x40, 0x7f, 0x80, rng.randrange(0x100)))
        elif r < 0.35:
            page = list(page)
            k = rng.randrange(8)
            page[4 * k + 3] = rng.randrange(16)
        before = rt.r32(s["stems_gfix"])
        send_page(rt, idx % 4, page)
        idx += 1
        pc0 = rt.r32(s["stems_gsel"])
        rt.call("stems_mirror")
        model.step(page)
        if before and rt.r32(s["stems_gsel"]) == pc0:
            skips += 1
        st, _, _ = mirror_read(rt)
        if st != model.state:
            bad = (i, st[0], model.state[0])
            break
    check("mirror_settle: IDLE follows every page, skipped or not", bad is None, f"first difference {bad}")
    check("mirror_settle: repeated pages are skipped", skips > n // 4, f"{skips} of {n}")
    rt.w32(s["stems_state"], 1)
    for _ in range(2):
        send_page(rt, idx % 4, page)
        idx += 1
        rt.call("stems_mirror")
        want = model.step(page)
    st, gq, _ = mirror_read(rt)
    check("mirror_settle: armed after skipped pages, the gains equal the model's", st == model.state and gq == want, "")
    rt.w32(TRANSPORT, 0)

@unit
def mirror_flat(rt, n=48, seed=15):
    """A slot is flat (STEM_REC.md 20.10) when the model has no slope before
    its split (no increment, or no samples of the old ramp) and none after
    it: the mirror sets its flag and writes the bound and the first gain,
    and none of the slot's other bytes. Repeated pages let every ramp
    settle, so both kinds are seen; each written slot's flag must equal the
    model's, and its gains and the state the model's. stems_gq starts on a
    cache line, so a flat slot's 12 bytes are one."""
    s = rt.s
    check("mirror_flat: stems_gq is 16-aligned", s["stems_gq"] % 16 == 0, hex(s["stems_gq"]))
    rng = random.Random(seed)
    mirror_reset(rt, state=1)
    model = sg.Mirror(rt.table)
    rt.wmem(s["stems_gq"], bytes(rng.randrange(256) for _ in range(GQ_N * GQ_FRAME)))
    bad, kinds = None, {True: 0, False: 0}
    page = random_page(rng)
    for i in range(n):
        if i % 16 == 15:
            page = random_page(rng)                 # a fader moves: the slots ramp again
        q = s["stems_gq"] + (rt.r32(s["stems_gqn"]) % GQ_N) * GQ_FRAME
        old = rt.rmem(q, GQ_FRAME)
        before = [list(x) for x in model.state]
        send_page(rt, i % 4, page)
        rt.call("stems_mirror")
        want = model.step(page)
        st, gq, tops, flat = mirror_read(rt, flats=True)
        for k in range(8):
            sp, inc, _ = before[k]
            s_new, inc_new, _ = model.state[k]
            expect = (min(s_new, sp) == 0 or inc == 0) and inc_new == 0
            kinds[flat[k]] += 1
            tail = rt.rmem(q + GQ_SLOT * k + GQ_GAINS + 4, GQ_BYTES - GQ_GAINS - 4)
            if (flat[k] != expect or gq[k] != want[k]
                    or (flat[k] and (tops[k] != want[k][0] & 0xffffffff
                                     or tail != old[GQ_SLOT * k + GQ_GAINS + 4:GQ_SLOT * k + GQ_BYTES]))):
                bad = (i, k, flat[k], expect, gq[k][:3], want[k][:3])
                break
        if bad is None and st != model.state:
            bad = (i, "state")
        if bad:
            break
    check(f"mirror_flat: {n} pages, each slot's flag, gains and bound equal the model's, and a flat slot "
          "writes 12 bytes", bad is None and kinds[True] > 0 and kinds[False] > 0,
          f"first difference (page, slot, flag, model's, gains, model's) {bad}" if bad
          else f"{kinds[True]} flat, {kinds[False]} ramps")


@unit
def mirror_idx4(rt):
    """The fourth frame writes the sent index 4, then 0 (STEM_REC.md 18.1).
    A 4 seen between the two is not a page: nothing changes, nothing is
    counted, and the 0 that follows is mirrored as the wrap it is."""
    s = rt.s
    mirror_reset(rt)
    rng = random.Random(7)
    for i in range(4):
        send_page(rt, i, random_page(rng))
        rt.call("stems_mirror")
    before = (mirror_read(rt), rt.r32(s["stems_gqn"]), rt.r32(s["stems_lvlast"]))
    rt.w32(LV_SENT, 4)
    rt.call("stems_mirror")
    after = (mirror_read(rt), rt.r32(s["stems_gqn"]), rt.r32(s["stems_lvlast"]))
    check("mirror_idx4: an index of 4 changes nothing", after == before,
          f"gqn {before[1]} -> {after[1]}, lvlast {before[2]} -> {after[2]}")
    send_page(rt, 0, random_page(rng))
    rt.call("stems_mirror")
    check("mirror_idx4: the 0 after it is a page, and no jump", rt.r32(s["stems_gqn"]) == before[1] + 1
          and rt.r32(s["stems_lvskip"]) == 0, f"gqn {rt.r32(s['stems_gqn'])}, skip {rt.r32(s['stems_lvskip'])}")


def post16(g, x):
    return max(-0x8000, min(0x7fff, (g * x) >> 29))


def put_track(rt, k, gains, words, flat=False):
    """A track's inputs as stems_stage hands them over (perf design 1.1): the
    slot's gains in the frame GAIN_LAG before the newest, after its flag and
    their largest (unsigned, as stems_mirror writes it), and the 32 sample
    longs where TRACK_HALF puts them. `flat`: the 16 gains are one, and the
    slot is written as the mirror writes a flat one, its flag set and the
    first gain only, with junk where the other 15 would be. Returns the
    registers for a track routine but a1."""
    s = rt.s
    gqn = random.Random(k * 7919 + len(gains)).randrange(GQ_N + 1, 1000)
    rt.w32(s["stems_gqn"], gqn)
    frame = s["stems_gq"] + ((gqn - 1 - GAIN_LAG) % GQ_N) * GQ_FRAME
    top = max(g & 0xffffffff for g in gains)
    if flat:
        assert len(set(gains)) == 1
        junk = random.Random(gqn).randrange
        body = [1, top, gains[0]] + [junk(1 << 32) for _ in range(15)]
    else:
        body = [0, top] + gains
    rt.wmem(frame + GQ_SLOT * k, b"".join((g & 0xffffffff).to_bytes(4, "big") for g in body))
    assert not TRACK_DELAY
    src = 0x80003190 + (0x400 if TRACK_HALF else 0) + 0x80 * k
    rt.wmem(src, b"".join((w & 0xffffffff).to_bytes(4, "big") for w in words))
    return {"d4": 0x80003190, "d5": 0x80 * k, "d7": frame}


def _track(rt, name, out_bytes, conv, n=200, seed=6, junk=False, dirty=False, free=False, flat=False):
    """One track routine against `conv` on n random frames: random gains (0
    and 0x7fffff among them; with `free`, every gain in 0..LIM_FREE, the
    loop without the limit) and random samples (both full scales), put
    where stems_stage puts them. `junk`: each long's low byte random, as the
    half core 0 mixes carries it (0xff on positive samples, STEM_REC.md
    18.5); the DSP takes only the top 24 bits. `dirty`: the interrupted
    task's EMAC, ACC1 included, before the caller's stems_emac_in. `flat`:
    one gain for all 16, in a slot written as the mirror writes a flat one
    (put_track). Returns the first difference, or None."""
    s = rt.s
    rng = random.Random(seed)
    for i in range(n):
        k = rng.randrange(8)
        if free:
            gains = [rng.choice((0, LIM_FREE, 0x1f7fe0, rng.randrange(LIM_FREE + 1))) for _ in range(16)]
        else:
            gains = [rng.choice((0, 0x7fffff, 0x1f7fe0, rng.randrange(0x800000))) for _ in range(16)]
        if flat:
            gains = [gains[0]] * 16
        xs = [rng.choice((0x7fffff, -0x800000, 0, rng.randrange(-0x800000, 0x800000))) for _ in range(32)]
        lows = [rng.choice((0, 0xff, rng.randrange(256))) if junk else 0 for _ in range(32)]
        regs = put_track(rt, k, gains, [(x << 8) | lo for x, lo in zip(xs, lows)], flat=flat)
        if dirty:
            rt.set_emac(*DIRTY_EMAC)
        rt.call("stems_emac_in")
        rt.call(name, a1=s["stems_ring"], **regs)
        rt.call("stems_emac_out")
        got = rt.rmem(s["stems_ring"], out_bytes)
        want = b"".join(conv(gains[j], xs[2 * j + c]) for j in range(16) for c in (0, 1))
        if got != want:
            j = next(b for b in range(out_bytes) if got[b] != want[b])
            return (i, k, f"byte {j}", got[j & ~3:(j & ~3) + 4].hex(), want[j & ~3:(j & ~3) + 4].hex())
    return None


def _post16_bytes(g, x):
    return (post16(g, x) & 0xffff).to_bytes(2, "little")


@unit
def track16(rt):
    """stems_track16 against post16, L then R in file order (little-endian), on longs whose
    low byte is not zero: only the top 24 bits are the sample."""
    bad = _track(rt, "stems_track16", 64, _post16_bytes, junk=True)
    check("track16: 200 frames equal post16 of each long's top 24 bits", bad is None,
          f"first difference (frame, slot, where, got, want) {bad}" if bad else "")
    bad = _track(rt, "stems_track16", 64, _post16_bytes, seed=13, junk=True, free=True)
    check("track16: 200 frames with every gain in 0..LIM_FREE (no limit) equal post16", bad is None,
          f"first difference (frame, slot, where, got, want) {bad}" if bad else "")
    bad = _track(rt, "stems_track16", 64, _post16_bytes, seed=16, junk=True, flat=True)
    check("track16: 200 flat frames (one gain, 15 junk longs after it) equal post16", bad is None,
          f"first difference (frame, slot, where, got, want) {bad}" if bad else "")
    bad = _track(rt, "stems_track16", 64, _post16_bytes, seed=17, junk=True, free=True, flat=True)
    check("track16: 200 flat frames in 0..LIM_FREE (no limit) equal post16", bad is None,
          f"first difference (frame, slot, where, got, want) {bad}" if bad else "")


def _main_top16_bytes(g, x):
    """MAIN's own arithmetic for one track (STEM_REC.md 18.2): the 24-bit
    mix limited, then its top 16 bits."""
    v = max(-0x800000, min(0x7fffff, (g * x) >> 21)) >> 8
    return (v & 0xffff).to_bytes(2, "little")


@unit
def track16_rails(rt):
    """Review Focus 2: past both rails, the stem is the top 16 bits of MAIN's
    limited 24-bit mix. Gains up to 0x7fffff times samples at both full
    scales reach four times full scale; one THRU track can't get there
    under the port (STEM_REC.md 18.7), so this is where the rails are shown."""
    s = rt.s
    rng = random.Random(9)
    bad, rails = None, 0
    for i in range(100):
        k = rng.randrange(8)
        gains = [rng.choice((0x7fffff, 0x7c0980, 0x400000, rng.randrange(0x200000, 0x800000))) for _ in range(16)]
        if i % 2:
            gains = [gains[0]] * 16                 # every other frame flat: the flat limited loop
        xs = [rng.choice((0x7fffff, -0x800000, 0x400000, -0x400000, rng.randrange(-0x800000, 0x800000)))
              for _ in range(32)]
        regs = put_track(rt, k, gains, [x << 8 for x in xs], flat=bool(i % 2))
        rt.call("stems_emac_in")
        rt.call("stems_track16", a1=s["stems_ring"], **regs)
        rt.call("stems_emac_out")
        got = rt.rmem(s["stems_ring"], 64)
        want = b"".join(_main_top16_bytes(gains[j], xs[2 * j + c]) for j in range(16) for c in (0, 1))
        rails += sum(1 for b in range(0, 64, 2) if want[b:b + 2] in (b"\xff\x7f", b"\x00\x80"))  # little-endian
        if bad is None and got != want:
            bad = (i, k, got[:8].hex(), want[:8].hex())
    check("track16_rails: 100 frames past both rails equal MAIN's limited top 16 bits",
          bad is None and rails > 500, f"{rails} samples on a rail" if bad is None else f"first difference {bad}")


@unit
def track16_emac(rt):
    """stems_track16 with an interrupted task's EMAC state, ACC0 and ACC1 not
    zero, before stems_emac_in: the same samples as from a clean one."""
    bad = _track(rt, "stems_track16", 64, _post16_bytes, seed=8, dirty=True)
    check("track16_emac: 200 frames equal post16 after an interrupted task's EMAC", bad is None,
          f"first difference (frame, slot, where, got, want) {bad}" if bad else "")


@unit
def bus16(rt, seed=8):
    """stems_bus16 for each kind 8-15: MAIN and CUE from channel 6's buffer,
    the inputs from the page of channel 7's ring that the index names this
    frame (STEM_REC.md 18.7), stereo the L and R top 16 bits, mono the
    input's own channel. Two indexes, so a fixed or stale page fails."""
    s = rt.s
    rng = random.Random(seed)
    bus = [rng.randrange(1 << 32) & 0xffffff00 for _ in range(64)]
    ring = [rng.randrange(1 << 32) & 0xffffff00 for _ in range(8 * 64)]
    rt.wmem(0x80005e60, b"".join(v.to_bytes(4, "big") for v in bus))
    rt.wmem(IN_RING, b"".join(v.to_bytes(4, "big") for v in ring))
    for idx in (0x13, 0x26):                       # pages 3 and 6 after the mod-8 mask
        rt.w32(IN_IDX, idx)
        page = (idx & 7) * 64                      # in longs
        for kind in range(8, 16):
            rt.call("stems_bus16", d5=kind, a1=s["stems_ring"])
            if kind in (8, 9):
                base = (kind - 8) * 32
                want = b"".join((bus[base + 2 * j + c] >> 16).to_bytes(2, "little") for j in range(16) for c in (0, 1))
            elif kind in (10, 11):
                base = page + (IN_AB_OFF if kind == 10 else IN_CD_OFF) // 4
                want = b"".join((ring[base + 2 * j + c] >> 16).to_bytes(2, "little") for j in range(16) for c in (0, 1))
            else:
                pair = IN_AB_OFF if kind < 14 else IN_CD_OFF
                ch = 0 if ((kind - 12) % 2 == 0) == bool(IN_A_IS_LEFT) else 1
                want = b"".join((ring[page + pair // 4 + ch + 2 * j] >> 16).to_bytes(2, "little") for j in range(16))
            got = rt.rmem(s["stems_ring"], len(want))
            check(f"bus16: index {idx:#04x}, kind {kind}", got == want, f"{got[:8].hex()} vs {want[:8].hex()}")


def b24(v):
    return (v & 0xffffff).to_bytes(3, "little")


@unit
def track24(rt):
    """stems_track24 against stems_gain.stem24, six bytes a pair in file order (little-endian),
    on longs whose low byte is not zero: only the top 24 bits are the sample."""
    bad = _track(rt, "stems_track24", 96, lambda g, x: b24(sg.stem24(g, x)), seed=11, junk=True)
    check("track24: 200 frames equal stem24 of each long's top 24 bits", bad is None,
          f"first difference (frame, slot, where, got, want) {bad}" if bad else "")
    bad = _track(rt, "stems_track24", 96, lambda g, x: b24(sg.stem24(g, x)), seed=14, junk=True, free=True)
    check("track24: 200 frames with every gain in 0..LIM_FREE (no limit) equal stem24", bad is None,
          f"first difference (frame, slot, where, got, want) {bad}" if bad else "")
    bad = _track(rt, "stems_track24", 96, lambda g, x: b24(sg.stem24(g, x)), seed=18, junk=True, flat=True)
    check("track24: 200 flat frames (one gain, 15 junk longs after it) equal stem24", bad is None,
          f"first difference (frame, slot, where, got, want) {bad}" if bad else "")
    bad = _track(rt, "stems_track24", 96, lambda g, x: b24(sg.stem24(g, x)), seed=19, junk=True, free=True,
                 flat=True)
    check("track24: 200 flat frames in 0..LIM_FREE (no limit) equal stem24", bad is None,
          f"first difference (frame, slot, where, got, want) {bad}" if bad else "")


@unit
def bus24(rt, seed=10):
    """stems_bus24 for each kind 8-15: MAIN and CUE from channel 6's buffer,
    the inputs from this frame's page of channel 7's ring; the 24 bits in
    file order (little-endian), stereo L R, mono the input's own channel.
    Two ring indexes."""
    s = rt.s
    rng = random.Random(seed)
    bus = [rng.randrange(1 << 32) & 0xffffff00 for _ in range(64)]
    ring = [rng.randrange(1 << 32) & 0xffffff00 for _ in range(8 * 64)]
    rt.wmem(0x80005e60, b"".join(v.to_bytes(4, "big") for v in bus))
    rt.wmem(IN_RING, b"".join(v.to_bytes(4, "big") for v in ring))
    sx = lambda v: (v - (1 << 32) if v & 0x80000000 else v) >> 8    # noqa: E731
    for idx in (0x13, 0x26):
        rt.w32(IN_IDX, idx)
        page = (idx & 7) * 64
        for kind in range(8, 16):
            rt.call("stems_bus24", d5=kind, a1=s["stems_ring"])
            if kind in (8, 9):
                base = (kind - 8) * 32
                want = b"".join(b24(sx(bus[base + 2 * j + c])) for j in range(16) for c in (0, 1))
            elif kind in (10, 11):
                base = page + (IN_AB_OFF if kind == 10 else IN_CD_OFF) // 4
                want = b"".join(b24(sx(ring[base + 2 * j + c])) for j in range(16) for c in (0, 1))
            else:
                pair = IN_AB_OFF if kind < 14 else IN_CD_OFF
                ch = 0 if ((kind - 12) % 2 == 0) == bool(IN_A_IS_LEFT) else 1
                want = b"".join(b24(sx(ring[page + pair // 4 + ch + 2 * j])) for j in range(16))
            got = rt.rmem(s["stems_ring"], len(want))
            check(f"bus24: index {idx:#04x}, kind {kind}", got == want, f"{got[:9].hex()} vs {want[:9].hex()}")


ROW_ACTIONS = ["stems_action", None] + ["stems_source_action"] * 10 + ["stems_pair_action"] * 2 \
    + ["stems_switch_action"]                   # stems.s: the 15 rows' actions (the one-row pairs, 27 Oct 2026)
BOX_ON, BOX_OFF = "\x16", "\x15"                # the small UI font's checkbox glyphs, as PERSONALIZE draws them
FIELD_IN1, FIELD_IN2, FIELD_ST = 0, 1, 2        # stems.s: stems_field on a pair row


def row_value(rt, row):
    return rt.rmem(rt.r32(rt.s["stems_rows"] + 24 * row + 4), 16).split(b"\0")[0].decode("latin1")


@unit
def actions(rt):
    """stems_source_action and stems_switch_action: each row flips its bit
    and its checkbox follows; the last source stays on; every row is locked
    while recording (2) or saving (3); no action changes a row it isn't
    for, so the PEAK row (row 1, no action) can do nothing."""
    s = rt.s

    def press(row, state=0, name=None):
        rt.w32(s["stems_list"] + 0x0c, row)
        rt.w32(s["stems_state"], state)
        rt.call(name or ROW_ACTIONS[row])

    rt.w32(s["stems_tracks"], 0xff)
    rt.w32(s["stems_fmt"], 6)
    press(10)
    check("actions: MAIN on", rt.r32(s["stems_tracks"]) == 0x1ff and row_value(rt, 10) == BOX_ON,
          f"{rt.r32(s['stems_tracks']):#x} {row_value(rt, 10)!r}")
    for row in range(2, 10):
        press(row)
    check("actions: every track off while MAIN is on",
          rt.r32(s["stems_tracks"]) == 0x100 and row_value(rt, 9) == BOX_OFF)
    press(10)
    check("actions: the last source stays on", rt.r32(s["stems_tracks"]) == 0x100 and row_value(rt, 10) == BOX_ON)
    for state in (2, 3):
        press(9, state)
        press(14, state)
    check("actions: locked while recording and saving",
          rt.r32(s["stems_tracks"]) == 0x100 and rt.r32(s["stems_fmt"]) == 6)
    press(14)
    check("actions: 24 BIT on, its checkbox follows", rt.r32(s["stems_fmt"]) == 0b111 and row_value(rt, 14) == BOX_ON,
          f"{rt.r32(s['stems_fmt']):03b}")
    for name in ("stems_source_action", "stems_pair_action", "stems_switch_action"):
        for row in (0, 1):
            press(row, name=name)
    press(12, name="stems_source_action")
    press(14, name="stems_pair_action")
    press(12, name="stems_switch_action")
    check("actions: an action on a row not its own changes nothing",
          rt.r32(s["stems_tracks"]) == 0x100 and rt.r32(s["stems_fmt"]) == 0b111)


@unit
def pairs(rt):
    """stems_pair_action on the AB and CD rows (Yves's one-row pairs, 27 Oct
    2026): in stereo the first field turns the pair on or off; STEREO off
    splits it, A and B both as AB was; in mono each input is on or off on
    its own (bits 12-15 say which is left out, the pair's bit that one is
    on); STEREO on again joins them, on if either was; the last source
    stays on; locked while recording or saving."""
    s = rt.s

    def press(row, field, state=0):
        rt.w32(s["stems_list"] + 0x0c, row)
        rt.w32(s["stems_field"], field)
        rt.w32(s["stems_state"], state)
        rt.call("stems_pair_action")
        return rt.r32(s["stems_tracks"]), rt.r32(s["stems_fmt"])

    rt.w32(s["stems_tracks"], 0x001)
    rt.w32(s["stems_fmt"], 0b110)
    steps = [
        ("AB on", 12, FIELD_IN1, (0x401, 0b110)),
        ("AB STEREO off: A and B both on", 12, FIELD_ST, (0x401, 0b100)),
        ("B off: A alone", 12, FIELD_IN2, (0x2401, 0b100)),
        ("A off too: the pair off", 12, FIELD_IN1, (0x001, 0b100)),
        ("B on: B alone", 12, FIELD_IN2, (0x1401, 0b100)),
        ("AB STEREO on: AB on", 12, FIELD_ST, (0x1401, 0b110)),
        ("AB STEREO off again: A and B both on", 12, FIELD_ST, (0x401, 0b100)),
        ("CD on", 13, FIELD_IN1, (0xc01, 0b100)),
        ("CD STEREO off", 13, FIELD_ST, (0xc01, 0b000)),
        ("C off: D alone", 13, FIELD_IN1, (0x4c01, 0b000)),
        ("D off: CD off", 13, FIELD_IN2, (0x0401, 0b000)),
    ]
    for what, row, field, want in steps:
        got = press(row, field)
        check(f"pairs: {what}", got == want, f"{got[0]:#06x} {got[1]:03b}, want {want[0]:#06x} {want[1]:03b}")
    rt.w32(s["stems_tracks"], 0x2400)                   # A alone, the last source
    mono = press(12, FIELD_IN1)
    rt.w32(s["stems_tracks"], 0x0400)
    rt.w32(s["stems_fmt"], 0b110)                       # AB alone, in stereo
    got = press(12, FIELD_IN1)
    check("pairs: the last source stays on (A alone in mono, then AB in stereo)",
          (mono, got) == ((0x2400, 0b000), (0x0400, 0b110)), f"{mono[0]:#06x} {got[0]:#06x} {got[1]:03b}")
    for state in (2, 3):
        for field in (FIELD_IN1, FIELD_IN2, FIELD_ST):
            got = press(12, field, state)
    check("pairs: locked while recording and saving", got == (0x0400, 0b110), f"{got[0]:#06x} {got[1]:03b}")
    rt.w32(s["stems_tracks"], 0x0401)
    got = press(12, FIELD_IN2)
    check("pairs: in stereo there is no second input", got == (0x0401, 0b110), f"{got[0]:#06x} {got[1]:03b}")


KUP, KDOWN, KLEFT, KRIGHT = 0x33, 0x20, 0x34, 0x21     # the panel's key codes (tools/panel/key_map.json)


@unit
def cursor(rt):
    """stems_ud and stems_lr, the window closed (no draw): UP and DOWN skip
    PEAK and scroll five rows; LEFT and RIGHT pick a pair row's field, only
    the ones it has (AB and STEREO in stereo; A, B and STEREO in mono), and
    stop at either end; DOWN or UP onto the other pair keeps the field when
    it has it; any other row puts it back on the first."""
    s = rt.s
    rt.w32(s["stems_win"], 0)
    rt.w32(s["stems_fmt"], 0b110)
    rt.call("stems_enter")

    def at():
        return (rt.r32(s["stems_list"] + 0x0c), rt.r32(s["stems_list"] + 0x04), rt.r32(s["stems_field"]))

    def key(k, n=1):
        for _ in range(n):
            rt.call("stems_lr" if k in (KLEFT, KRIGHT) else "stems_ud", k)
        return at()

    check("cursor: STEMS opens on STEM REC", at() == (0, 0, 0), f"{at()}")
    check("cursor: DOWN skips PEAK onto T1", key(KDOWN) == (2, 0, 0), f"{at()}")
    check("cursor: UP from T1 back on STEM REC", key(KUP) == (0, 0, 0), f"{at()}")
    check("cursor: DOWN 5 times: CUE, the list scrolled to MAIN", key(KDOWN, 5) == (6, 2, 0), f"{at()}")
    walked = [key(KDOWN)[0] for _ in range(10)]
    check("cursor: DOWN to 24 BIT and it stays there", walked == [7, 8, 9, 10, 11, 12, 13, 14, 14, 14] and
          at()[1] == 10, f"{walked}, top {at()[1]}")
    check("cursor: LEFT and RIGHT on 24 BIT do nothing", key(KRIGHT) == (14, 10, 0) and key(KLEFT) == (14, 10, 0),
          f"{at()}")
    key(KUP, 2)
    check("cursor: on AB in stereo, RIGHT goes to STEREO and stops there", key(KRIGHT) == (12, 10, FIELD_ST)
          and key(KRIGHT) == (12, 10, FIELD_ST), f"{at()}")
    check("cursor: LEFT back to AB, and it stops there", key(KLEFT) == (12, 10, FIELD_IN1)
          and key(KLEFT) == (12, 10, FIELD_IN1), f"{at()}")
    rt.w32(s["stems_fmt"], 0b100)                       # AB in mono
    check("cursor: in mono RIGHT goes A, B, STEREO", [key(KRIGHT)[2] for _ in range(3)] == [1, 2, 2], f"{at()}")
    check("cursor: STEREO kept onto CD", key(KDOWN) == (13, 10, FIELD_ST), f"{at()}")
    key(KUP)
    key(KLEFT)
    check("cursor: B onto CD in stereo is CD's first field", key(KDOWN) == (13, 10, FIELD_IN1), f"{at()}")
    key(KRIGHT)
    check("cursor: off a pair row the field goes back to the first", key(KDOWN) == (14, 10, 0)
          and key(KUP) == (13, 10, 0), f"{at()}")
    key(KUP, 12)
    check("cursor: UP to the top shows PEAK again", at() == (0, 0, 0), f"{at()}")


MASTER_TRK = 0x80000034                         # stems.s: non-zero = MASTER TRACK on


@unit
def master_t8(rt):
    """MASTER TRACK on (the master design, 7 Oct 2026): T8's value reads
    MASTER and its YES changes nothing; off again, it reads its bit; a take
    latched with it on leaves T8 out, and T8 alone becomes MAIN."""
    s = rt.s

    def label():
        return row_value(rt, 9)

    def master(on):
        rt.wmem(MASTER_TRK, bytes([1 if on else 0]))
        rt.call("stems_m8check")

    rt.w32(s["stems_state"], 0)
    rt.w32(s["stems_tracks"], 0x81)
    rt.w32(s["stems_m8last"], 0)
    master(True)
    check("master_t8: on, T8's value reads MASTER", label() == "MASTER", label())
    rt.w32(s["stems_list"] + 0x0c, 9)
    rt.call("stems_source_action")
    check("master_t8: on, T8's YES changes nothing", rt.r32(s["stems_tracks"]) == 0x81 and label() == "MASTER",
          f"{rt.r32(s['stems_tracks']):#x} {label()}")
    for src, want in ((0x81, [0]), (0x80, [8]), (0xff, list(range(7))), (0x380, [8, 9])):
        rt.w32(s["stems_tracks"], src)
        rt.w32(s["stems_fmt"], 6)
        rt.call("stems_layout")
        kinds = [rt.r32(s["stems_ftab"] + 4 * i) >> 24 for i in range(rt.r32(s["stems_nf"]))]
        check(f"master_t8: on, sources {src:#05x} latch kinds {want}", kinds == want, f"{kinds}")
    rt.w32(s["stems_tracks"], 0x81)
    master(False)
    check("master_t8: off again, T8's row reads its bit", label() == BOX_ON, repr(label()))
    rt.call("stems_layout")
    kinds = [rt.r32(s["stems_ftab"] + 4 * i) >> 24 for i in range(rt.r32(s["stems_nf"]))]
    check("master_t8: off, T8 is a source again", kinds == [0, 7], f"{kinds}")


if __name__ == "__main__":
    sys.exit(main())
