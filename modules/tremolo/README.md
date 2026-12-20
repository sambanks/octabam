# `tremolo` -- TREMOLO

An amplitude tremolo that becomes an auto-pan as WID goes to 127.

A per-track insert with no buffer, so it runs on FX1 or FX2, beside the bus
servers too. SINE, TRI, SQR or RND; SKEW tilts the cycle (backwards swells
at one end, sharp pulses at the other, and SQR's duty); WID moves R's phase
up to half a cycle, so 0 is a mono tremolo, 64 a stereo swirl and 127 an
auto-pan. SYNC runs it free, restarts it on the track's trigs, or locks it
to the clock. [`tremolo.dsp`](tremolo.dsp) is the Faust listening model;
[`tremolo_ref.py`](tremolo_ref.py) is the integer reference the DSP is proved
against, bit for bit (`tools/verify/verify_tremolo.py`).

**Not yet run on a unit** (`bench_only`). Until the ColdFire clock unit
exists, CLK runs at the tempo with a free phase and TRIG never fires (see
"Sync" below).

## Knobs

| page | slot | name | range | what it does |
|---|---|---|---|---|
| 1 | 0 | SPD | 0-127, default 80 | FREE and TRIG: 0.125 x 2^(7k/127) Hz, 0.125 Hz at 0, 0.5 at 36, 2.7 at 80, 5.1 at 97, 16 at 127. CLK: 14 divisions, slowest first: 4 BAR, 2 BAR, 1 BAR, 1/2, 1/4., 1/4, 1/4T, 1/8., 1/8, 1/8T, 1/16., 1/16, 1/16T, 1/32 (k 14/128) |
| 1 | 1 | DEP | 0-127, default 96 | d = k/127. 0 is the dry, bit for bit; the dip is 3 dB at 64, 8.5 at 96, 15 at 112, about 85 at 127 |
| 1 | 2 | SLEW | 0-127, default 0 | a one-pole on the shape, time constant (k/128)/4 of a cycle |
| 1 | 3 | WID | 0-127, default 0 | R's phase lead, (k/127)/2 of a cycle: 127 is exact antiphase. On RND it moves R from L's level to L's complement |
| 1 | 4 | SKEW | 0-127, default 64 | the fall's share of the cycle, s = k/128 (held in 1/256..255/256): 64 is even, low values drop fast and swell back slowly, high values decay slowly and rise sharply. On SQR it is the duty; RND ignores it |
| 2 | 6 | SHP | SINE / TRI / SQR / RND | the shape |
| 2 | 8 | SYNC | FREE / TRIG / CLK | see below |

## FUNC stops

Holding FUNCTION while turning a knob walks it through stops, one a detent;
without FUNCTION a knob turns as stock (one unit a detent, x7 pushed).
VIBRATO's and LOFI2's mechanism: `func_stops.s`, a ColdFire `Linked` unit,
gives each knob its own entry and table at `P+0x12a + 4*slot`.

| knob | stops (raw) | what they are |
|---|---|---|
| SPD (FREE, TRIG) | 0 18 36 54 73 91 109 127 | 0.125, 0.25, 0.5, 1, 2, 4, 8, 16 Hz |
| SPD (CLK) | 0 10 19 28 37 46 55 64 74 83 92 101 110 119 | each division's first value, 4 BAR .. 1/32 |
| DEP | 0 38 63 85 106 122 127 | dips of 0, 1, 3, 6, 12, 24 dB, silence |
| SLEW | 0 32 64 96 127 | quarters |
| WID | 0 32 64 96 127 | 0, 45, 90, 135, 180 degrees |
| SKEW | 0 16 32 48 64 80 96 112 127 | eighths; 64 is even |

SPD picks its table on each turn from SYNC in the open page's page-2 bytes
of the current track's live lane (`0x80000810 + 72 t`, `+0x32` FX1 / `+0x38`
FX2, byte +2), as LOFI2's FREQ reads MODE. `tools/verify/verify_tremolo_knobs.py`
(a gate) runs every entry under Unicorn: each table both ways and from every
value, multi-detent turns, plain and pushed turns, PERSONALIZE's FUNCTION +
ENCODER, and SPD's table on SYNC across FX1/FX2 and tracks 1 and 8.

## The law

The phase 0 is the gain's peak. Each channel's level c (1 = full) comes from
the shape at its phase; SLEW smooths c; the depth gives u = d(1 - c), and the
gain is g = cos(pi/2 u). So the gain is never above unity, DEP 0 passes the
input untouched, and at WID 127 and full depth gL^2 + gR^2 = 1 wherever R's
c is L's complement (SINE and TRI at SKEW 64, SQR at any duty with SKEW 64,
RND): the pan holds its power through the centre. A skewed SINE or TRI half
a cycle ahead is not a complement, so there WID 127 is a stereo tremolo with
a phase offset rather than a pan.

Every discontinuity takes at least 2 ms: u moves at most a full swing in
88.2 samples. That one limit catches SQR's edges, the ramps' resets at the
SKEW ends, RND's steps, TRIG and CLK jumps and DEP jumps. Because it limits
u, not g, an antiphase edge crossfades at equal power too.

## Sync

- **FREE**: SPD in Hz, the phase runs free.
- **TRIG**: SPD in Hz; the phase resets to the peak on the block where the
  track's trig counter changes, so every note starts at full level.
- **CLK**: SPD selects a division; the phase follows the published clock
  position (a place in a 48-beat window, which every division divides), and
  free-runs at the tempo on blocks where the position does not move
  (transport stopped). The rate comes from stock's tempo word in the record.

The DSP reads the clock position and the trig counter from words the record
does not otherwise use for this effect: page-1 slot 5 (`r6+$5`, the position's
bits 22-7) and the page-2 halfword of slots 10/11 (`r6+$e`: the position's
bits 6-0 and the counter). With no ColdFire unit publishing them they stay
0: CLK free-runs at the tempo and TRIG never fires. The unit that publishes
them (modelled on EUCLID's clock and EVENTS) is the next step.

## Implementation

Per 16-sample block: the knob decode, the phase, the shape at the block's
end phase for each channel, SLEW, the depth and the edge, and a table read
for the gain; per sample the gain walks a 16th of the way to the block's
target (snapped when within 16 LSBs, so the dry returns exactly) and out =
x + x(-h). SKEW's two reciprocals (1/s, 1/(1-s)) are divided out only when
its word moves. The P table is 127 words: INC, sin^2 and the gain law (33
each), the division counts M and their tempo factors (14 each).

The slot comes from r7 (TRAPS, "an FX2 id is also an FX1 id"): (r7 >> 8) -
0x61 mod 3 is 0 on FX1 and 1 on FX2, which decides whether the tempo word
(the record's word 31) is `r6+$19` or `r6+$13`.

## Load

14 cycles a sample per instance (`make cycles REMIX=tremolo`): eight on one
core (FX1 and FX2 of four tracks) are 112 of the 3,120 usable. On dsp_host's
block meter, 650-780 instructions a block, against VIBRATO's 1,787.

## Open

- The ColdFire clock and trig unit (CLK's phase lock, TRIG).
- SPD's display in CLK: the division's name rather than 0-127.
- A unit run, then `Evidence(Level.UNIT, ...)` in place of `bench_only`.
