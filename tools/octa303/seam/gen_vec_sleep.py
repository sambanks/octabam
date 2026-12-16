"""Frames for the seam bench (o3hhost) from hyb.Voice, the ColdFire half as an O3_SEAM build runs it: short notes and
long silences, so the voice sleeps (the sleep record, start 16 and HOLD) and wakes (HOLD before the note), every frame
split at the packer's held nibble as the unit calls it.  Each record's DSP words (hyb.dsp_model) are checked against
ref303 (seam = 1) before they are written.
usage (worktree root): gen_vec_sleep.py out.vec runs frames_per_run      (out.vec: gen_vec.py's format)"""
import random, struct, sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hyb
R = hyb.R
out = open(sys.argv[1], 'wb'); nf = 0; st = {'sleep': 0, 'hold': 0, 'rec': 0}
def W(t=0, c=64, r=64, e=64, d=64, a=0): return [0x4000 + t * 256, c << 8, r << 8, e << 8, d << 8, a << 8]
for run in range(int(sys.argv[2])):
    rnd = random.Random(500 + run); tr = run & 3
    ref, dsp, mv = R.Track(), R.Track(), hyb.Voice(); ref.seam = 1
    f = 0; FR = int(sys.argv[3]); nib = 0
    while f < FR:
        w = W(rnd.randint(-12, 24), rnd.randint(0, 127), rnd.randint(0, 127), rnd.randint(0, 127), rnd.choice([0, 40, 127]), rnd.choice([0, 127]))
        df = [rnd.choice([0, 25, 64, 127]) for _ in range(12)]; df[1] = df[9] = 0
        df[3] = rnd.choice([0, 8, 25]); df[10] = rnd.choice([0, 64, 127])        # VDEC short; DRIV (index 10)
        su = [rnd.choice([0, 1, 2, 3]), 0, rnd.randint(0, 127), rnd.randint(0, 127), 0, rnd.randint(0, 127)]
        k = rnd.choice([rnd.randint(60, 300), rnd.randint(1100, 1600)]); sa = rnd.choice([0, rnd.randint(1, 15)])
        for g in range(k):
            start_at = sa if g == 0 else None
            if start_at is not None: nib = start_at       # the packer's held nibble splits every frame after it
            calls = [(0, 16)] if not nib else [(0, nib), (nib, 16)]
            stb = start_at is not None; exp = []
            for (a, b) in calls:
                last = b == 16; c = min(su[0], 7) if (last and stb) else -1
                r = R.render_call(ref, w, last and stb, c, b - a, True, df, last=last, seq=None, setup=su, fstart=stb)
                mv.call(w, last and stb, c, b - a, df, su, last=last, frame_start=(a == 0), fstart=stb)
                exp += [0] * (b - a) if r is None else r
            words = mv.frame_end()
            if words is None: f += 1; continue
            got = hyb.dsp_model(dsp, words)
            assert [(v << 8) & 0xFFFFFFFF for v in got] == [x & 0xFFFFFFFF for x in exp], ('model', run, f)
            st['rec'] += 1; st['sleep'] += words[3] == 16; st['hold'] += (words[1] >> 1) & 1
            out.write(struct.pack('<101i', tr, *words, *got)); nf += 1; f += 1
print('frames', nf, st)
