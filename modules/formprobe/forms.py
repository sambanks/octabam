"""FORM PROBE's rungs and test vectors: the one place to add a form.

A rung is one instruction, run once for each vector from known registers and
memory. `cfg` says where the address registers point:

    LINEAR          r0..r6 at scratch + 2, 6, 10 .. 26, linear, in X
    modulo(m, at)   r0..r6 all at scratch + at, every M register = m
    y=True          the same scratch, in Y (the FX1 slot's own buffer)
    p=True          r4 and r5 on the probe's own table in P
    pre="tst a"     one more instruction, of one word, just before the form: a
                    condition for it to read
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
    pre: str = ""               # an instruction run just before the form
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
    # ---- LOFI2, the pass-by-pass engine: the forms no other octabam module, register
    # row or earlier LOFI2 has (moves between registers alone left out) --------
    *(Rung(f, LOFI2) for f in (
        "abs a b,y0",
        "abs b (r4)+n4",
        "abs b (r5)+n5",
        "add x0,a x:(r0)+,y1",
        "add x0,b a,x:(r4)",
        "add x1,b b,x:(r5)+n5",
        "add x1,b r3,y1",
        "add y1,a x:(r2)+,x0",
        "and y1,a b,r3",
        "asl a b,x0",
        "asl b n3,y1",
        "asl b x:(r4)+,a",
        "asl x0,b,b",
        "asr a x:(r0+n0),b",
        "asr a x:(r5)+,x1",
        "asr b r3,y0",
        "asr b x:(r4)+,x0",
        "asr x0,a,a",
        "asr x0,b,b",
        "cmp x1,b x0,x:(r0)+",
        "mac -x0,y1,a (r4)+n4",
        "mac -y0,x0,a",
        "mac -y1,x1,b r5,y1",
        "mac x1,x0,a",
        "mac x1,x0,a b,x:(r4)- b,y0",
        "mac x1,x0,a x:(r0)-,y1",
        "mac x1,x0,b",
        "mac x1,x0,b x:(r0+n0),a",
        "mac x1,y0,b y0,x:(r1)+",
        "mac x1,y0,b y0,x:(r1)+n1",
        "mac y0,x0,a x:(r0),x1",
        "mac y0,x0,a x:(r4)+,x0",
        "mac y0,x0,b x:(r1)+,x0",
        "mac y1,x1,a y1,x:(r1)+",
        "mac y1,y0,a (r5)+n5",
        "mac y1,y0,b r4,n5",
        "maci #>$633333,x0,a",
        "maci #>$633333,y1,b",
        "move a,x:(r5)+n5",
        "move x0,x:(r5)+",
        "move x1,x:(r1)+n1",
        "move x:(r2)+,x0 a,y1",
        "move x:(r3),a0",
        "move x:(r4)+,x1",
        "move x:(r5)+,x1",
        "mpy x1,x0,a b,y1",
        "mpy x1,x0,a x:(r1)-n1,x0",
        "mpy x1,x0,a x:(r1)-n1,x0 a,y1",
        "mpy x1,x0,a x:(r2)+n2,x0 b,y0",
        "mpy x1,x0,b x:(r1),x0",
        "mpy x1,x0,b x:(r1),x0 b,y0",
        "mpy x1,x0,b x:(r5)+,x1",
        "mpy x1,y0,a x:(r0)-,x1",
        "mpy x1,y0,b (r4)-n4",
        "mpy x1,y0,b b1,x0",
        "mpy y1,x1,a a,x0",
        "mpy y1,x1,b r2,x0",
        "mpy y1,y0,b a,x1",
        "mpyi #>$600000,x0,a",
        "mpyi #>$039052,x1,a",
        "mpyi #>$1ccccd,y0,b",
        "neg a b1,y1",
        "neg b a,x0",
        "rnd a n2,y0",
        "rnd b (r4)+n4",
        "sub b,a x:(r0)+,x1",
        "sub x0,a x:(r1),x0",
        "sub x0,b a,x:(r1)+",
        "sub x0,b x:(r1)+,x0",
        "sub x1,a x:(r2)+n2,y1",
        "sub y0,b a0,x:(r3)",
        "sub y1,b a,x:(r0)+",
        "tfr x0,a a,y0",
        "tfr x0,a b,y0",
        "tfr x0,a r3,b",
        "tfr x0,a x:(r0)+n0,x0",
        "tfr x0,b b,x1",
        "tfr x0,b r4,y1",
        "tfr y0,b (r3)+n3",
        "tfr y1,a a,x0",
        "tfr y1,b a,x1",
        "tfr y1,b b,x0")),
    Rung("move p:(r4),y1", LOFI2, p=True),
    Rung("move p:(r5+n5),y0", LOFI2, p=True),
    Rung("move x:(r1-$c),y1", LOFI2, start=14, note="a displacement below the pointer: stock has it above only"),
    Rung("move x:(r1-$b),y0", LOFI2, start=14),
    Rung("tge r1,r2", LOFI2, pre="tst a", note="taken and not taken: tst a sets the condition"),
    # ---- address wraps --------------------------------------------------------
    Rung("move x:-(r2),x0", MODULO, start=0, step=0, mod=63, zero=True, unknown=("x0",),
         note="a ring of 64 at address 0, stepped below its base: the emulator once left the ring here and the chip "
              "did not (TRAPS.md, the vendored DSP AGU). It passes on a unit and on today's emulator"),
    modulo("move x:-(r2),x0", MODULO, 7, 0, "the same step at the base of a ring of 8 in the scratch"),
    modulo("sub x0,a x:(r1)+,x0", MODULO, 39, 39, "LOFI2's Hilbert ring of 40, stepping off the end"),
    modulo("mpy y1,y0,a y0,x:(r2)+", MODULO, 39, 39, "the same ring, a store"),
    modulo("move x:(r2+n2),x0", MODULO, 39, 38, "the same ring, an indexed read past the end"),
    modulo("mpy x1,x0,a x:(r1)-n1,x0 a,y1", MODULO, 39, 1, "the pass-by-pass engine's ring step, back past the base"),
    modulo("mac x1,y0,b y0,x:(r1)+n1", MODULO, 39, 38, "... and forward past the end"),
    modulo("move x:(r1-$c),y1", MODULO, 39, 5, "... and a displacement below the base"),
    # ---- last, because an image that used the first one once wedged a unit -----
    Rung("move a,y:(r3)+", YMEM, y=True, note="stock runs it"),
    Rung("move a,y:(r3+$1)", YMEM, y=True, note="image 44's store (TRAPS.md trap-chip-form); never pinned on the form"),
]

# a2 a1 a0  b2 b1 b0  x0 x1  y0 y1. The low six bits of x0 and y0 are a shift count
# in some forms, so they stay in 0..55, what the manual allows.
VECTORS = [
    ("small",     (0x00, 0x123456, 0x789ABC, 0x00, 0x345678, 0x9ABCDE, 0x200001, 0x155555, 0x10000C, 0x2AAAAB)),
    ("negative",  (0xFF, 0x876543, 0x210FED, 0xFF, 0xCBA987, 0x654321, 0xC00003, 0xEAAAAB, 0xF00001, 0xD55555)),
    ("limiting",  (0x01, 0x000000, 0x000001, 0xFE, 0xFFFFFF, 0xFFFFFF, 0x7FFFF7, 0x800001, 0x7FFFD8, 0x800001)),
    ("extremes",  (0x00, 0x7FFFFF, 0xFFFFFF, 0xFF, 0x800000, 0x000000, 0x800000, 0x800000, 0x800000, 0x800000)),
    ("zero",      (0x00, 0x000000, 0x000000, 0x00, 0x000000, 0x000000, 0x000000, 0x000000, 0x000000, 0x000000)),
    ("overflow",  (0x7F, 0xFFFFFF, 0xFFFFFF, 0x80, 0x000000, 0x000000, 0x7FFFF7, 0x7FFFFF, 0x7FFFE0, 0x7FFFFF)),
    ("halves",    (0x00, 0x400000, 0x000000, 0xFF, 0xC00000, 0x000000, 0x400000, 0xC00000, 0x400003, 0xC00000)),
    ("mixed",     (0xFF, 0x5A5A5A, 0xC3C3C3, 0x00, 0xA5A5A5, 0x3C3C3C, 0x9E3769, 0x61C886, 0xB54C2F, 0x4AB3D1)),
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
