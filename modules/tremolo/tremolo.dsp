declare name "tremolo";
declare description "TREMOLO's listening prototype: continuous-time, per sample. Amplitude tremolo to auto-pan (WID), equal-power gain law, FREE / TRIG / CLK sync. The block-based reference (tremolo_ref.py, to come) is what the DSP is proven against.";

import("stdfaust.lib");

// ---------------------------------------------------------------------------
// The knobs, on the module's laws (k = 0..127)
// ---------------------------------------------------------------------------
spdk = hslider("[0]SPD", 80, 0, 127, 1);
depk = hslider("[1]DEP", 96, 0, 127, 1);
slwk = hslider("[2]SLEW", 0, 0, 127, 1);
widk = hslider("[3]WID", 0, 0, 127, 1);
sync = nentry("[4]SYNC [style:menu{'FREE':0;'TRIG':1;'CLK':2}]", 0, 0, 2, 1);
skwk = hslider("[5]SKEW", 64, 0, 127, 1);
shp  = nentry("[6]SHP [style:menu{'SINE':0;'TRI':1;'SQR':2;'RND':3}]", 0, 0, 3, 1);

// Stand-ins for what the ColdFire side will publish
bpm  = hslider("[7]BPM (sim)", 120, 30, 300, 0.1);
trig = button("[8]TRIG (sim)");
play = button("[9]PLAY (sim)");

// ---------------------------------------------------------------------------
// Rate. FREE and TRIG: 0.125 x 2^(7k/127) Hz, 0.125..16 Hz (18.1 steps an
// octave). CLK and CTRG: 14 tempo divisions, in quarter notes, by period.
// ---------------------------------------------------------------------------
hz   = 0.125 * 2^(7*spdk/127);
ndiv = 14;
divi = min(ndiv - 1, int(spdk * ndiv / 128));
beats = ba.selectn(ndiv, divi,
          16, 8, 4, 2, 1.5, 1, 0.75, 2/3, 0.5, 0.375, 1/3, 0.25, 1/6, 0.125);
clkhz = bpm / 60 / beats;

// ---------------------------------------------------------------------------
// Phase. phi = 0 is the gain's peak: CLK's bar start and TRIG's reset land
// on full level, and the dip falls between.
// ---------------------------------------------------------------------------
rise(x) = x > x';
rst  = (sync == 1) & rise(trig);
inc  = hz / ma.SR;
phfree = loop ~ _ with { loop(p) = select2(rst, ma.frac(p + inc), 0); };

t    = (+(1) : *(1 - rise(play))) ~ _;         // samples since PLAY
phclk = ma.frac(t * clkhz / ma.SR);

phi  = select2(sync == 2, phfree, phclk);
dphi = select2(sync == 2, inc, clkhz / ma.SR);

// ---------------------------------------------------------------------------
// Shapes: c in [0,1], 1 = full level. SKEW s is the share of the cycle the
// fall takes (64 = even); psi maps the fall to [0, 1/2) and the rise to
// [1/2, 1). SQR is on during the fall share, so SKEW is its duty cycle.
// RND ignores SKEW: a new level each half cycle.
// ---------------------------------------------------------------------------
s    = max(1/256, skwk / 128);                 // 64 is exactly even
warp(x) = select2(x < s, 0.5 + 0.5*(x - s)/(1 - s), 0.5*x/s);

csin(y) = 0.5 + 0.5*cos(2*ma.PI*y);
ctri(y) = abs(2*y - 1);
csqr(y) = y < 0.5;
periodic(x) = ba.selectn(3, min(shp, 2), csin(y), ctri(y), csqr(y))
with { y = warp(x); };

w    = widk / 127;
lead = 0.5 * widk / 127;                       // R's lead, cycles: 127 is exact antiphase
phR  = ma.frac(phi + lead);

halfstep(x) = (x >= 0.5) != (x' >= 0.5);
n1 = no.noise;
u(n) = 0.5 + 0.5*n;
rndL = ba.sAndH(halfstep(phi), u(n1));
// R on RND: WID moves it from L's level (0) to L's complement (127), a
// random pan position each half cycle at equal power.
rndR = rndL + w*(1 - 2*rndL);

cL = select2(shp == 3, periodic(phi), rndL);
cR = select2(shp == 3, periodic(phR), rndR);

// SLEW: a one-pole on c, time constant (k/128)/4 of a cycle (as VIBRATO)
tau  = slwk / 128 * 0.25 / max(dphi * ma.SR, 1e-3) * ma.SR;
pole = exp(-1 / max(tau, 1e-3));
slew = si.smooth(pole);

// ---------------------------------------------------------------------------
// Gain: g = sin(pi/2 (1 - d + d c)). Unity at d = 0, never above unity;
// at d = 1 and WID 127, gL^2 + gR^2 = 1 (equal-power auto-pan) wherever
// R's c is L's complement: SINE and TRI at SKEW 64, SQR at any duty with
// SKEW 64, and RND. A skewed SINE or TRI half a cycle ahead is not a
// complement, so there WID 127 is a phase-offset stereo tremolo, not a pan.
// The minimum edge limits c before the law (a full swing in no less than
// 2 ms), so an antiphase edge crossfades at equal power and each edge is a
// sine-shaped ramp in g.
// ---------------------------------------------------------------------------
d    = depk / 127;
gain(c) = sin(ma.PI/2 * (1 - d + d*c));
maxstep = 1 / (0.002 * ma.SR);
// Run on h = 1 - c so the state starts at full level, not silence.
limit(x) = 1 - (edge2 ~ _) with { edge2(h) = h + max(-maxstep, min(maxstep, (1 - x) - h)); };

gL = cL : slew : limit : gain;
gR = cR : slew : limit : gain;

process = _, _ : *(gL), *(gR);
