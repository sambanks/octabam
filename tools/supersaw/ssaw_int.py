"""SAWWW's integer model: what ssaw.asm computes, word for word (prototype v3, 4 Dec 2026; code written by Claude).

record(): the ColdFire's side, six knob words.  Voice.frame(): the DSP's side, 56-bit accumulators as the chip has
them: the frame's numbers from the knobs and gen_ssaw's tables, then sixteen samples.
"""
import gen_ssaw as G

SR = G.SR
M24, M56 = G.M24, (1 << 56) - 1
T, O = G.TABLE, G.OFF


def s24(v): v &= M24; return v - (1 << 24) if v & 0x800000 else v
def s56(v): v &= M56; return v - (1 << 56) if v >> 55 else v
def a1(acc): return (acc >> 24) & M24
def lim(acc):
    """a move from the whole accumulator: limited to 24 bits"""
    return 0x7FFFFF if acc >= 1 << 47 else 0x800000 if acc < -(1 << 47) else a1(acc)
def mpy(x, y): return s56(s24(x) * s24(y) * 2)
def clamp127(v): return 0 if v < 0 else 127 if v > 127 else v


def record(tune, detn, mix, chrd=0, hpf=64, fine=0, new=0, lp=0):
    """the machine's knobs (0..127; fine: 1/256 semitones, 0..255) -> the record's 84 halves"""
    w = [0] * G.WORDS
    w[0], w[1], w[2] = G.SIG0, new | lp << 1, G.SIG1
    w[G.W_TUNE], w[G.W_DETN], w[G.W_MIX], w[G.W_CHRD], w[G.W_HPF] = tune << 8 | fine, detn << 8, mix << 8, chrd << 8, hpf << 8
    return w


class Voice:
    def __init__(self): self.m = [0] * 64
    def frame(self, w):
        """one frame's 16 output words (24 bits); None: not ours"""
        if (w[0] & 0xFFFF) != G.SIG0 or (w[2] & 0xFFFF) != G.SIG1: return None
        m = self.m
        if w[1] & 1: m[G.LP] = m[G.BP] = 0
        knob = lambda i: (w[i] >> 8) & 0x7F
        m[G.Q] = G.QV
        tf, ti = w[G.W_TUNE] & 0xFF, knob(G.W_TUNE)
        det = T[O['DET'] + knob(G.W_DETN)]
        doff = [a1(mpy(det, T[O['OFF'] + j])) for j in range(6)]
        row = O['CH'] + 5 * min(knob(G.W_CHRD), G.NCH - 1)
        n, i1, i2, il, rn = T[row:row + 5]
        m[G.NN] = n
        g = O['G'] + (knob(G.W_MIX) & 0x7E)
        m[G.GC] = a1(mpy(rn, T[g])); m[G.GS] = a1(mpy(rn, T[g + 1]))
        m[G.F] = min(G.FMAXQ, a1(s56(mpy(T[O['INC'] + clamp127(knob(G.W_HPF) + ti + s24(il) - 64)], G.PIQ) << 2)))
        for k, iv in enumerate((0, i1, i2)[:n]):
            note = clamp127(ti + s24(iv))
            a = T[O['INC'] + note] << 24
            b = s56((mpy(T[O['INC'] + note + 1] - T[O['INC'] + note], tf)) << 15)
            inc = a1(s56(a + b))
            m[G.INC + k] = inc
            for j in range(6): m[G.INC + 3 + 6 * k + j] = a1(s56(mpy(inc, doff[j]) + (s24(inc) << 24)))
        out = []
        for _ in range(16):
            sums = []
            for ks in (range(n), range(3, 3 + 6 * n)):          # the centres, then the sides
                b = 0
                for k in ks:
                    a = s56((s24(m[G.PH + k]) << 24) + (s24(m[G.INC + k]) << 24))
                    m[G.PH + k] = a1(a); b = s56(b + (s24(a1(a)) << 24))
                sums.append(b)
            a = mpy(a1(sums[0] >> 3), m[G.GC])
            a = s56(a + s56(mpy(a1(sums[1] >> 5), m[G.GS]) << 2))
            x1 = a1(a); a = s24(x1) << 24
            a = s56(a - (s24(m[G.LP]) << 24))
            a = s56(a - s56(mpy(m[G.BP], m[G.Q]) << 1))
            hp = lim(a); m[G.HPS] = hp
            out.append(m[G.LP] if w[1] & 2 else hp)          # FTYP: the low-pass state, a sample old
            m[G.BP] = lim(s56(mpy(hp, m[G.F]) + (s24(m[G.BP]) << 24)))
            m[G.LP] = lim(s56(mpy(m[G.BP], m[G.F]) + (s24(m[G.LP]) << 24)))
        return out
