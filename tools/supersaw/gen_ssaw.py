"""SAWWW, the DSP half at the per-track source seam (MaMarko's idea and name, code written by Claude).  Generates
modules/sawww/ssaw.asm, the module's DSP section and the bench's source (`--check`: 0 when the file is what this
writes).

Up to three notes of seven free-running saws (phase counters that are never reset: the saw is the counter's word),
mixed with the centre and side gains, through a 2-pole high-pass (a state-variable filter) at the chord's lowest
note.  44.1 kHz, naive saws.  Adam Szabo's curves ("How to Emulate the Super Saw", KTH 2010) are tables.

v3: the record carries the machine's knobs, as ANALOG BD's does, and the DSP works the voice's numbers out of them
once a frame from its tables (TABLES below): the ColdFire half only copies six knob words.

Labels are five characters, none a prefix of another.  Every form has a stock site or a CHIP.md register row
(tools/octa303/seam/forms2.py), read with p:( as x:( (the build places the table in X).

THE RECORD (16-bit halves in the low 16 bits of each DSP word, the bits above masked, as OCTA303 SEAM's):
  w0  $55a7   signature (stock: 0; ANALOG BD $ab09; OCTA303 $a303)
  w1  flags   bit 0: clear the filter's state; bit 1: FTYP, the low-pass output instead of the high-pass
  w2  $5a57   signature
  w3  TUNE    the knob's 16 bits: the note 0..127 (MIDI's numbers) in bits 14..8, 1/256 semitones in bits 7..0
  w4  DETN    bits 14..8: Szabo's detune curve, 0..127
  w5  MIX     bits 14..8: Szabo's mix curves, 0..127
  w6  CHRD    bits 14..8: the chord, 0..NCH-1 (CHORDS; past the last: the last)
  w7  HPF     bits 14..8: the high-pass, semitones from the chord's lowest note, 64 = on it

THE VOICE BLOCK (r7 = X:$7c00 + 2 * x:$418, the track's 64 words; OCTA303 SEAM's block on a 303 track):
  0..20 phases (the saws' order: 0..2 the notes' centre saws, 3 + 6 * note + j the sides)   21 lp  22 bp  23 n
  24..44 the saws' steps   45 gc  46 gs  47 f  48 q   49.. the frame's scratch (TB, DOFF, TI, TF, I1, I2, IL, RN)
"""
import math

SIG0, SIG1 = 0x55A7, 0x5A57
PH, LP, BP, NN, INC, GC, GS, F, Q = 0, 21, 22, 23, 24, 45, 46, 47, 48
TB, DOFF, TI, TF, I1, I2, IL, RN = 49, 50, 56, 57, 58, 59, 60, 61
HPS = 62            # the sample's high-pass output, where r6 finds it (FTYP)
W_TUNE, W_DETN, W_MIX, W_CHRD, W_HPF = 3, 4, 5, 6, 7
WORDS = 84
SR = 44100
M24 = (1 << 24) - 1

# ---- the tables (one block: the section's ptable)
OFFS_SIDE = (-0.11002313, -0.06288439, -0.01952356, 0.01991221, 0.06216538, 0.10745242)     # Szabo, at full detune
POLY = (10028.7312891634, -50818.8652045924, 111363.4808729368, -138150.6761080548, 106649.6679158292,
        -53046.9642751875, 17019.9518580080, -3425.0836591318, 404.2703938388, -24.1878824391, 0.6717417634,
        0.0030115596)                                                                         # Szabo's detune curve
LEVEL = 0.75        # seven saws in phase (DETN 0, or the first moments after power-on) through the high-pass peak near 1.3 x their sum
FMAX = 0.9          # the high-pass's f: past about 1 the state-variable filter is unstable (0.9 = 6.3 kHz)
FMAXQ = int(FMAX * (1 << 23))
PIQ = int(round(math.pi / 4 * (1 << 23)))            # f = pi * the note's step (2 sin(pi f0 / SR) for a small angle; 1.3 % high at 4 kHz)
QV = int(round(1.0 / 0.9 * (1 << 22)))                                                       # 1 / Q, Q22
# (name, notes, the second and third notes' semitones, the lowest's)
CHORDS = (('MONO', 1, 0, 0), ('OCT', 2, 12, 0), ('5TH', 2, 7, 0), ('MAJ', 3, 4, 7), ('MIN', 3, 3, 7),
          ('SUS2', 3, 2, 7), ('SUS4', 3, 5, 7), ('DIM', 3, 3, 6), ('AUG', 3, 4, 8), ('MAJ7', 3, 4, 11),
          ('MIN7', 3, 3, 10), ('PWR', 3, 7, 12), ('MAJ1', 3, 4, -5), ('MIN1', 3, 3, -5), ('SUB', 2, -12, 0),
          ('OCT2', 3, 12, 24))
NCH = len(CHORDS)


def hz(note): return 440.0 * 2 ** ((note - 69) / 12.0)


def _det(i):
    y = 0.0
    for c in POLY: y = y * (i / 127.0) + c
    return y


def tables():
    """the block's words (24 bits) and each table's offset in it"""
    t, off = [], {}
    off['INC'] = len(t)                                     # 129: the note's phase step (one more for the fraction)
    t += [int(round(hz(n) / SR * (1 << 24))) for n in range(129)]
    off['DET'] = len(t)                                     # 128: the detune curve, Q23: 0 at 0, never falling
    d, m = [], 0.0
    for i in range(128):
        m = 0.0 if i == 0 else min(1.0, max(m, _det(i))); d.append(m)
    d[127] = 1.0
    t += [min((1 << 23) - 1, int(round(v * (1 << 23)))) for v in d]
    off['G'] = len(t)                                       # 64 pairs (MIX / 2): the centre's and the sides' gain * LEVEL, Q23
    for i in range(0, 128, 2):
        x = i / 127.0
        t += [int(round((-0.55366 * x + 0.99785) * LEVEL * (1 << 23))),
              int(round((-0.73764 * x * x + 1.2841 * x + 0.044372) * LEVEL * (1 << 23)))]
    off['OFF'] = len(t)                                     # 6: the sides' offsets at full detune, Q23, signed
    t += [int(round(o * (1 << 23))) & M24 for o in OFFS_SIDE]
    off['CH'] = len(t)                                      # NCH rows of 5: n, i1, i2, the lowest's, 1 / n (Q23)
    for _name, n, i1, i2 in CHORDS:
        ints = (0, i1, i2)[:n]
        t += [n, i1 & M24, i2 & M24, min(ints) & M24, min((1 << 23) - 1, int(round((1 << 23) / n)))]
    assert all(0 <= v <= M24 for v in t)
    return t, off


TABLE, OFF = tables()


def gen(chain=False, lit='$fab1e0', state=0x7c00, hook_chain=None):
    """The section with the seam's entry of its own (sw01s).  chain: the lines for the end of another section that
    already took the seam, entered at sw00c from its "not ours" exit with r4 = the record and x:$20e written (the
    author's remix aCiDsAw chains it after OCTA303 SEAM's o3h.asm).  hook_chain: the build's 24-bit displacement
    literal ($fab3e0) for a cross-section `bra` from sw02n into OCTA303 SEAM past its displaced instruction replay,
    with SAWWW's voice blocks at `state` (X:$7b00 beside OCTA303 SEAM's X:$7c00).  lit: the build's literal for
    TABLE's address (the section's first ptable block: $fab1e0)."""
    L = []; e = L.append
    def lab(s): L.append(s + ':')
    def knob(w):                         # a = the knob's value 0..127, clean
        e('move    x:(r4+%d),a' % w); e('lsr     #8,a'); e('and     #>$7f,a'); e('move    a1,x1'); e('move    x1,a')
    def tab(name):                       # r5 = TABLE[name] + a.  The tables are read through r5 with the three
        e('move    x:(r7+%d),x0' % TB); e('add     x0,a')   # forms that have a CHIP.md register row (MODULATION's):
        if OFF[name]: e('add     #>%d,a' % OFF[name])       # move p:(r5)+,y0   move p:(r5),b   move p:(r5),x0
        e('move    a,r5')
    def clamp127():                      # a = max(0, min(127, a))
        e('move    #0,x0'); e('tst     a'); e('tlt     x0,a'); e('move    #>127,y1'); e('cmp     y1,a'); e('tge     y1,a')
    def saw():                           # x0 = this saw's step, r1 its phase, r2 the next step; x1 the saw before, b the sum
        e('move    x:(r1),a')
        e('add     x0,a         x:(r2)+,x0')
        e('add     x1,b')                # the saw before this one: independent work between the add and its move (T25)
        e('move    a1,x1')
        e('move    a1,x:(r1)+')
    L.append('; ssaw -- generated by tools/supersaw/gen_ssaw.py (SAWWW, the DSP half at the source seam).  Do not edit.')
    if chain: L[:] = ['; SAWWW (tools/supersaw/gen_ssaw.py): a record that is not OCTA303\'s comes here']; lab('sw00c')
    else:
        lab('sw01s')
        e('move    a,x:>$20e'); e('move    x:>$209,r4')
    e('move    x:(r4),a'); e('and     #>$ffff,a'); e('move    a1,x0'); e('move    x0,a')
    e('move    #>$%x,x0' % SIG0); e('cmp     x0,a'); e('bne     sw02n')
    e('move    x:(r4+2),a'); e('and     #>$ffff,a'); e('move    a1,x0'); e('move    x0,a')
    e('move    #>$%x,x0' % SIG1); e('cmp     x0,a'); e('beq     sw03y')
    lab('sw02n'); e(('bra     >%s' % hook_chain) if hook_chain else 'rts')
    lab('sw03y')
    e('move    x:>$20b,a'); e('add     #>$80,a'); e('move    a,x:>$20b')
    for m in (0, 1, 2, 4, 5, 6, 7): e('move    #>$ffffff,m%d' % m)   # as o3h, and m2 / m5 (r2 and r5 walk here):
                                                                      # linear is what stock leaves in them too
    e('move    #0,r3')
    e('move    x:>$418,a'); e('asl     a'); e('add     #>$%x,a' % state); e('move    a,r5'); e('lua     (r5+0),r7')
    e('move    x:(r4+1),a'); e('and     #>$1,a'); e('move    a1,x1'); e('move    x1,a'); e('beq     sw08o')
    e('move    #0,x0')
    for s in (LP, BP): e('move    x0,x:(r7+%d)' % s)
    lab('sw08o')
    # ---- the frame's numbers, from the knobs
    e('move    #>%s,x0' % lit); e('move    x0,x:(r7+%d)' % TB)
    e('move    #>%d,x0' % QV); e('move    x0,x:(r7+%d)' % Q)
    e('move    x:(r4+%d),a' % W_TUNE); e('and     #>$ff,a'); e('move    a1,x:(r7+%d)' % TF)
    knob(W_TUNE); e('move    a1,x:(r7+%d)' % TI)
    knob(W_DETN); tab('DET'); e('lua     (r7+%d),r6' % DOFF)       # the six offsets at this detune
    e('move    p:(r5),x0')                                         # x0 = the detune
    e('move    x:(r7+%d),a' % TB); e('add     #>%d,a' % OFF['OFF']); e('move    a,r5')
    e('do      #6,sw22d')
    e('move    p:(r5)+,y0'); e('mpy     y0,x0,a'); e('move    a1,x1'); e('move    x1,x:(r6)+')
    lab('sw22d')
    knob(W_CHRD)                                                   # the chord's row: n, i1, i2, the lowest's, 1 / n
    e('move    #>%d,y1' % (NCH - 1)); e('cmp     y1,a'); e('tge     y1,a')
    e('move    a,b'); e('asl     a'); e('asl     a'); e('add     b,a'); tab('CH')
    for dst in (NN, I1, I2, IL, RN): e('move    p:(r5)+,y0'); e('move    y0,x:(r7+%d)' % dst)
    knob(W_MIX); e('and     #>$7e,a'); tab('G')                    # the gains (a pair per two steps of MIX), each * 1 / n
    e('move    x:(r7+%d),x0' % RN)
    e('move    p:(r5)+,y0'); e('mpy     y0,x0,a'); e('move    a1,x:(r7+%d)' % GC)
    e('move    p:(r5)+,y0'); e('mpy     y0,x0,a'); e('move    a1,x:(r7+%d)' % GS)
    knob(W_HPF)                                                    # the high-pass's f
    e('move    x:(r7+%d),x0' % TI); e('add     x0,a'); e('move    x:(r7+%d),x0' % IL); e('add     x0,a')
    e('move    #>64,x0'); e('sub     x0,a'); clamp127(); tab('INC')
    e('move    p:(r5)+,y0'); e('move    #>%d,x0' % PIQ); e('mpy     y0,x0,a'); e('asl     #2,a,a')
    e('move    #>%d,y1' % FMAXQ); e('cmp     y1,a'); e('tge     y1,a')        # (all 56 bits: a is positive, up to 1.8)
    e('move    a1,x:(r7+%d)' % F)
    e('lua     (r7+%d),r6' % INC); e('lua     (r7+%d),r1' % (INC + 3))        # the notes' steps
    e('move    x:(r7+%d),a' % TI); e('bsr     sw20n')
    for k, src in ((1, I1), (2, I2)):
        e('move    x:(r7+%d),a' % NN); e('move    #>%d,x0' % k); e('cmp     x0,a'); e('ble     sw23e')
        e('move    x:(r7+%d),a' % TI); e('move    x:(r7+%d),x0' % src); e('add     x0,a'); e('bsr     sw20n')
    lab('sw23e')
    e('move    x:(r7+%d),a' % NN); e('move    a,b'); e('asl     a'); e('add     b,a'); e('asl     a'); e('move    a1,y1')   # y1 = 6 n
    # FTYP (w1 bit 1): r6 -> the word that goes out, the high-pass's (this sample's) or the low-pass state
    # (the sample before's; the same filter, the cutoff where FILT puts it).  r6 is free from here to the rts.
    e('lua     (r7+%d),r6' % HPS)
    e('move    x:(r4+1),a'); e('and     #>$2,a'); e('move    a1,x1'); e('move    x1,a'); e('beq     sw24h')
    e('lua     (r7+%d),r6' % LP)
    lab('sw24h')
    # ---- the sample loop
    e('do      #16,sw09e')
    e('lua     (r7+%d),r1' % PH); e('lua     (r7+%d),r2' % INC)
    e('move    x:(r7+%d),a' % NN); e('move    #0,x1')
    e('clr     b'); e('move    x:(r2)+,x0')
    e('do      a,sw13c'); saw(); lab('sw13c')                # the centre saws
    e('add     x1,b'); e('lua     (r7+%d),r1' % (PH + 3)); e('lua     (r7+%d),r2' % (INC + 3))
    e('asr     #3,b,b'); e('move    #0,x1'); e('move    b1,y0')
    e('clr     b'); e('move    x:(r2)+,x0')
    e('do      y1,sw14s'); saw(); lab('sw14s')               # the side saws
    e('add     x1,b')
    # the mix: (centres / 8) * gc + (sides / 8) * gs, the gains Q23
    e('move    x:(r7+%d),x0' % GC); e('mpy     y0,x0,a'); e('asr     #5,b,b')
    e('move    b1,y0'); e('move    x:(r7+%d),x0' % GS); e('mpy     y0,x0,b'); e('asl     #2,b,b'); e('add     b,a')
    e('move    a1,x1'); e('move    x1,a')                    # x, clean
    # the high-pass, a state-variable filter (Chamberlin): hp = x - lp - q bp;  bp += f hp;  lp += f bp
    # (f Q23, q Q22: exact enough at 27 Hz, where a biquad's 24-bit coefficients were not)
    e('move    x:(r7+%d),x0' % LP); e('sub     x0,a')
    e('move    x:(r7+%d),y0' % BP); e('move    x:(r7+%d),x0' % Q); e('mpy     y0,x0,b'); e('asl     b'); e('sub     b,a')
    e('move    a,y0'); e('move    y0,x:(r7+%d)' % HPS)       # limited: a peak past full scale clips, never wraps
    e('move    x:(r6),x0'); e('move    x0,x:(r3)+'); e('move    x0,x:(r3)+')
    e('move    x:(r7+%d),x0' % F); e('mpy     y0,x0,b')
    e('move    x:(r7+%d),x1' % BP); e('add     x1,b'); e('move    b,x1'); e('move    x1,x:(r7+%d)' % BP)
    e('move    b,y0'); e('mpy     y0,x0,b')
    e('move    x:(r7+%d),x1' % LP); e('add     x1,b'); e('move    b,x1'); e('move    x1,x:(r7+%d)' % LP)
    lab('sw09e')
    e('move    ssh,x0'); e('move    x0,a'); e('move    #>$426,x0'); e('cmp     #>$39e,a'); e('beq     sw11r')   # back into
    e('move    #>$221,x0'); lab('sw11r'); e('move    x0,ssh'); e('nop'); e('rts')                                  # stock, as o3h
    # ---- one note's steps: a = the note (an integer, signed); r6 -> its centre's step, r1 -> its six sides'
    lab('sw20n')
    clamp127(); tab('INC')
    e('lua     (r7+%d),r2' % DOFF)
    e('move    p:(r5)+,y0'); e('move    p:(r5),b'); e('move    y0,a'); e('sub     a,b'); e('move    b1,y0')
    e('move    x:(r7+%d),x0' % TF); e('mpy     y0,x0,b'); e('asl     #15,b,b'); e('add     b,a')   # + the fraction's share
    e('move    a1,x1'); e('move    x1,x:(r6)+'); e('move    a1,y0')
    e('do      #6,sw21s')
    e('move    x:(r2)+,x0'); e('mpy     y0,x0,b'); e('add     x1,b'); e('move    b1,x0'); e('move    x0,x:(r1)+')
    lab('sw21s')
    e('rts')
    return [('        ' + s) if not s.endswith(':') and not s.startswith(';') else s for s in L]


if __name__ == '__main__':
    import os, sys
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.normpath(os.path.join(here, '..', '..', 'modules', 'sawww', 'ssaw.asm'))
    out_chain = os.path.normpath(os.path.join(here, '..', '..', 'modules', 'sawww', 'ssaw_chain.asm'))
    text = '\n'.join(gen()) + '\n'
    text_chain = '\n'.join(gen(state=0x7b00, hook_chain='$fab3e0')) + '\n'
    args = [a for a in sys.argv[1:] if a != '--check']
    if '--check' in sys.argv:
        if open(out).read() != text:
            sys.exit('%s is not what gen_ssaw.py writes: python3 tools/supersaw/gen_ssaw.py' % out)
        if not os.path.exists(out_chain) or open(out_chain).read() != text_chain:
            sys.exit('%s is not what gen_ssaw.py writes: python3 tools/supersaw/gen_ssaw.py' % out_chain)
        print('ssaw.asm and ssaw_chain.asm are current')
    else:
        open(out, 'w').write(text)
        open(out_chain, 'w').write(text_chain)
        print('wrote', out, 'and', out_chain, len(gen()), 'lines;', len(TABLE), 'table words')
    if args: open(args[0], 'w').write(' '.join('%06x' % w for w in TABLE) + '\n')    # the tables, for the bench
