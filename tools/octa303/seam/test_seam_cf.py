"""The hybrid's ColdFire half (octa303.s built with O3_SEAM = 1) in cfsim: every frame's record, halfword for halfword,
against hyb.py's model, and the samples the DSP half makes of it (hyb.dsp_model) against ref303 (coordination,
19 Nov 2026; code written by Claude).  v9.1 (25 Nov 2026): every voice is the seam's (FM, MUFF, DIST and DRIV too), so the sound of every frame
is compared with ref303; fm_toggle switches FM, MUFF and DRIV within notes (FM's KEEP pieces).
usage (worktree root): python3 tools/octa303/seam/test_seam_cf.py [frames]"""
import os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..', 'sim'))
import harness as H
import hyb
R, T = hyb.R, hyb.T
FRAMES = int(sys.argv[1]) if len(sys.argv) > 1 else 120
REC = 0x80001c90                     # + (ping & 1) * 0xa80 + 336 * track; the rig's ping argument is even
fails = []
def W(tune=0, cut=64, res=64, env=64, dec=64, acc=0):
    return [0x4000 + tune * 256, cut << 8, res << 8, env << 8, dec << 8, acc << 8]

def check(name, ok, detail=''):
    print('%-4s %s %s' % ('ok' if ok else 'FAIL', name, detail))
    if not ok: fails.append(name)

def record(rig, track):
    m = rig.cpu.mem
    return [m.r(REC + 336 * track + 2 * i, 'w') for i in range(84)]

def run(script, track=0, seam=True, split=None):
    """script: frames (words, start_at or None, code, df, setup).  The ColdFire in cfsim against hyb.Voice (the
    model of the same code) on every frame -- the record halfword for halfword, the header's samples -- and the
    model's sound (records through hyb.dsp_model, ColdFire frames as they are) against ref303 where the voice never
    leaves the seam.  Returns (samples, records, first problem or None)."""
    rig = H.Rig(H.source(True, seam)); ref, dsp, mv = R.Track(), R.Track(), hyb.Voice()
    ref.seam = 1 if seam else 0                      # v10.2: ref303 as the build it models (no P11, the sleep)
    run.rig = rig; run.sleeps = run.wakes = run.held = run.last_dorm = 0
    nrec = 0; n = 0; pure = True; nib = 0
    for f, (w, start_at, code, df, su) in enumerate(script):
        rig.path(3, '/AUDIO/ACID/X.WAV'); rig.voice(track, True, 3)
        rig.machine(track, su, sign=True)
        if start_at is not None: nib = start_at                 # the packer clears the event's bits 4-7 only: a
        calls = [(0, 16)] if not nib else [(0, nib), (nib, 16)]  # frame splits at the last START's nibble
        if split and start_at is None: calls = [(0, split), (split, 16)]   # (or at another event's)
        exp = []; cf = []; mod = []
        rig.cpu.mem.w(REC + 336 * track, 'w', 0)                 # the stock record's first half (never $a303)
        for (a, b) in calls:
            last = b == 16; stb = start_at is not None
            L, Rr = rig.call(track, w, a, b, stb, H.SILENCE, df, 1)
            c = min(su[0], 7) if (last and stb) else -1
            r = R.render_call(ref, w, last and stb, c, b - a, True, df, last=last, seq=None, setup=su, fstart=stb)
            m = mv.call(w, last and stb, c, b - a, df, su, last=last, frame_start=(a == 0), fstart=stb)
            exp += [0] * (b - a) if r is None else r
            mod += [0] * (b - a) if m is None else m
            if not seam: mod = exp[:] if len(exp) == len(mod) else mod
            cf += L
        d0 = mv.st.dorm
        want = mv.frame_end() if seam else None
        words = record(rig, track)
        if seam and not hyb.hybrid_ok(mv.st) and mv.st.latched: pure = False
        if words[0] == hyb.SIG0:
            nrec += 1
            if want is None: return n, nrec, 'frame %d: a record the model did not write' % f
            live = list(range(4 + hyb.PIECE * (want[3] >> 8))) + list(range(hyb.W_U + 2 * (want[3] & 0xFF), hyb.W_U + 32))
            if any(words[k] != want[k] for k in live):         # the halves the DSP reads (the rest is the slot's)
                i = next(k for k in live if words[k] != want[k])
                return n, nrec, 'frame %d: record half %d = %04x, model %04x' % (f, i, words[i], want[i])
            out = hyb.dsp_model(dsp, words)
            s = words[3] & 0xFF
            run.held += 1 if words[1] & 2 else 0
            snd = [(v << 8) & 0xFFFFFFFF for v in out]       # before start: silence, or HOLD's word (v10.2)
        else:
            if want is not None: return n, nrec, 'frame %d: no record, the model wrote one' % f
            snd = [x & 0xFFFFFFFF for x in mod]
        if [x & 0xFFFFFFFF for x in cf] != [x & 0xFFFFFFFF for x in mod]:
            return n, nrec, 'frame %d: the header samples differ from the model' % f
        if pure and snd != [x & 0xFFFFFFFF for x in exp]:
            return n, nrec, 'frame %d: the sound differs from ref303' % f
        if seam and mv.st.dorm != run.last_dorm:
            if mv.st.dorm: run.sleeps += 1
            else: run.wakes += 1
        run.last_dorm = mv.st.dorm
        n += 16
    return n, nrec, None

def scen(seed, frames, devil=False, mix=False):
    rnd = random.Random(seed); sc = []; w = W(); df = None
    su = [0, 0, 64, 0, 0, 64]
    for f in range(frames):
        start = None
        if f == 0 or rnd.random() < 0.05:
            start = rnd.choice([0, 0, 0, rnd.randint(1, 15)])
            w = W(rnd.randint(-12, 24), rnd.randint(0, 127), rnd.randint(0, 127), rnd.randint(0, 127),
                    rnd.randint(0, 127), rnd.choice([0, 0, 64, 127]))
            su = [rnd.choice([0, 1, 4, 5]) if not mix else rnd.choice([0, 1, 2, 3, 4, 5]), 0,
                  rnd.randint(0, 127), rnd.randint(0, 127), 0 if not mix or rnd.random() < 0.7 else rnd.randint(1, 127),
                  rnd.randint(0, 127)]
        elif rnd.random() < 0.03:
            w = list(w); w[0] = 0x4000 + rnd.randint(-12, 24) * 256
        if devil and rnd.random() < 0.05:
            df = None if rnd.random() < 0.2 else [rnd.choice([0, 1, 2, 3, 25, 50, 64, 100, 127, rnd.randint(0, 127)]) for _ in range(12)]
            if df is not None and not mix: df[1] = df[9] = 0
        sc.append((w, start, 0, df, su))
    return sc

def fm_toggle(seed, frames):
    """v9.1: FM, MUFF and DRIV switched on and off inside held notes, often between control steps (KEEP pieces)"""
    rnd = random.Random(seed); sc = []; df = [64] * 12; df[7] = df[8] = df[10] = df[11] = 0; df[1] = 127
    su = [0, 0, 64, 0, 0, 64]; w = W(0, 70, 110, 90, 60, 64)
    for f in range(frames):
        start = rnd.randint(1, 15) if f == 0 else rnd.choice([0, rnd.randint(1, 15)]) if rnd.random() < 0.03 else None
        if start is not None: su = list(su); su[0] = rnd.choice([0, 1, 2, 3])       # WAVE (+D: DIST)
        if rnd.random() < 0.2:
            df = list(df); df[1] = 0 if df[1] else rnd.choice([64, 127]); df[9] = rnd.choice([0, 0, 1, 2])
        if rnd.random() < 0.1: su = list(su); su[4] = rnd.choice([0, 0, 127])
        sc.append((w, start, 0, df, su))
    return sc

for nm, kw in (('saw_square', {}), ('devilish_smooth', {'devil': True}), ('mixed_modes', {'devil': True, 'mix': True})):
    tot = 0; recs = 0; bad = None
    for seed in range(3):
        n, nr, mm = run(scen(seed * 17 + len(nm), FRAMES, **kw))
        tot += n; recs += nr
        if mm: bad = 'seed %d: %s' % (seed, mm); break
    check('seam_' + nm, bad is None, ('%d samples, %d records' % (tot, recs)) if bad is None else bad)
tot = 0; recs = 0; bad = None
for seed in range(3):
    n, nr, mm = run(fm_toggle(seed + 40, FRAMES))
    tot += n; recs += nr
    if mm: bad = 'seed %d: %s' % (seed, mm); break
check('seam_fm_toggle', bad is None, ('%d samples, %d records' % (tot, recs)) if bad is None else bad)
# review 19 Nov: a frame whose first call is hybrid and last is not (a START of a DIST note at 11), then a START of
# a saw note at 5 whose first call is the ColdFire's: the pieces of the first must not reach the second's record
sv = [0, 0, 64, 0, 0, 64]; sd = [2, 0, 64, 0, 0, 64]
st_sc = [(W(0, 60, 90, 80, 50), 0, 0, None, sv)] + [(W(0, 60, 90, 80, 50), None, 0, None, sv)] * 6 + \
        [(W(3, 60, 90, 80, 50), 11, 0, None, sd), (W(3, 60, 90, 80, 50), 5, 0, None, sv)] + \
        [(W(3, 60, 90, 80, 50), None, 0, None, sv)] * 6
n, nr, mm = run(st_sc)
check('seam_stale_pieces_after_a_coldfire_frame', mm is None, '%d samples, %d records' % (n, nr) if mm is None else mm)
# v10.2: a note that dies closes; SEAM_SLEEP samples later the hybrid sleeps (S_DORM): no record, the silent pairs, a
# few instructions a frame, and the stock voice under it stopped; the next note wakes it with the DSP's chain as it was
_ddf = [25, 0, 0, 0, 0, 50, 0, 0, 1, 0, 0, 0]; _su = [0, 0, 64, 0, 0, 64]
_w1, _w2 = W(0, 64, 64, 64, 0, 0), W(7, 90, 100, 64, 30, 127)
_d1 = [(_w1, 0, 0, _ddf, _su)] + [(_w1, None, 0, _ddf, _su)] * 1399
_d2 = [(_w2, 5, 0, _ddf, _su)] + [(_w2, None, 0, _ddf, _su)] * 99
n, nr, mm = run(_d1)
_rig = run.rig; _c = _rig.cpu; _st = _c.consts['o3_state']
_rig.path(3, '/AUDIO/ACID/X.WAV'); _rig.voice(0, True, 3); _rig.machine(0, _su, sign=True)
_rig.cpu.mem.w(REC, 'w', 0)
_ic = _c.icount; _rig.call(0, _w1, 0, 16, False, H.SILENCE, _ddf, 1); _ic = _c.icount - _ic
_sr = [_rig.cpu.mem.r(REC + 2 * i, 'w') for i in range(4)]
check('seam_sleeps_after_the_note_dies', mm is None and _c.mem.r(_st + 496, 'l') == 1 and _ic < 400
      and _sr == [hyb.SIG0, 2, hyb.SIG1, 16] and _rig.stops == [0] and run.sleeps == 1,
      '%d samples, %d records, %d instructions a sleeping frame (its record %s), stock voice stopped %s'
      % (n, nr, _ic, ' '.join('%04x' % x for x in _sr), _rig.stops) if mm is None else mm)
n, nr, mm = run(_d1 + _d2)
check('seam_sleep_wakes_bit_exact', mm is None and run.rig.cpu.mem.r(_st + 496, 'l') == 0 and nr == 1500
      and run.sleeps == 1 and run.wakes == 1,
      '%d samples, %d records, %d of them HOLD' % (n, nr, run.held) if mm is None else mm)
_d3 = [(_w2, 0, 0, _ddf, _su)] + [(_w2, None, 0, _ddf, _su)] * 99           # the wake with START at 0
n, nr, mm = run(_d1 + _d3)
for _nb in (3, 11):                                  # frames split where the note did not start: the sleep waits
    n, nr, mm = run(_d1 + _d2, split=_nb)            # for the frame's last call (its record clears the pieces)
    check('seam_sleep_split_frames_%d' % _nb, mm is None and run.sleeps == 1 and run.wakes == 1 and nr == 1500,
          '%d samples, %d records' % (n, nr) if mm is None else mm)
check('seam_sleep_wakes_at_sample_0', mm is None and run.sleeps == 1 and run.wakes == 1,
      '%d samples, %d records' % (n, nr) if mm is None else mm)
def _sleepy(seed, frames):
    """notes with short and long decays and gaps of 0.1-2 s between them, starts anywhere in the frame, dEVILish"""
    rnd = random.Random(seed); sc = []; f = 0
    while f < frames:
        w = W(rnd.randint(-12, 24), rnd.randint(0, 127), rnd.randint(0, 127), rnd.randint(0, 127), rnd.choice([0, 0, 40, 127]),
              rnd.choice([0, 127]))
        df = [rnd.choice([0, 25, 64, 127]) for _ in range(12)]; df[1] = df[9] = 0; df[8] = rnd.choice([0, 1])
        df[3] = rnd.choice([0, 8, 25, 64])               # VDEC: mostly short notes, so the voice dies and sleeps
        su = [rnd.choice([0, 1, 2, 3, 4, 5]), 0, rnd.randint(0, 127), rnd.randint(0, 127), 0, rnd.randint(0, 127)]
        k = rnd.choice([rnd.randint(30, 400), rnd.randint(1100, 2500)])
        sc.append((w, rnd.choice([0, rnd.randint(1, 15)]), 0, df, su)); sc += [(w, None, 0, df, su)] * (k - 1); f += k
    return sc[:frames]
tot = recs = sl = wk = hd = 0; bad = None
for seed in range(3):
    n, nr, mm = run(_sleepy(seed + 70, 4000 if FRAMES >= 120 else FRAMES))
    tot += n; recs += nr; sl += run.sleeps; wk += run.wakes; hd += run.held
    if mm: bad = 'seed %d: %s' % (seed, mm); break
check('seam_sleep_random', bad is None and (FRAMES < 120 or (sl >= 3 and wk >= 3)),
      '%d samples, %d sleeps, %d wakes, %d HOLD records' % (tot, sl, wk, hd) if bad is None else bad)
n, nr, mm = run(scen(5, FRAMES), seam=False)
check('no_seam_build_unchanged', mm is None and nr == 0, '%d samples' % n if mm is None else mm)
import subprocess
g = subprocess.run([sys.executable, os.path.join(HERE, 'gen_o3h.py'), '--check'], capture_output=True, text=True)
check('o3h_asm_is_what_gen_o3h_writes', g.returncode == 0, (g.stdout + g.stderr).strip())
print('test_seam_cf: %s' % ('OK' if not fails else '%d FAILED' % len(fails)))
sys.exit(1 if fails else 0)
