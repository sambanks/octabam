# `tremolo` -- TREMOLO

An amplitude tremolo that becomes an auto-pan as WID goes to 127.

A per-track insert with no buffer, so it runs on FX1 or FX2, beside the bus
servers too. SINE, TRI, SQR or RND; SKEW tilts the cycle (backwards swells
at one end, sharp pulses at the other, and SQR's duty); WID moves R's phase
up to half a cycle, so 0 is a mono tremolo, 64 a stereo swirl and 127 an
auto-pan; SPH sets where a cycle starts. SYNC runs it free, restarts it on
the track's trigs, locks it to the clock, or runs at a tempo division and
restarts on the track's trigs. [`tremolo.dsp`](tremolo.dsp) is the Faust listening model;
[`tremolo_ref.py`](tremolo_ref.py) is the integer reference the DSP is proved
against, bit for bit (`tools/verify/verify_tremolo.py`).

Run on an MKII (Bryan T): sixteen instances, FX1 and FX2 of
all eight tracks, in an everyday remix with LOAD METER, and a few hours'
playing; TRIG restarts on sample and trigless trigs alike. The CLK and TRIG
paths are also proven under the ColdFire port on a real project with the
DSP emulated (see "Sync").

## Knobs

| page | slot | name | range | what it does |
|---|---|---|---|---|
| 1 | 0 | SPD | 0-127, default 80 | FREE and TRIG: 0.125 x 2^(7k/127) Hz, 0.125 Hz at 0, 0.5 at 36, 2.7 at 80, 5.1 at 97, 16 at 127. CLK and CTRG: 14 divisions, slowest first: 4 BAR, 2 BAR, 1 BAR, 1/2, 1/4., 1/4, 1/8., 1/4T, 1/8, 1/16., 1/8T, 1/16, 1/16T, 1/32 (k 14/128), so the rate rises monotonically |
| 1 | 1 | DEP | 0-127, default 96 | d = k/127. 0 is the dry, bit for bit; the dip is 3 dB at 64, 8.5 at 96, 15 at 112, about 85 at 127 |
| 1 | 2 | SLEW | 0-127, default 0 | a one-pole on the shape, time constant (k/128)/4 of a cycle |
| 1 | 3 | WID | 0-127, default 0 | R's phase lead, (k/127)/2 of a cycle: 127 is exact antiphase. On RND it moves R from L's level to L's complement |
| 1 | 4 | SKEW | shown 0% to 99%, default 50% (raw 0-127, default 64) | the fall's share of the cycle, s = k/128 (held in 1/256..255/256): 64 is even, low values drop fast and swell back slowly, high values decay slowly and rise sharply. On SQR it is the duty; RND ignores it |
| 1 | 5 | SPH | 0-127, default 0 | start phase, k/128 of a cycle, added to the phase the shapes see: where TRIG and CTRG restart, and CLK's offset from the beat (64 puts the trough on the downbeat). 0 is the full-level point; in FREE it only shifts the wave |
| 2 | 6 | SHP | SINE / TRI / SQR / RND | the shape. RND draws a new level each half cycle and, in TRIG and CTRG, on every trig |
| 2 | 8 | SYNC | FREE / TRIG / CLK / CTRG | see below |

## FUNC stops

Holding FUNCTION while turning a knob walks it through stops, one a detent;
without FUNCTION a knob turns as stock (one unit a detent, x7 pushed).
VIBRATO's and LOFI2's mechanism: `func_stops.s`, a ColdFire `Linked` unit,
gives each knob its own entry and table at `P+0x12a + 4*slot`.

| knob | stops (raw) | what they are |
|---|---|---|
| SPD (FREE, TRIG) | 0 18 36 54 73 91 109 127 | 0.125, 0.25, 0.5, 1, 2, 4, 8, 16 Hz |
| SPD (CLK, CTRG) | 0 10 19 28 37 46 55 64 74 83 92 101 110 119 | each division's first value, 4 BAR .. 1/32 |
| DEP | 0 38 63 85 106 122 127 | dips of 0, 1, 3, 6, 12, 24 dB, silence |
| SLEW | 0 32 64 96 127 | quarters |
| WID | 0 32 64 96 127 | 0, 45, 90, 135, 180 degrees |
| SKEW | 0 16 32 48 64 80 96 112 127 | eighths: shown 0% 13% 25% 38% 50% 63% 75% 88% 99%; 50% is even |
| SPH | 0 16 32 48 64 80 96 112 127 | eighths of a cycle, 45 degrees apart |

SPD picks its table on each turn from SYNC in the open page's page-2 bytes
of the current track's live lane (`0x80000810 + 72 t`, `+0x32` FX1 / `+0x38`
FX2, byte +2), as LOFI2's FREQ reads MODE: the divisions in CLK and CTRG. `tools/verify/verify_tremolo_knobs.py`
(a gate) runs every entry under Unicorn: each table both ways and from every
value, multi-detent turns, plain and pushed turns, PERSONALIZE's FUNCTION +
ENCODER, and SPD's table on SYNC across FX1/FX2 and tracks 1 and 8.

## Readouts

The knobs print what they set, not 0-127 (`readouts.s`, a DRAM unit; LOFI2's form). On a FUNC stop the stop's name shows; between stops, the value itself. Five characters at most.

| knob | on the stops | between them |
|---|---|---|
| SPD (FREE, TRIG) | 0.125, 0.25, 0.5, 1Hz, 2Hz, 4Hz, 8Hz, 16Hz | Hz |
| SPD (CLK, CTRG) | the division at every value: 4BAR, 2BAR, 1BAR, 1/2, 1/4., 1/4, 1/8., 1/4T, 1/8, 1/16., 1/8T, 1/16, 1/16T, 1/32 | |
| DEP | 0dB, -1dB, -3dB, -6dB, -12dB, -24dB, FULL | the dip in dB |
| WID | 0, 45, 91, 136, 180 | degrees; on RND, where it is no phase, 0-127 |
| SKEW | 0%, 13%, 25%, 38%, 50%, 63%, 75%, 88%, 99% | the fall's share of the cycle, SQR's duty; 50% is even |
| SPH | 0, 45, 90 .. 315, 357 | degrees |
| SLEW | 0-127 | 0-127 |

SPD reads SYNC, and WID reads SHP, by the FUNC stops' lookup (the current track, the open page). Stored values are unchanged. The knob gate compares every value with `tremolo_ref.py`'s laws.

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
- **TRIG**: SPD in Hz; the phase resets to SPH on a block whose track
  trigged (a sample trig or a trigless one), so at SPH 0 every note starts
  at full level.
- **CLK**: SPD selects a division; the phase is the place in a 48-beat
  window (which every division divides) times the division's cycles in it,
  so it follows the sequencer from PLAY. It follows the master tempo, not
  the track's own speed. While the transport is stopped the position holds
  and the phase free-runs at the tempo.
- **CTRG**: SPD selects a division, as in CLK, and the phase resets to SPH
  on the track's trigs, as in TRIG, ignoring the clock position. Every
  note gets the same rhythmic shape from its own start: unlike CLK, a trig
  that falls mid-cycle (a dotted division, an off-beat step, a microtimed or
  live-recorded trig) still starts at the same point.

**TRIG needs no ColdFire code.** The stock frame record pass (`0x40004bd4`)
reads the per-track flags byte the sequencer sets on a trig (`0x80004858 +
8 t`, set at `0x4000c65e`, cleared by the pass at `0x40004d2e`: the same byte
the LFO TRIG modes read) and, when its bits 0-1 are set, sets bit 7 of the
track's record halfword 30 for that frame. The DSP reads it as bit 15 of
`r6+$18` (FX1) / `r6+$12` (FX2). Watched under the port on PROJECT 261220
(bank 1, pattern 1): the bit appears in the outgoing record on exactly the
frames the flags byte carries a trig. A trig that does not set the flags
byte does not reset TREMOLO; in that project track 1's step-0 and first-loop
step-6 trigs set none, its later trigs do.

**CLK's position** is published by `clock.s`, a ColdFire unit in DRAM, from
a detour at `0x4000d568`: the instruction EUCLID's publisher (at `0x4000d562`,
right after the record packer) hands back to, so the two chain. Each frame
it adds the frame clock's (`0x46104cf0`, tempo24 x 16 a frame, a quarter note
= 63,504,000) delta, in units of 16, while the transport plays (`0x800065b8`
== 1), modulo the 48-beat window, scales it to 23 bits, and writes it into
the outgoing record (`0x80000110 + ping x 512 + 64 t`) of each track whose
FX1 (halfword 27) or FX2 (halfword 28) id is TREMOLO's, seven bits a byte in
the blank page-2 slots 7, 9 and 11 (bytes 37/39/41 on FX1, 49/51/53 on FX2;
bits 14-8 of `r6+$c`, `$d`, `$e`): bits 22-16, 15-9 and 8-2. Bits 1-0 are
dropped, a step of 2^-21 cycle (0.0002 of a cycle at 1/32). EVENTS' `transport.start` (`tm_seq_start`) zeroes it at
the first tick's anchor (`0x4610757c`), as EUCLID's clock does.

Under the port (PROJECT 261220 with TREMOLO on track 2's FX1, SQR at 1/8 in
CLK, and track 1's FX2 in TRIG; 128 BPM): the published position at frame
1,000 after PLAY is 0.774 beats, at 1,200 0.927 (1,200 frames x 16 samples at
128 BPM is 0.929); the DSP's block-start phase on track 2 was `0x6d6000` =
the position x 96 (1/8's cycles in 48 beats) mod 1, exactly; on track 1 the
phase was a few frames past 0 after its step-12 trig. Rerun after the
position moved to page-2 slots 7, 9 and 11 (and slot 5 became SPH): track
2's latched position is exactly what the three bytes carry (0.927 beats at
frame 1,200), and its phase again the position x 96.

## Implementation

Per 16-sample block: the knob decode, the phase, the shape at the block's
end phase for each channel, SLEW, the depth and the edge, and a table read
for the gain; per sample the gain walks a 16th of the way to the block's
target (snapped when within 16 LSBs, so the dry returns exactly) and out =
x + x(-h). SKEW's two reciprocals (1/s, 1/(1-s)) are divided out only when
its word moves. The P table is 127 words: INC, sin^2 and the gain law (33
each), the division counts M and their tempo factors (14 each); r2 holds
its base + 63, so every table is one `lua (r2+d),r5` away. The sample loop
is nine instructions for both channels, ordered so only its last move waits
on the instruction before it.

The slot comes from r7 (TRAPS, "an FX2 id is also an FX1 id"): (r7 >> 8) -
0x61 mod 3 is 0 on FX1 and 1 on FX2, which decides whether the tempo word
(the record's word 31) is `r6+$19` or `r6+$13`, and the voice word (word 30)
`r6+$18` or `r6+$12`.

## Gates

- `verify_tremolo`: the DSP bit-identical to `tremolo_ref.py` (above), the
  trig bit at each slot's offset, CLK from a published position.
- `verify_tremolo_knobs`: the FUNC stops under Unicorn.
- `verify_tremolo_clock`: `clock.s` under Unicorn: 12,500 frames at five
  tempos through stops and the clock's 32-bit wrap, and 300 BPM through the
  window's wrap twice, the position exactly the model's; only TREMOLO's
  bytes written, in both halves of the outgoing records; the displaced
  instruction replayed and the registers kept.

## Load

531 words of P, plus the 127-word table (placed in X by the build). The
sample loop is 9 cycles a sample (`make cycles REMIX=tremolo`), but that
counts the loop alone: with the per-block work and the stalls
(`tools/build/interlock_scan.py tremolo`), an instance costs 51-62 cycles
a sample by shape at the default knobs (SINE the dearest), down from 61-75
before the 20 Dec optimization pass. Eight on one core (FX1 and FX2 of four
tracks) are about 500 of the 4,535 a core has. On the unit, LOAD METER
puts it higher: sixteen instances (eight a core, the default knobs) added
17 and 18 points, about 2.2 % of a core an instance, against VIBRATO's
4.5 %. The clock unit costs the ColdFire a scan of the eight tracks' FX ids
and three divides a frame, whether or not an instance is loaded.

## Open

- SPD's display in CLK and CTRG: the division's name rather than 0-127.
- `audition.py tremolo` builds the dump the gates use, but its WAV render
  stops: `send_probe` finds a module by its FX2 id, and CHARACTER and
  TESTGEN declare 0x17 too. Keying `send_probe` on the layout letter fixes it
  (a separate change).
