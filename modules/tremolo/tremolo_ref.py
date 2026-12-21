"""TREMOLO -- the integer reference the DSP is proven against
(tools/verify/verify_tremolo.py), and the source of the module's P table
(manifest.py loads it from here).

An amplitude tremolo that becomes an auto-pan as WID goes to 127. The
listening model is tremolo.dsp (Faust, continuous-time); this file is the
DSP's own arithmetic, block by block, in its integers, so the gate can ask
for bit-exactness rather than a tolerance.

Per block (BLOCK samples: 16 on the unit, 15 in the gates):

  * the phase: FREE and TRIG advance it by n7 inc, inc from the SPD table
    (0.125 x 2^(7k/127) Hz); CLK and CTRG by n7 inc, inc from the track's
    tempo (stock's tempo24 in the record) and the division SPD selects.
    TRIG and CTRG
    resets it to 0 (the gain's peak) on a block whose voice word carries the
    trig bit (the stock record pass sets it on the frame a trig starts the
    track's sample);
    CLK takes it from the published clock position on the blocks the
    position changes, and free-runs at the tempo while it does not
    (transport stopped, or no ColdFire publisher at all);
  * the shape at the block's END phase plus SPH (k/128 of a cycle; 0 is
    the full-level point TRIG restarts at), per channel (R leads by WID):
    c in [0, 1], 1 = full level. SKEW s splits the cycle: v falls 1 -> 0
    over [0, s), rises 0 -> 1 over [s, 1). TRI c = v; SINE c = sin^2(pi/2 v)
    (a table); SQR c = 1 on [0, s), 0 after (so SKEW is its duty); RND a new
    uniform level each half cycle and, in TRIG and CTRG, on each trig, R =
    L - w n (L's complement at WID 127);
  * SLEW: a one-pole on c, coefficient min(1, dphi / q), q = (SLEW/128)/4;
  * the depth: u = d (1 - c), d = DEP/127; the edge: u moves at most a full
    swing in 2 ms (n7 / 88.2 a block), which catches every discontinuity
    (SQR, the ramps' resets, RND steps, TRIG and CLK jumps, DEP jumps);
  * the gain law: g = cos(pi/2 u), carried as -h = g - 1 (a table, -1.0
    exact at u = 1), so out = x + x(-h): DEP 0 is the dry, bit for bit,
    and u = 1 is silence, exactly; in antiphase at full depth gL^2 + gR^2
    = 1 wherever R's c is L's complement;
  * the walk: -h steps a 16th of the way to the block's target each sample,
    snapped onto it when within 16 LSBs (so the dry returns exactly).

The record words TREMOLO reads (r6 = this instance's parameter block):
  r6+$0..$5  SPD DEP SLEW WID SKEW SPH (page 1, knob << 16 | LFO fraction << 8)
  r6+$c      SHP, bits 22-16 (page 2 slot 6)
  r6+$d      SYNC, bits 22-16 (page 2 slot 8)
  bits 14-8 of r6+$c, $d, $e (page 2 slots 7, 9, 11): the CLOCK position's
             bits 22-16, 15-9 and 8-2 (published by the ColdFire unit)
  r6+$18     the record's word 30, the voice word: bit 15 is the trig (FX1;
             FX2 reads r6+$12)
  r6+$19     tempo24 << 8 (FX1; FX2 reads r6+$13: the same record word 31)
The clock position is the place in a 48-beat window, 23 bits (48 is the
least common window of the divisions, so the phase never steps at its wrap).
"""
import math

FS = 44100.0
BLOCK = 15          # the gates' block; the unit's is 16
WALK_SHIFT = 4      # the gain walks a 16th of the way to its target a sample
Q23 = 1 << 23
ONE = 0x7FFFFF
WORD = 0xFFFFFF

SHAPES = {"SINE": 0, "TRI": 1, "SQR": 2, "RND": 3}
SYNCS = {"FREE": 0, "TRIG": 1, "CLK": 2, "CTRG": 3}

LFSR_MASK = 0xE10000
LFSR_STEPS = 16
SEEDS = {"A": 0x6A3F15, "B": 0x2D9C8B}   # odd, per payload (the asm's subst)


def lfsr_seed(r7, payload="A"):
    """the DSP's init: the payload's word eor r7 << 8 (odd, never zero)"""
    return SEEDS[payload] ^ ((r7 << 8) & WORD)


DEFAULT_SEED = lfsr_seed(0x6100)   # FX1 track 1 on payload A


# ---- the knob laws ---------------------------------------------------------
def spd_hz(k):
    """SPD in FREE and TRIG: 0.125 Hz at 0 to 16 Hz at 127 (18.1 steps an
    octave); the table's last entry, k = 128, continues the law."""
    return 0.125 * 2.0 ** (7.0 * k / 127.0)


# CLK: 14 divisions, slowest first, in quarter notes; M = 48 / beats, the
# cycles a 48-beat window holds (all integers: the window is their LCM)
# Slowest first, sorted by period, so the rate rises monotonically with SPD
# (1/8. is slower than 1/4T, 1/16. than 1/8T).
DIV_NAMES = ("4 BAR", "2 BAR", "1 BAR", "1/2", "1/4.", "1/4", "1/8.",
             "1/4T", "1/8", "1/16.", "1/8T", "1/16", "1/16T", "1/32")
DIV_BEATS = (16, 8, 4, 2, 1.5, 1, 0.75, 2 / 3, 0.5, 0.375, 1 / 3, 0.25, 1 / 6, 0.125)
assert all(a > b for a, b in zip(DIV_BEATS, DIV_BEATS[1:]))
DIV_M = tuple(int(round(48 / b)) for b in DIV_BEATS)
NDIV = len(DIV_M)
WINDOW_BEATS = 48
DIV_SEL = 0x0E0000          # 14/128: idx = floor(k 14 / 128)


def div_index(word):
    k = (word & 0x7F0000)
    return ((k * DIV_SEL) >> 23) >> 16


KS = tuple(4 * i for i in range(33))
INC = tuple(int(round(spd_hz(k) / FS * Q23)) for k in KS)       # cycles/sample, Q23
# sin^2(pi/2 v), v = i/32: SINE's level
SIN2 = tuple(min(ONE, int(round(math.sin(math.pi / 2 * i / 32) ** 2 * Q23))) for i in range(33))
# -(1 - cos(pi/2 u)), u = i/32: the gain law, carried negative so -1.0 is exact
NEGH = tuple((-int(round((1 - math.cos(math.pi / 2 * i / 32)) * Q23))) & WORD for i in range(33))
NEGH = NEGH[:32] + (0x800000,)
# CLK's increment per unit of the tempo word (tempo24 << 8), times 16:
# inc = (w DIVK16) >> 27
DIVK16 = tuple(int(round(m * Q23 / (24 * 60 * FS * WINDOW_BEATS) * Q23 / 256 * 16)) for m in DIV_M)

TABLE = INC + SIN2 + NEGH + DIV_M + DIVK16
T_INC, T_SIN2, T_NEGH, T_M, T_DIVK = 0, 33, 66, 99, 99 + NDIV

D_SCALE = 0x408103          # ~ 64/127 rounded up: lead = word D_SCALE (0x400000 at 127, exact antiphase), d = 2 (word D_SCALE), saturating
EDGE_PER_SAMPLE = int(round(Q23 / (0.002 * FS)))   # a full swing in 2 ms
SKEW_MIN, SKEW_MAX = 0x008000, 0x7F8000            # 1/256 .. 255/256
RECIP_NUM = 0x007FFF                               # ~1/256: r = (1/256)/s, so 1/s = 256 r


# ---- the DSP's integer primitives -----------------------------------------
def s24(v):
    v &= WORD
    return v - (1 << 24) if v & 0x800000 else v


def mpy(a, b):
    """mpy x0,y1,a then a1: the floor of a b / 2^23 (both signed Q23)"""
    return (s24(a) * s24(b)) >> 23


def mpy2(a, b):
    """mpy x0,y1,a / asl #1 / a1: the floor of 2 a b / 2^23"""
    return (2 * s24(a) * s24(b)) >> 23


def sat(v):
    return max(-Q23, min(ONE, v))


def tab(base, word):
    """vb_tab: a 33-word table read at bits 22-18 of a word, interpolated by
    bits 17-8 (Q23), the product floored, then T[i] added"""
    u = word & 0x7FFF00
    i = u >> 18
    f = (u & 0x03FF00) << 5
    t0 = s24(TABLE[base + i])
    t1 = s24(TABLE[base + min(i + 1, 32)]) if i < 32 else t0
    return t0 + mpy(f, t1 - t0)


def div24(num, den):
    """the DSP's 24-step div: num < den, both positive Q23 -> the quotient Q23"""
    assert 0 <= num < den
    return (num << 23) // den


class Lfsr:
    def __init__(self, seed):
        self.s = seed

    def draw(self):
        for _ in range(LFSR_STEPS):
            lsb = self.s & 1
            self.s >>= 1
            if lsb:
                self.s ^= LFSR_MASK
        return s24(self.s)


class Tremolo:
    def __init__(self, SPD=80, DEP=96, SLEW=0, WID=0, SKEW=64, SPH=0, SHP=0, SYNC=0,
                 seed=None, fx2=False):
        self.k = dict(SPD=SPD, DEP=DEP, SLEW=SLEW, WID=WID, SKEW=SKEW, SPH=SPH, SHP=SHP, SYNC=SYNC)
        self.words = {}             # raw knob words, overriding the clean k << 16
        self.tempo24 = 120 * 24
        self.pos = 0                # the published clock position (23 bits, bits 1-0 zero)
        self.trig = False           # the voice word's trig bit, this block
        self.fx2 = fx2
        self.phi = 0
        self.last_pos = 0
        self.cs = [0, 0]
        self.ulim = [0, 0]
        self.g = [0, 0]             # -h, running
        self.slope = [0, 0]
        self.rnd = [ONE, ONE]
        self.noise = Lfsr(DEFAULT_SEED if seed is None else seed)
        self.skew_cache = None
        self.last_shp = 0
        self.r1 = self.r2 = 0
        self.primed = False
        self.trace = []

    def set(self, **kw):
        self.k.update(kw)
        for name in kw:
            self.words.pop(name, None)

    def word(self, name):
        if name in self.words:
            return self.words[name]
        return (self.k[name] << 16) & WORD

    def block(self, n7=BLOCK):
        spd = self.word("SPD")
        shp = min(3, (self.k["SHP"] & 0x7F))
        sync = min(3, (self.k["SYNC"] & 0x7F))
        # ---- the phase ----------------------------------------------------
        if sync >= 2:                       # CLK and CTRG: the tempo's divisions
            j = div_index(spd)
            w = (self.tempo24 << 8) & WORD
            inc = (w * DIVK16[j]) >> 27
        else:
            inc = tab(T_INC, spd)
        dphi = inc * n7
        phi0 = self.phi
        if not self.primed:
            self.last_pos = self.pos
        if sync in (1, 3) and self.trig:    # TRIG and CTRG
            phi0 = 0
        if sync == 2 and self.pos != self.last_pos:
            m = DIV_M[div_index(spd)]
            phi0 = (self.pos * m) & ONE
        self.last_pos = self.pos
        phi1 = (phi0 + dphi) & ONE
        self.phi = phi1
        # ---- SPH: an offset the shapes see (k/128 of a cycle) ------------
        sph = self.word("SPH") & 0x7FFF00
        p0 = (phi0 + sph) & ONE
        p1 = (phi1 + sph) & ONE
        # ---- SKEW's reciprocals (recomputed when the word moves) -----------
        sw = self.word("SKEW") & 0x7FFF00
        if sw != self.skew_cache:
            s = max(SKEW_MIN, min(SKEW_MAX, sw))
            self.s = s
            self.r1 = div24(RECIP_NUM, s)               # (1/256)/s
            self.r2 = div24(RECIP_NUM, Q23 - s)         # (1/256)/(1-s)
            self.skew_cache = sw
        lead = mpy(self.word("WID") & 0x7FFF00, D_SCALE)
        # ---- the shape -------------------------------------------------------
        c = [0, 0]
        if shp == 3:
            fresh = not self.primed or self.last_shp != 3 or (sync in (1, 3) and self.trig)
            if fresh or (p0 >> 22) != (p1 >> 22):
                n = self.noise.draw()
                cl = (n >> 1) + 0x400000                # (n + 1)/2
                cr = cl - mpy2(lead, n)                 # cl - w n, w = 2 lead
                self.rnd = [min(ONE, max(0, cl)), min(ONE, max(0, cr))]
            c = list(self.rnd)
        else:
            for ch in (0, 1):
                ph = (p1 + (lead if ch else 0)) & ONE
                c[ch] = self.shape(shp, ph)
        # ---- SLEW ------------------------------------------------------------
        q = (self.word("SLEW") & 0x7FFF00) >> 2
        kc = ONE if dphi >= q else div24(dphi, q)
        for ch in (0, 1):
            if not self.primed:
                self.cs[ch] = c[ch]
            else:
                self.cs[ch] += mpy(c[ch] - self.cs[ch], kc)
        # ---- the depth and the edge ------------------------------------------
        dw = self.word("DEP") & 0x7FFF00
        d = sat(mpy2(dw, D_SCALE))
        edge = EDGE_PER_SAMPLE * n7
        target = [0, 0]
        for ch in (0, 1):
            u = mpy(d, ONE - self.cs[ch])
            if not self.primed:
                self.ulim[ch] = u
            else:
                du = max(-edge, min(edge, u - self.ulim[ch]))
                self.ulim[ch] += du
            target[ch] = tab(T_NEGH, self.ulim[ch])
        # ---- the walk ----------------------------------------------------------
        for ch in (0, 1):
            if not self.primed:
                self.g[ch] = target[ch]
            diff = target[ch] - self.g[ch]
            if abs(diff) < 16:
                self.g[ch] = target[ch]
                self.slope[ch] = 0
            else:
                self.slope[ch] = (diff + 8) >> WALK_SHIFT
        self.last_shp = shp
        self.trace.append((phi1, c[0], c[1], self.ulim[0], self.ulim[1], target[0], target[1]))
        self.primed = True

    def shape(self, shp, ph):
        """c in [0, 1] (Q23) of SINE, TRI or SQR at phase ph"""
        s = self.s
        if shp == 2:
            return ONE if ph < s else 0
        if ph < s:
            v = ONE - ((ph * self.r1) >> 15)            # 1 - ph / s
        else:
            v = ((ph - s) * self.r2) >> 15              # (ph - s) / (1 - s)
        v = max(0, min(ONE, v))
        if shp == 1:
            return v
        return max(0, min(ONE, tab(T_SIN2, v)))

    def process(self, L, R, changes=None, n7=BLOCK):
        """L, R: lists of Q23 ints. changes: {sample: {knob or 'pos'/'trig'/
        'tempo24': value}}, applied at the block that contains it."""
        outL, outR = [], []
        for n in range(len(L)):
            if n % n7 == 0:
                if changes:
                    for at, kw in changes.items():
                        if n <= at < n + n7:
                            kw = dict(kw)
                            for extra in ("pos", "trig", "tempo24"):
                                if extra in kw:
                                    setattr(self, extra, kw.pop(extra))
                            self.set(**kw)
                self.block(n7)
            out = []
            for ch, x in ((0, L[n]), (1, R[n])):
                self.g[ch] += self.slope[ch]
                out.append(sat(x + mpy(x, self.g[ch])))
            outL.append(out[0])
            outR.append(out[1])
        return outL, outR


if __name__ == "__main__":
    print("table words:", len(TABLE))
    for k in (0, 36, 64, 80, 97, 127):
        print(f"SPD {k}: {spd_hz(k):.3f} Hz, inc {tab(T_INC, k << 16)}")
    for k in (0, 20, 50, 76, 104, 127):
        print(f"SPD {k} in CLK: {DIV_NAMES[div_index(k << 16)]}")
    print("lead at WID 127:", hex(mpy(127 << 16, D_SCALE)), " d at DEP 127:", hex(sat(mpy2(127 << 16, D_SCALE))))
    print("edge per 16-sample block:", EDGE_PER_SAMPLE * 16)
