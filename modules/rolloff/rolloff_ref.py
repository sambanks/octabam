"""ROLLOFF -- the integer reference the DSP is proven against
(tools/verify/verify_rolloff.py), and the source of the module's P table
(manifest.py loads it from here) and of the panel's readouts (readouts.s).

A cut-only highpass and lowpass, made for a track that records itself (sound
on sound), where a filter is applied again on every pass. The
listening model is rolloff.dsp (Faust); this file is the DSP's own
arithmetic, block by block, so the gate can ask for bit-exactness.

Each section is y = x - m (what it removes), m the depth, 0 .. 1:
  HP  y = x - m low, low a trapezoidal one-pole: exactly 0 at Nyquist, so the
      top end is left alone however many passes there are;
  LP  y = x - m (x - s'), s' = s + b (x - s): a weighted average, so its
      output never passes the peak of its input. With d = x - s that is
      s' = s + b d, y = x - c d, c = m (1 - b).
At any fixed setting neither has gain above 1 at any frequency.

Moving a corner or a depth can release energy a section has stored, and a
modulation locked to the loop could pump the loop with it. A section's stored
energy is W s^2, W = m (1 - b)/b. Whenever W would rise the state is scaled
down by at least enough to pay for it: once a block for the corner (r), once
a sample for the depth (mu). Buffer energy plus stored energy then never
rises (up to rounding), whatever the modulation.

Record words (r6 = this instance's block; k << 16 | LFO fraction << 8):
  r6+$0 LP  r6+$1 LDEP  r6+$2 LSLP  r6+$3 HP  r6+$4 HDEP  r6+$5 HSLP
      (a slope's bits 22-16: 0 is 6 dB/oct, else 12)
  r6+$c      bits 22-16 LINK
"""
import math

FS = 44100.0
BLOCK = 15                      # the gates' block; the unit's is 16
Q23 = 1 << 23
ONE = 0x7FFFFF
WORD = 0xFFFFFF


# ---- the knob laws ---------------------------------------------------------
def corner_hz(k):
    """HP and LP: 20 kHz at 127, a semitone a step (13.8 Hz at 1)"""
    return 20000.0 * 2.0 ** ((k - 127) / 12.0)


def depth_db(k):
    """HDEP and LDEP: the most a pass removes, dB; 127 is FULL (None)"""
    return None if k >= 127 else 24.0 * (k / 126.0) ** 2


def _om(k):
    return 2 * math.pi * min(corner_hz(k), 0.49 * FS) / FS


def _g_hp(k, p):
    """the trapezoidal G with |HP|^2 = p at the label"""
    g = math.tan(_om(k) / 2) * math.sqrt(1 / p - 1)
    return g / (1 + g)


def _b_lp(k, p):
    """the one-pole b with |LP|^2 = p at the label"""
    q = (1 - p * math.cos(_om(k))) / (1 - p)
    return 1 - (q - math.sqrt(q * q - 1))


def _q(v):
    return max(0, min(ONE, int(round(v * Q23))))


KS = tuple(4 * i for i in range(33))
P6, P12 = 0.5, math.sqrt(0.5)   # one section is -3 dB at the label, each of two -1.5
HP6 = tuple(_q(_g_hp(k, P6)) for k in KS)
HP12 = tuple(_q(_g_hp(k, P12)) for k in KS)
LP6 = tuple(_q(_b_lp(k, P6)) for k in KS)
LP12 = tuple(_q(_b_lp(k, P12)) for k in KS)
CUT6 = tuple(_q(1 - 10 ** (-1.2 * (k / 126) ** 2)) for k in KS)
CUT12 = tuple(_q(1 - 10 ** (-0.6 * (k / 126) ** 2)) for k in KS)
TABLE = HP6 + HP12 + LP6 + LP12 + CUT6 + CUT12
T_HP, T_LP, T_CUT = 0, 66, 132

SHIFT = 0x07A12D                # the 12 dB tables are the 6 dB ones this far along: 7.63 semitones
M_START = 0x004000              # a section starts at 1/512 (or its target, if lower)


# ---- the DSP's integer primitives ------------------------------------------
def s24(v):
    v &= WORD
    return v - (1 << 24) if v & 0x800000 else v


def sat(v):
    return max(-Q23, min(ONE, v))


def mpy(a, b):
    """mpy, then a1: the floor"""
    return (a * b) >> 23


def hi(acc):
    """a limited read of a 56-bit accumulator held as Q47"""
    return sat(acc >> 24)


def rnd(acc):
    """rnd: convergent, to the 24-bit word"""
    r = acc + 0x800000
    if not r & 0xFFFFFF:
        r &= ~(1 << 24)
    return r & ~0xFFFFFF


def div24(num, den):
    assert 0 <= num < den
    return (num << 23) // den


def tab(base, word):
    """ro_tab: a 33-word table at bits 22-18, interpolated by bits 17-8"""
    u = word & 0x7FFF00
    i = u >> 18
    f = (u & 0x03FF00) << 5
    t0 = TABLE[base + i]
    return t0 + mpy(f, TABLE[base + i + 1] - t0)


class Section:
    def __init__(self, hp):
        self.hp = hp
        self.s = [0, 0]         # Q47 (HP) or a 24-bit word << 24 (LP)
        self.m = self.b = self.mt = self.bt = 0

    def prep(self):
        """ro_prep: -> 0 skip, 1 still, 2 moving"""
        self.slope = self.mu = 0
        if self.mt == 0 and self.m == 0:
            return 0
        if self.m < M_START and self.mt > self.m:       # (re)start from nothing
            self.s = [0, 0]
            self.m = min(self.mt, M_START)
            self.b = self.bt
        if self.bt < self.b:                            # the corner fell: W rises
            num = mpy(ONE - self.b, self.bt)
            den = mpy(ONE - self.bt, self.b)
            r = div24(num, ((num + den) >> 1) + 1)      # 2q/(1 + q) <= sqrt(q), q = num/den
            self.s = [2 * (v >> 24) * r for v in self.s]
            if not self.hp:
                self.s = [v & ~0xFFFFFF for v in self.s]
        self.b = self.bt
        d = self.mt - self.m
        if abs(d) < 16:
            self.m = self.mt
            return 1 if self.m else 0
        if d < 0:
            self.slope = d >> 7
        else:
            self.slope = min((d >> 7) + 1, self.m >> 3)
            self.mu = (div24(self.slope, self.m) >> 1) + 1  # (1 - v/2)^2 (1 + v) <= 1
        return 2

    def run(self, buf, st):
        n = len(buf) // 2
        if self.hp:
            k, ks = self.m, self.slope
        else:
            k, ks = mpy(ONE - self.b, self.m), mpy(ONE - self.b, self.slope)    # c and its slope
        for i in range(0, len(buf), 2):
            k += ks
            for ch in (0, 1):
                x, a = buf[i + ch], self.s[ch]
                a -= 2 * hi(a) * self.mu
                # still, the HP's d is taken from the state's high word
                d = hi((x << 24) - (a & ~0xFFFFFF if st == 1 else a))
                a += 2 * d * self.b
                if self.hp:
                    low = hi(a)
                    a += 2 * d * self.b
                    self.s[ch] = (hi(a) << 24) | (a & 0xFFFFFF)
                    y = (x << 24) - 2 * low * k
                else:
                    self.s[ch] = hi(rnd(a)) << 24
                    y = (x << 24) - 2 * d * k
                buf[i + ch] = hi(rnd(y))
        self.m += n * self.slope


class Rolloff:
    def __init__(self, HP=0, LP=127, HDEP=127, LDEP=127, HSLP=0, LSLP=0, LINK=0):
        self.k = dict(HP=HP, LP=LP, HDEP=HDEP, LDEP=LDEP, HSLP=HSLP, LSLP=LSLP, LINK=LINK)
        self.words = {}
        self.sec = [Section(True), Section(True), Section(False), Section(False)]
        self.kg = [0, 0]            # the gliding knobs, HP and LP
        self.slp = [0, 0]           # and their slopes last block

    def set(self, **kw):
        self.k.update(kw)
        for n in kw:
            self.words.pop(n, None)

    def word(self, n):
        return self.words.get(n, self.k[n] << 16) & 0x7FFF00

    @staticmethod
    def glide(cur, tgt, active):
        """an eighth of the way a block, in knob steps; straight there while off"""
        d = tgt - cur
        return tgt if not active or abs(d) < 0x100 else cur + (d >> 3)

    def depth(self, n, edge):
        """(one section's target, two sections' target): FULL at 127, faded
        out over the corner's last step before OFF (edge = steps from OFF)"""
        w = self.word(n)
        out = []
        for t in (0, 33):
            m = ONE if w >= 0x7F0000 else tab(T_CUT + t, w)
            if edge < 0x010000:
                m = mpy(m, edge << 7)
            out.append(m)
        return out

    def control(self):
        s, link = self.sec, self.k["LINK"] & 0x7F
        hp, lp = self.word("HP"), self.word("LP")
        if link:
            lp += hp
        lp = min(lp, 0x7F0000)
        for n, (a, base, k, dep, slp, edge, shift) in enumerate((
                (s[0:2], T_HP, hp, "HDEP", "HSLP", hp, SHIFT),
                (s[2:4], T_LP, lp, "LDEP", "LSLP", 0x7F0000 - lp, -SHIFT))):
            two = 1 if self.word(slp) & 0x7F0000 else 0
            if two != self.slp[n]:      # the corner carries on from where it was
                self.kg[n] = max(0, min(0x7F0000, self.kg[n] + (shift if two else -shift)))
                self.slp[n] = two
            self.kg[n] = self.glide(self.kg[n], k, a[0].m)
            m1, m2 = self.depth(dep, edge)
            a[0].mt, a[1].mt = (m2, m2) if two else (m1, 0)
            a[0].bt = a[1].bt = tab(base + 33 * two, self.kg[n])

    def block(self, buf):
        self.control()
        for s in self.sec:
            st = s.prep()
            if st:
                s.run(buf, st)

    def process(self, L, R, changes=None, n7=BLOCK, split=0):
        """split: the dispatcher's two calls a block, `split` frames then the rest"""
        oL, oR = [], []
        for n in range(0, len(L), n7):
            for at in sorted(changes or {}):
                if n <= at < n + n7:
                    self.set(**changes[at])
            buf = [v for p in zip(L[n:n + n7], R[n:n + n7]) for v in p]
            if split:
                head, buf = buf[:2 * split], buf[2 * split:]
                self.block(head)
                self.block(buf)
                buf = head + buf
            else:
                self.block(buf)
            oL += buf[0::2]
            oR += buf[1::2]
        return oL, oR


if __name__ == "__main__":
    print("table words:", len(TABLE), " largest entry", hex(max(TABLE)))
