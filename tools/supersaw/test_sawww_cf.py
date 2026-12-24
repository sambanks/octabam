"""SAWWW's ColdFire unit (modules/sawww/sawww.s, the source text) in cfsim, on OCTA303's mock of OS 1.40C
(tools/octa303/sim/harness.py): sw_render's record for the DSP, word for word, and what it leaves to stock.
usage (repo root): python3 tools/supersaw/test_sawww_cf.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
os.environ['OCTA_SRC'] = os.path.join(ROOT, 'modules', 'sawww', 'sawww.s')
sys.path.insert(0, os.path.join(ROOT, 'tools', 'octa303', 'sim')); sys.path.insert(0, os.path.join(ROOT, 'tools', 'octa303')); sys.path.insert(0, HERE)
import harness as H
import gen_ssaw as G, ssaw_int as S

SLOT = lambda track, ping: 0x80001c90 + (ping & 1) * 0xa80 + 336 * track
SENT = 0x7E57

class Rig(H.Rig):
    def sign(self, track, on=True, part=0):
        m = self.cpu.mem; P = H.BANK + H.PART_OFF + part * 6322
        m.w(H.BANKP, 'l', H.BANK); m.w(H.PARTB, 'b', part); m.w(P + 0x22 + track, 'b', 1)
        for i, b in enumerate(b'SW\x01' if on else b'\0\0\0'): m.w(P + 0x3c + 30 * track + i, 'b', b)
    def render(self, track, words, start, end, startbit, ping=0, feed=None):
        """one call; returns (the record's eight halves or None when the slot is untouched, stock's view)"""
        m = self.cpu.mem
        if start == 0:
            for i in range(8): m.w(SLOT(track, ping) + 2 * i, 'w', SENT)
        for i, w in enumerate(words): m.w(H.FRAME + 2 * i, 'w', w)
        for i, v in enumerate(getattr(self, 'setup', SETUP0)): m.w(H.CURVALS + H.CVSTR * track + 0x20 + i, 'b', v)
        m.w(H.NIBBLE + track, 'b', 0x10 if startbit else 0)
        m.w(H.CUR, 'l', 0xABCDEF00); m.w(H.CURSOR, 'l', H.CUR)
        self.feed = feed or H.SILENCE
        m.w(H.FRAME + 28, 'b', getattr(self, 'tstr', 64))            # the record's TSTR byte: SAWWW's PENV
        self.cpu.a[7] = H.STACK
        for v in reversed([track, 0x800000e4 + ping, start, end]): self.cpu.a[7] -= 4; m.w(self.cpu.a[7], 'l', v)
        sp0 = self.cpu.a[7]; n_seen = len(self.seen)
        for r in range(8): self.cpu.d[r] = 0x11110000 + r
        for r in range(7): self.cpu.a[r] = 0x22220000 + r
        self.cpu.call('sw_render')
        assert self.cpu.a[7] == sp0, 'stack not balanced'
        for r in range(2, 8): assert self.cpu.d[r] == 0x11110000 + r, 'd%d not preserved' % r
        for r in range(2, 7): assert self.cpu.a[r] == 0x22220000 + r, 'a%d not preserved' % r
        self.stock_called = len(self.seen) > n_seen
        assert len(self.seen) <= n_seen + 1, 'the stock renderer runs at most once a call'
        assert self.cpu.d[0] == (0xC0DE0000 + track if self.stock_called else 0), 'stock return value not handed back'
        assert m.r(H.FRAME + 28, 'b') == getattr(self, 'tstr', 64), 'the TSTR byte comes back as it was'
        if not self.stock_called:       # the header SAWWW writes in stock's place, silent pairs, the cursor past them
            n = end - start
            assert [m.r(H.CUR + 4 * i, 'l') for i in range(4)] == [n, start, 0x04000000, (start << 26) & 0xFFFFFFFF], 'header'
            assert all(m.r(H.CUR + 16 + 4 * i, 'l') == 0 for i in range(2 * n)), 'silent pairs'
            assert m.r(H.CURSOR, 'l') == H.CUR + 16 + 8 * n, 'cursor'
        assert [m.r(H.FRAME + 2 * i, 'w') for i in range(6)] == list(words), 'the frame words come back as they were'
        rec = [m.r(SLOT(track, ping) + 2 * i, 'w') for i in range(8)]
        self.shipped = [m.r(H.CUR + 16 + 4 * i, 'l') for i in range(2 * (end - start))]
        return (None if rec == [SENT] * 8 else rec), (self.seen[-1] if self.stock_called else (None, None))

SETUP0 = (0, 2, 0, 64, 64, 0)            # GLID OCT VIB VSPD PENV FTYP: sw_mdefs, every function at rest
def tune(raw, frac=0): return (raw << 8 | frac) & 0xFFFF
def expect(words, new):
    p = max(-9216, min(9216, words[0] - 0x4000))
    return [G.SIG0, new, G.SIG1, max(0, min(0x7FFF, 48 * 256 + p))] + list(words[1:5])

fails = []
def check(name, cond, detail=''):
    print(('PASS  ' if cond else 'FAIL  ') + name + (('   ' + str(detail)) if detail and not cond else ''))
    if not cond: fails.append(name)

r = Rig()
W = [tune(64), 50 << 8, 100 << 8, 3 << 8, 64 << 8, 0]               # SPRD 0: none
# 1. a FLEX track that is not signed: stock's, untouched
rec, (args, seen) = r.render(2, W, 0, 16, True)
check('unsigned_track_is_stocks', rec is None and seen == W, (rec, seen))
# 2. a signed track's START: latched, the stock call neutral, the first record
r.sign(1)
rec, (args, seen) = r.render(1, W, 0, 16, True)
check('start_record', rec == expect(W, 1), (rec, expect(W, 1)))
check('start_stock_call_is_neutral', seen[0] == 0x4000 and seen[3] == 0x7f00 and seen[1] == W[1], seen)
# 2b. under the latched track the stock renderer is not called (WAVE CF's skip): the header and silent pairs are
#     SAWWW's own (Rig.render checks them), on a frame's calls and on its last; a frame with a START calls it on
#     the last call only, with the TSTR byte (SAWWW's PENV) cleared for the call and back after (Rig.render)
class TRig(Rig):
    def _stock(self, cpu):
        self.tstr_seen = cpu.mem.r(H.FRAME + 28, 'b'); H.Rig._stock(self, cpu)
tr = TRig(); tr.sign(1)
tr.render(1, W, 0, 16, True); c0 = tr.stock_called; t0 = tr.tstr_seen
tr.render(1, W, 0, 9, False); c1 = tr.stock_called
tr.render(1, W, 9, 16, False); c2 = tr.stock_called
tr.render(1, W, 0, 9, True); c3 = tr.stock_called
tr.render(1, W, 9, 16, True); c4 = tr.stock_called
check('stock_renderer_skipped_under_a_latched_track', (c0, c1, c2, c3, c4) == (True, False, False, False, True), (c0, c1, c2, c3, c4))
check('tstr_byte_clear_for_the_stock_call', t0 == 0 and tr.tstr_seen == 0, (t0, tr.tstr_seen))
tr.tstr = 0; tr.render(1, W, 0, 16, True)
check('tstr_byte_zero_stays_zero', tr.tstr_seen == 0)
check('tune_64_is_c3', rec is not None and rec[3] == 48 << 8)
# 3. the next frame in two calls: nothing after the first, the record after the last, w1 clear
W2 = [tune(67, 0x80), 51 << 8 | 0x12, 99 << 8, 4 << 8, 70 << 8, 0]
rec, _ = r.render(1, W2, 0, 5, False)
check('first_call_of_two_writes_no_record', rec is None, rec)
rec, _ = r.render(1, W2, 5, 16, False)
check('second_call_writes_the_record', rec == expect(W2, 0), (rec, expect(W2, 0)))
check('tune_fraction_and_lfo_bits_kept', rec is not None and rec[3] == (51 << 8 | 0x80) and rec[4] == W2[1])
# 4. TUNE's ends: the word clamps at +-36 semitones
for raw in (0, 20, 28, 100, 127):
    Wc = [tune(raw)] + W[1:]
    rec, _ = r.render(1, Wc, 0, 16, False)
    check('tune_clamp_raw_%d' % raw, rec == expect(Wc, 0) and 12 << 8 <= rec[3] <= 84 << 8, rec)
# 5. the other ping's slot
rec, _ = r.render(1, W, 0, 16, False, ping=1)
check('ping_1_slot', rec == expect(W, 0), rec)
# 6. the DSP's model takes the record: a C3 major chord's three notes
V = S.Voice(); out = V.frame(rec + [0] * (G.WORDS - 8))
check('dsp_model_reads_the_record', out is not None and V.m[G.NN] == 3 and V.m[G.INC] == G.TABLE[G.OFF['INC'] + 48]
      and V.m[G.INC + 1] == G.TABLE[G.OFF['INC'] + 52] and V.m[G.INC + 2] == G.TABLE[G.OFF['INC'] + 55])
# 7. a START after the signature has gone: stock's again
r.sign(1, on=False)
rec, (args, seen) = r.render(1, W, 0, 16, True)
check('unsigned_at_a_start_goes_back_to_stock', rec is None and seen == W, (rec, seen))
# 8. signed again: the first record clears the high-pass state again
r.sign(1)
rec, _ = r.render(1, W, 0, 16, True)
check('signed_again_first_record', rec == expect(W, 1), rec)
# 9. a second signed track; a third is past the limit of two machines a Part and stays stock's
r.sign(3); rec, _ = r.render(3, W, 0, 16, True)
check('second_machine_track', rec == expect(W, 1), rec)
r.sign(5); rec, (args, seen) = r.render(5, W, 0, 16, True)
check('third_machine_track_is_past_the_limit', rec is None and seen == W, (rec, seen))
# 10. STOP: the transport's running -> stopped edge unlatches the track; the next START latches it again
TRANSPORT, KILLMASK = 0x800065b8, 0x8000184b
m = r.cpu.mem
m.w(TRANSPORT, 'l', 1)
rec, _ = r.render(1, W, 0, 16, True)
check('start_while_running', rec == expect(W, 0) or rec == expect(W, 1), rec)
rec, _ = r.render(1, W, 0, 16, False)
check('running_frame', rec == expect(W, 0), rec)
LOUD = lambda i: 0x12340000 + i
rec, _ = r.render(1, W, 0, 16, False, feed=LOUD)
check('a_live_track_ships_silence_not_the_slots_sample', rec == expect(W, 0) and not r.stock_called and not any(r.shipped))
m.w(TRANSPORT, 'l', 0)
rec, (args, seen) = r.render(1, W, 0, 16, False, feed=LOUD)
check('stop_ends_the_note', rec is None and not r.stock_called and not any(r.shipped), (rec, seen, r.shipped[:4]))
rec, (args, seen) = r.render(1, W, 0, 7, False, feed=LOUD); z1 = not any(r.shipped)
rec2, _ = r.render(1, W, 7, 16, False, feed=LOUD)
check('dead_track_is_silent_on_both_calls', rec is None and rec2 is None and z1 and not any(r.shipped) and not r.stock_called, (rec, rec2))
rec, _ = r.render(1, W, 0, 16, True)                       # a trig key while stopped
check('note_played_while_stopped', rec == expect(W, 1), rec)
rec, _ = r.render(1, W, 0, 16, False)
check('it_keeps_sounding_while_stopped', rec == expect(W, 0), rec)
m.w(KILLMASK, 'b', 0xFF)                                   # STOP STOP
rec, _ = r.render(1, W, 0, 16, False)
check('stop_stop_ends_it', rec is None, rec)
rec, _ = r.render(1, W, 0, 16, True)                       # a trig whose kill bit stock has not cleared yet
check('a_start_is_not_killed_on_its_own_frame', rec == expect(W, 1), rec)
rec, _ = r.render(1, W, 0, 16, False)
check('and_the_set_bit_ends_it_next_frame', rec is None, rec)
m.w(KILLMASK, 'b', 0xFF & ~(1 << 1))                       # the track's next trig clears its bit
rec, _ = r.render(1, W, 0, 16, True)
check('next_trig_after_stop_stop', rec == expect(W, 1), rec)
m.w(TRANSPORT, 'l', 1); m.w(KILLMASK, 'b', 0)              # PLAY: a stale S_RUN must not end the first note
rec, _ = r.render(1, W, 0, 16, True); rec2, _ = r.render(1, W, 0, 16, False)
check('play_after_stop', rec is not None and rec2 == expect(W, 0), (rec, rec2))
# 11. the signature goes without a trig (another Part, the machine list): stock's at once, its own knobs
rec, _ = r.render(3, W, 0, 16, True); rec2, _ = r.render(3, W, 0, 16, False)
check('track_3_live', rec2 == expect(W, 0), rec2)
r.sign(3, on=False)
rec, (args, seen) = r.render(3, W, 0, 16, False, feed=LOUD)
check('signature_gone_without_a_trig', rec is None and seen == W and r.shipped[0] == LOUD(0), (rec, seen))
# 13. the pitch functions (sw_pitch), against the same arithmetic in Python, frame by frame
class Ref:
    """sw_pitch's arithmetic (sawww.s): the TUNE word of each frame"""
    def __init__(self): self.cur = None; self.vph = 0; self.env = 0
    def frame(self, words, setup, start):
        asr = lambda v, n: v >> n                                       # Python's >> is arithmetic
        glid, octv, vib, vspd, penv, _ = setup
        p = max(-9216, min(9216, words[0] - 0x4000)) + 48 * 256
        p += words[5] * 7 >> 7
        p += (min(octv, 4) - 2) * 3072
        tgt = p << 12
        if self.cur is None or glid == 0: self.cur = tgt
        else:
            n = 1 + (glid * glid >> 2); d = tgt - self.cur
            q = abs(d) // n * (1 if d >= 0 else -1)                     # divs.l truncates toward zero
            self.cur = tgt if q == 0 else self.cur + q
        p = asr(self.cur, 12)
        if start: self.env = 0xFFFF
        p += asr((penv - 64) * 96 * self.env, 16)
        self.env = max(0, self.env - ((self.env >> 8) + 1))
        self.vph = (self.vph + (vspd + 1) ** 2 * 2378) & 0xFFFFFFFF
        t = self.vph >> 16
        if t >= 32768: t = 65535 - t
        p += asr((t - 16384) * vib, 13)
        return max(0, min(0x7FFF, p))
def pitchrun(name, setup, seq, track=4):
    """seq: (words, startbit) a frame; the record's w3 and w1 against Ref, every frame"""
    rr = Rig(); rr.sign(track); rr.setup = setup; ref = Ref(); bad = None; out = []
    for i, (w, st) in enumerate(seq):
        rec, _ = rr.render(track, w, 0, 16, st)
        want = ref.frame(w, setup, st)
        out.append(rec[3] if rec else None)
        if rec is None or rec[3] != want or (rec[1] >> 1) != (1 if setup[5] else 0):
            bad = bad or (i, rec, want)
    check(name, bad is None, bad)
    return out
Wn = lambda note, sprd=0, frac=0: [tune(note, frac), 50 << 8, 100 << 8, 0, 64 << 8, sprd << 8]
hold = lambda w, n: [(w, True)] + [(w, False)] * (n - 1)
o = pitchrun('pitch_at_rest_is_the_note', SETUP0, hold(Wn(64), 40))
check('pitch_at_rest_value', set(o) == {48 << 8}, set(o))
o = pitchrun('sprd_raises_the_pitch', SETUP0, hold(Wn(64, 127), 3) + hold(Wn(64, 64), 3) + hold([tune(64), 0, 0, 0, 0, 0x0140], 3))
check('sprd_pitch_a_fifth_at_the_top', o[0] == (48 << 8) + 1778 and o[3] == (48 << 8) + 896 and o[6] == (48 << 8) + 17, [v - (48 << 8) for v in o[::3]])
def detnword(d, sp):
    r = Rig(); r.sign(1)
    return r.render(1, [tune(64), d, 0, 0, 64 << 8, sp], 0, 16, True)[0][4]
check('sprd_0_leaves_detn', [detnword(d, 0) for d in (0, 0x1234, 0x3200, 0x7F00)] == [0, 0x1234, 0x3200, 0x7F00],
      [hex(detnword(d, 0)) for d in (0, 0x1234, 0x3200, 0x7F00)])
check('sprd_widens_detn', [detnword(0x3200, sp) for sp in (0x2000, 0x4000, 0x7F00)]
      == [0x3200 + ((0x7F00 - 0x3200) * sp >> 15) for sp in (0x2000, 0x4000, 0x7F00)]
      and detnword(0x3200, 0x7F00) >= 0x7E00 and detnword(0x7F00, 0x7F00) == 0x7F00 and detnword(0, 0x4000) == 0x3F80,
      [hex(detnword(0x3200, sp)) for sp in (0x2000, 0x4000, 0x7F00)])
for v, semis in ((0, -24), (1, -12), (3, 12), (4, 24), (9, 24)):
    o = pitchrun('oct_%d' % v, (0, v, 0, 64, 64, 0), hold(Wn(64), 3))
    check('oct_%d_value' % v, o[0] == (48 + semis) << 8, o[0])
o = pitchrun('glide_follows_the_reference', (40, 2, 0, 64, 64, 0), hold(Wn(64), 50) + hold(Wn(76), 6000))
check('glide_starts_on_the_first_note', o[0] == 48 << 8, o[0])
check('glide_moves_smoothly_and_arrives', (48 << 8) < o[60] < o[300] < o[1500] <= (60 << 8) and o[-1] == 60 << 8
      and max(b - a for a, b in zip(o[50:], o[51:])) <= 8 and min(b - a for a, b in zip(o[50:], o[51:])) >= 0,
      (o[60], o[300], o[1500], o[-1]))
t63 = next(i for i, v in enumerate(o[50:]) if v >= (48 << 8) + 0.632 * 12 * 256)
check('glide_40_time_constant_145_ms', abs(t63 - 401) <= 4, t63)                 # 1 + 40 * 40 / 4 = 401 frames
o = pitchrun('glide_127', (127, 2, 0, 64, 64, 0), hold(Wn(64), 5) + hold(Wn(52), 3000))
check('glide_down', o[5] <= 48 << 8 and o[-1] < o[1000] < o[5] and all(b <= a for a, b in zip(o[5:], o[6:])), (o[5], o[1000], o[-1]))
o = pitchrun('penv_up', (0, 2, 0, 64, 127, 0), hold(Wn(64), 3000) + hold(Wn(64), 5))
check('penv_starts_high_falls_to_the_note_and_restarts', o[0] == (48 << 8) + 6047 and o[255] < (48 << 8) + 6048 * 0.38
      and o[255] > (48 << 8) + 6048 * 0.33 and o[2999] == 48 << 8 and o[3000] == o[0]
      and all(b <= a for a, b in zip(o[:3000], o[1:3000])), (o[0], o[255], o[2999], o[3000]))
o = pitchrun('penv_down', (0, 2, 0, 64, 0, 0), hold(Wn(64), 3000))
check('penv_down_rises_to_the_note', o[0] == (48 << 8) - 6144 and o[-1] in (48 << 8, (48 << 8) - 1) and all(b >= a for a, b in zip(o, o[1:])), (o[0], o[-1]))
o = pitchrun('vibrato', (0, 2, 127, 127, 64, 0), hold(Wn(64), 1200))
import itertools
ups = [i for i in range(1, len(o) - 1) if o[i - 1] < (48 << 8) <= o[i]]
check('vibrato_a_semitone_each_way_at_25_hz', max(o) - (48 << 8) in range(250, 255) and (48 << 8) - min(o) in range(250, 256)
      and len(ups) >= 9 and all(abs((b - a) - 2756.25 / 25.0) <= 1.5 for a, b in zip(ups, ups[1:])), (max(o), min(o), ups[:4]))
o = pitchrun('vibrato_slow_and_shallow', (0, 2, 20, 30, 64, 0), hold(Wn(64), 4000))
check('vibrato_depth_20', 36 <= max(o) - (48 << 8) <= 40 and 36 <= (48 << 8) - min(o) <= 41, (max(o) - (48 << 8), (48 << 8) - min(o)))
o = pitchrun('everything_at_once', (30, 3, 50, 90, 100, 1), hold(Wn(60, 80), 700) + hold(Wn(67, 30, 0x55), 700) + hold(Wn(40), 900))
o = pitchrun('clamped_low', (0, 0, 127, 64, 0, 0), hold(Wn(28), 300))
check('clamp_at_zero', min(o) == 0, min(o))
o = pitchrun('clamped_high', (0, 4, 127, 64, 127, 0), hold(Wn(100), 300))
check('clamp_at_7fff', max(o) == 0x7FFF, max(o))
o = pitchrun('ftyp_sets_bit_1', (0, 2, 0, 64, 64, 1), hold(Wn(64), 4))
rr = Rig(); rr.sign(2); rr.setup = (0, 2, 0, 64, 64, 1)
rec, _ = rr.render(2, Wn(64), 0, 16, True); rec2, _ = rr.render(2, Wn(64), 0, 16, False)
check('flags_first_record_and_ftyp', rec[1] == 3 and rec2[1] == 2, (rec[1], rec2[1]))
# FILT's word: as it is in the high-pass; in the low-pass the whole knob above the note
def filtword(ftyp, w):
    r = Rig(); r.sign(1); r.setup = (0, 2, 0, 64, 64, ftyp)
    return r.render(1, [tune(64), 0, 0, 0, w, 0], 0, 16, True)[0][7]
check('filt_word_high_pass_unchanged', [filtword(0, w) for w in (0, 0x2345, 0x4000, 0x7F00)] == [0, 0x2345, 0x4000, 0x7F00],
      [hex(filtword(0, w)) for w in (0, 0x2345, 0x4000, 0x7F00)])
check('filt_word_low_pass_above_the_note', [filtword(1, w) for w in (0, 0x2345, 0x4000, 0x7F00)] == [0x4000, 0x51A2, 0x6000, 0x7F80],
      [hex(filtword(1, w)) for w in (0, 0x2345, 0x4000, 0x7F00)])
# 12. LFO SETUP's destination names (sw_lfo_name at 0x4003bff0): a signed track gets the machine's record,
#     with its twelve names; every other track stock's
def lfoname(signed, machine=1):
    rig = Rig(); c = rig.cpu; mm = c.mem
    for i in range(0x192): mm.w(FLEX_P + i, 'b', (i * 7 + 3) & 0xFF)
    part, track = 2, 5; P = H.BANK + H.PART_OFF + part * 6322; mm.w(P + 0x22 + track, 'b', machine)
    for i, x in enumerate(b'SW\x01' if signed else b'\0\0\0'): mm.w(P + 0x3c + 30 * track + i, 'b', x)
    c.a[0] = P + 0x22 + track; c.d[1] = track; c.d[2] = 4; c.a[2] = 0x6602; c.a[4] = 0x6604
    c.a[7] = H.STACK; out = []
    c.hooks[0x4003c058] = lambda cpu: out.append(('rec', cpu.a[2]))
    c.hooks[0x4003c054] = lambda cpu: out.append(('stock', cpu.a[0], cpu.d[0]))
    c.call('sw_lfo_name')
    kept = c.d[1] == track and c.d[2] == 4 and c.a[4] == 0x6604 and c.a[7] == H.STACK
    return (out[0] if out else None), kept, rig
FLEX_P, PB_TABLE = 0x400d31ae, 0x400d5f38                # sawww.s FLEX_P, PB_TABLE
_r, _k, _rig = lfoname(True)
_rec = _r[1] if _r and _r[0] == 'rec' else 0
_txt = lambda a, n: bytes(_rig.cpu.mem.r(a + i, 'b') for i in range(n))
check('lfo_names_machine_record', _k and _rec and [_txt(_rec + 0x16 + 6 * i, 4).rstrip(b'\0') for i in range(5)]
      == [b'TUNE', b'DETN', b'MIX', b'CHRD', b'FILT'], (_r, _k))
check('all_twelve_knobs_drawn_and_named', _rec and _rig.cpu.mem.r(_rec + 0x18a, 'l') == 0x00001111
      and _rig.cpu.mem.r(_rec + 0x18e, 'l') == 0x11111111 and _txt(_rec + 0x16 + 30, 4) == b'SPRD'
      and [_txt(_rec + 0x3a + 6 * i, 4).rstrip(b'\0') for i in range(6)] == [b'GLID', b'OCT', b'VIB', b'VSPD', b'PENV', b'FTYP'],
      _rec and [_txt(_rec + 0x3a + 6 * i, 4) for i in range(6)])
check('lfo_names_flex_and_others_stock', lfoname(False)[:2] == (('stock', PB_TABLE, 1), True)
      and lfoname(False, machine=2)[:2] == (('stock', PB_TABLE, 2), True), (lfoname(False)[:2], lfoname(False, 2)[:2]))
import subprocess
_g = subprocess.run([sys.executable, os.path.join(HERE, 'gen_ssaw.py'), '--check'], capture_output=True, text=True)
check('ssaw_asm_is_what_gen_ssaw_writes', _g.returncode == 0, (_g.stdout + _g.stderr).strip())
print('test_sawww_cf: %s' % ('OK' if not fails else 'FAILED ' + ', '.join(fails)))
sys.exit(1 if fails else 0)
