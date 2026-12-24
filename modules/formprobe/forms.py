"""FORM PROBE's rungs and test vectors: the one place to add a form.

A rung is one instruction, run once for each vector from known registers and
memory. `cfg` says where the address registers point:

    LINEAR          r0..r6 at scratch + 2, 6, 10 .. 26, linear, in X
    modulo(m, at)   r0..r6 all at scratch + at, every M register = m
    y=True          the same scratch, in Y (the FX1 slot's own buffer)
    p=True          r5 on the probe's own table in P
    zero=True       r0..r6 from address 0 of X, which is the system's: loads only,
                    and the word loaded is not judged (`unknown`)

n0..n6 are 1, 2, 3, 1, 2, 3, 1 in every rung.
"""
from dataclasses import dataclass

SCRATCH = 40                    # words of memory a form may touch (a modulo of 40 fits)
SENT = 32                       # ... and how many of them each result carries


@dataclass(frozen=True)
class Rung:
    asm: str
    group: str
    start: int = 2
    step: int = 4
    mod: int = 0                # the M registers' value, 0: linear
    y: bool = False
    p: bool = False
    zero: bool = False
    unknown: tuple = ()         # registers whose value cannot be known here
    note: str = ""
    wrong: bool = False         # the decoder expects a deliberately wrong answer

    @property
    def cfg(self):
        return (self.start | self.step << 6 | self.mod << 9 | int(self.y) << 17 | int(self.p) << 18 | int(self.zero) << 19)


def modulo(asm, group, mod, at, note):
    return Rung(asm, group, start=at, step=0, mod=mod, note=note)


CONTROL = "control"
LOFI2 = "LOFI2"
MODULO = "modulo"
YMEM = "Y memory"

RUNGS = [
    # ---- the instrument -----------------------------------------------------
    Rung("move x0,a", CONTROL, note="stock runs it: must pass"),
    Rung("move x0,a", CONTROL, wrong=True, note="the expected answer is wrong by one bit on purpose: must be reported"),
    # ---- LOFI2's forms with no stock site, register row or other octabam user
    *(Rung(f, LOFI2) for f in (
        "add x0,a x:(r4)+,b",
        "add y0,a x:(r4)+,y0",
        "add y0,b x:(r4)+,y0",
        "asl y0,b,b",
        "asr a x:(r0)-,b",
        "asr y0,b,b",
        "clr a a,x0",
        "clr b b,x1",
        "mac -x0,y1,a x:(r4)+,y0",
        "mac -y1,y0,a x0,x:(r3)+",
        "mac y1,y0,a x:(r4)+,y0",
        "move x:(r2+n2),x0",
        "move x:(r4)+,a0",
        "move x:(r4)+,b0",
        "move y1,n5",
        "mpy x0,y1,a b1,n5",
        "mpy y0,x0,a b,y0",
        "mpy y1,x1,a b,x1",
        "mpy y1,y0,a b,y0",
        "mpy y1,y0,a y0,x:(r2)+",
        "mpy y1,y0,b y0,x:(r2)+",
        "sub x0,a x:(r1)+,x0",
        "sub x0,b a,x:(r0)+",
        "sub x1,b x:(r1)+,x1",
        "sub y0,a x0,x:(r3)+",
        "tfr x0,a b,x0",
        "tfr x0,a b0,x:(r3)+",
        "tfr x0,a x:(r0)-,x1",
        "tfr x1,b x:(r0)+,y0")),
    Rung("move p:(r5+n5),y1", LOFI2, p=True),
    # ---- address wraps --------------------------------------------------------
    Rung("move x:-(r2),x0", MODULO, start=0, step=0, mod=63, zero=True, unknown=("x0",),
         note="a ring of 64 at address 0, stepped below its base: the emulator once left the ring here and the chip "
              "did not (TRAPS.md, the vendored DSP AGU). It passes on a unit and on today's emulator"),
    modulo("move x:-(r2),x0", MODULO, 7, 0, "the same step at the base of a ring of 8 in the scratch"),
    modulo("sub x0,a x:(r1)+,x0", MODULO, 39, 39, "LOFI2's Hilbert ring of 40, stepping off the end"),
    modulo("mpy y1,y0,a y0,x:(r2)+", MODULO, 39, 39, "the same ring, a store"),
    modulo("move x:(r2+n2),x0", MODULO, 39, 38, "the same ring, an indexed read past the end"),
    # ---- last, because an image that used the first one once wedged a unit -----
    Rung("move a,y:(r3)+", YMEM, y=True, note="stock runs it"),
    Rung("move a,y:(r3+$1)", YMEM, y=True, note="image 44's store (TRAPS.md trap-chip-form); never pinned on the form"),
]

# a2 a1 a0  b2 b1 b0  x0 x1  y0 y1. y0's low six bits are a shift count in two
# forms, so they stay in 0..55, what the manual allows.
VECTORS = [
    ("small",     (0x00, 0x123456, 0x789ABC, 0x00, 0x345678, 0x9ABCDE, 0x200001, 0x155555, 0x10000C, 0x2AAAAB)),
    ("negative",  (0xFF, 0x876543, 0x210FED, 0xFF, 0xCBA987, 0x654321, 0xC00003, 0xEAAAAB, 0xF00001, 0xD55555)),
    ("limiting",  (0x01, 0x000000, 0x000001, 0xFE, 0xFFFFFF, 0xFFFFFF, 0x7FFFFF, 0x800001, 0x7FFFD8, 0x800001)),
    ("extremes",  (0x00, 0x7FFFFF, 0xFFFFFF, 0xFF, 0x800000, 0x000000, 0x800000, 0x800000, 0x800000, 0x800000)),
    ("zero",      (0x00, 0x000000, 0x000000, 0x00, 0x000000, 0x000000, 0x000000, 0x000000, 0x000000, 0x000000)),
    ("overflow",  (0x7F, 0xFFFFFF, 0xFFFFFF, 0x80, 0x000000, 0x000000, 0x7FFFFF, 0x7FFFFF, 0x7FFFE0, 0x7FFFFF)),
    ("halves",    (0x00, 0x400000, 0x000000, 0xFF, 0xC00000, 0x000000, 0x400000, 0xC00000, 0x400003, 0xC00000)),
    ("mixed",     (0xFF, 0x5A5A5A, 0xC3C3C3, 0x00, 0xA5A5A5, 0x3C3C3C, 0x9E3779, 0x61C886, 0xB54C2F, 0x4AB3D1)),
]
REGS = ("a2", "a1", "a0", "b2", "b1", "b0", "x0", "x1", "y0", "y1")


def _noise(seed, n):
    out = []
    for _ in range(n):
        seed = (seed * 0x5DEECE66D + 0xB) & ((1 << 48) - 1)
        out.append(seed >> 24 & 0xFFFFFF)
    return out


MEMORY = _noise(0x0C7AB4, SCRATCH)      # the scratch before every test, in X and in Y
PWORDS = _noise(0x0F0B5, 8)             # what a p: read finds
