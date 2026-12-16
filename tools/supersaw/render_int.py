"""render the integer model (what the DSP computes) to a wav, and measure it against the same voice in floats
(the float twin takes the frame's steps, gains and f from the integer voice: only the sample arithmetic differs)"""
import math, struct, sys, wave
import ssaw_int as S, gen_ssaw as G

def render(frames):
    """frames: an iterable of knob dicts (ssaw_int.record's arguments), one a frame"""
    V = S.Voice(); out = []; ref = []
    ph = [0.0] * 21; flp = fbp = 0.0
    for kn in frames:
        out += [S.s24(v) / 8388608.0 for v in V.frame(S.record(**kn))]
        m = V.m; n = m[G.NN]
        ks = list(range(n)) + list(range(3, 3 + 6 * n))
        inc = {k: m[G.INC + k] / 16777216.0 for k in ks}
        gc, gs, ff, qq = m[G.GC] / 8388608.0, m[G.GS] / 8388608.0, m[G.F] / 8388608.0, m[G.Q] / 4194304.0
        for _ in range(16):
            sc = ss = 0.0
            for k in ks:
                ph[k] += inc[k]; ph[k] -= math.floor(ph[k] + 0.5)       # -0.5..0.5, as the signed word
                if k >= 3: ss += 2 * ph[k]
                else: sc += 2 * ph[k]
            y = (sc * gc + ss * gs) / 8 - flp - qq * fbp; fbp += ff * y; flp += ff * fbp
            ref.append(y)
    return out, ref

def snr(a, b):
    s = sum(v * v for v in b); n = sum((u - v) ** 2 for u, v in zip(a, b))
    return 10 * math.log10(s / n) if n else 999.0

def save(name, x, gain):
    with wave.open(name, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(S.SR)
        w.writeframes(b''.join(struct.pack('<h', max(-32767, min(32767, int(v * gain * 32767)))) for v in x))

FPS = S.SR / 16.0
def hold(sec, **kn): return [dict(kn) for _ in range(int(sec * FPS))]

if __name__ == '__main__':
    o = sys.argv[1]
    riff = [45, 45, 57, 45, 48, 45, 60, 45, 52, 45, 57, 45, 48, 55, 52, 50]
    step = 60 / 138 / 4
    cases = {
        '10_SAWWW_nota_bassa_La0': hold(3, tune=21, detn=50, mix=100),
        '11_SAWWW_accordi_CHRD': sum((hold(2.5, tune=t, detn=64, mix=127, chrd=c) for t, c in ((45, 4), (41, 3), (48, 3), (43, 3))), []),
        '12_SAWWW_DETN_da_0_a_127': [dict(tune=45, detn=int(127 * i / (8 * FPS)), mix=100) for i in range(int(8 * FPS))],
        '13_SAWWW_riff_e_vibrato': sum((hold(step, tune=riff[i % 16], detn=50, mix=110) for i in range(32)), [])
                                  + [dict(tune=57, detn=50, mix=110, fine=int(128 + 100 * math.sin(2 * math.pi * 5.5 * i / FPS)))
                                     for i in range(int(3 * FPS))],
    }
    for name, fr in cases.items():
        a, b = render(fr); pk = max(abs(v) for v in a)
        print('%s: %.1f s, peak %.3f of full scale, DSP against the float twin: %.1f dB' % (name, len(a) / S.SR, pk, snr(a, b)))
        save('%s/%s.wav' % (o, name), a, 0.89 / pk)
