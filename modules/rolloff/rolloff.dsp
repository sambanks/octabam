// ROLLOFF, the Faust model. It follows the DSP step for step (knobs and
// targets once a 16-sample block, depths as lines across it, the same 33-point
// tables) in floating point, so the two null to the DSP's 24-bit rounding.
// rolloff_ref.py is the same thing in the DSP's own integers.
declare name "ROLLOFF";
declare description "A highpass and lowpass that never add gain, for a sound-on-sound feedback path";
import("stdfaust.lib");

// Raw knob values 0..127, fractions allowed (LFOs). The Octatrack's own layout.
LP   = hslider("[0]LP",   127, 0, 127, 0.001);   // 13 Hz .. 18.9 kHz, a semitone a step; 127 = OFF
LDEP = hslider("[1]LDEP", 127, 0, 127, 0.001);   // the most a pass loses, 24 dB (k/126)^2; 127 = FULL
LSLP = nentry("[2]LSLP",  0, 0, 1, 1);           // 0 = 6 dB/oct, 1 = 12
HP   = hslider("[3]HP",   0, 0, 127, 0.001);     // 0 = OFF
HDEP = hslider("[4]HDEP", 127, 0, 127, 0.001);
HSLP = nentry("[5]HSLP",  0, 0, 1, 1);
LINK = nentry("[6]LINK",  0, 0, 1, 1);           // HP moves both corners, LP is the distance

BLK   = 16;
blk   = (ba.time % BLK) == 0;                    // the first sample of a block
SHIFT = 7.6296;                                  // the 12 dB tables are the 6 dB ones this far along
MS    = 1.0/512;                                 // a section starts from here
EPS   = 16.0/8388608;
if(c, a, b) = select2(c, b, a);

// ---- the laws, read as the DSP reads them: every fourth step, straight lines between
hz(k) = 20000 * pow(2, (k - 127)/12);
om(k) = 2*ma.PI*min(hz(k), 0.49*44100)/44100;
pw(two) = if(two, sqrt(0.5), 0.5);               // one section -3 dB at the label, each of two -1.5
gh(two, k) = g/(1 + g) with { g = tan(om(k)/2)*sqrt(1/pw(two) - 1); };
bl(two, k) = 1 - (q - sqrt(q*q - 1)) with { q = (1 - pw(two)*cos(om(k)))/(1 - pw(two)); };
cut(two, k) = 1 - pow(10, 0 - if(two, 0.6, 1.2)*pow(k/126, 2));
grid(f, k) = f(i) + (k - i)/4*(f(i + 4) - f(i)) with { i = 4*floor(k/4); };
depth(two, k, edge) = if(k >= 127, 1, grid(cut(two), k))*min(1, edge);

// ---- one filter's control: the gliding knob, then each section's depth m, corner b,
// slope of m, leak mu, and the factor f its state takes on a block's first sample.
// Moving a corner or a depth can release stored energy: f and mu pay for it.
moves(law, sh, k, two, dep, edge) = step ~ si.bus(10) with {
  step(kg, sl, m1, b1, s1, u1, m2, b2, s2, u2) =
      kgn, if(blk, two, sl), sect(m1, b1, s1, u1, mt1), sect(m2, b2, s2, u2, mt2), fac(m1, b1, mt1), fac(m2, b2, mt2)
  with {
    kj  = if(two != sl, max(0, min(127, kg + if(two, sh, 0 - sh))), kg);
    kgn = if(blk, if((abs(k - kj) < 1.0/256) | (m1 == 0), k, kj + (k - kj)/8), kg);
    bt  = grid(law(two), kgn);
    mt1 = depth(two, dep, edge);
    mt2 = if(two, mt1, 0);
    fresh(m, mt) = (m < MS) & (mt > m);
    m0(m, mt) = if(fresh(m, mt), min(mt, MS), m);
    // a fade out steps in whole 24-bit units, so that it ends when the DSP's does: a filter
    // that has finished fading takes a new corner at once, one that has not glides to it
    sect(m, b, s, u, mt) = mn, if(blk, bt, b), sn, un with {
      d  = mt - m0(m, mt);
      close = abs(d) < EPS;
      sn = if(blk, if(close, 0, if(d > 0, min(d/128, m0(m, mt)/8), floor(d*65536)/8388608)), s);
      un = if(blk, if((d > 0) & (close == 0), sn/max(1e-9, 2*m0(m, mt)), 0), u);
      mn = if(blk, if(close, mt, m0(m, mt)), m) + sn;
    };
    fac(m, b, mt) = if(blk, if(fresh(m, mt), 0, if(bt < b, 2*q/(1 + q), 1)), 1) with {
      q = (1 - b)*bt/max(1e-12, (1 - bt)*b);
    };
  };
};

// ---- the sections. The HP takes away a trapezoidal lowpass (zero at Nyquist, so the
// top end is left alone); the LP is a weighted average of its input and its state.
hps(m, b, u, f, x) = step ~ _ : !, _ with {
  step(z) = low + b*d, x - m*low with { s = z*f*(1 - u); d = x - s; low = s + b*d; };
};
lps(m, b, u, f, x) = step ~ _ : !, _ with {
  step(z) = s + b*d, x - m*(1 - b)*d with { s = z*f*(1 - u); d = x - s; };
};

lpk = min(127, LP + LINK*HP);
hc = moves(gh, SHIFT, HP, HSLP, HDEP, HP);
lc = moves(bl, 0 - SHIFT, lpk, LSLP, LDEP, 127 - lpk);
two(sec, c, x) = c, x : pair with {
  pair(kg, sl, m1, b1, s1, u1, m2, b2, s2, u2, f1, f2, y) = sec(m2, b2, u2, f2, sec(m1, b1, u1, f1, y));
};
chan(x) = two(lps, lc, two(hps, hc, x));
process = chan, chan;
