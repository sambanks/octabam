# The level law: why 127 is not unity

OS 1.40C. A level parameter of 127 does not give unity gain: the raw
0..127 integer is handed to the DSP unscaled, squared there, and evaluated
against an implicit denominator of 128 — `gain = (L/128)²`, which at 127
is `(127/128)² = 0.98443603515625` = **-0.1362 dB**. Every level stage a
signal passes through costs another one. This is what "127" means, not a
calibration constant or a table.

Read out of the binary and off hardware by Bryan T. Nothing
below has been run under the port.

## 1. What was measured

T1 playing a steady tone, T1 MAIN = 127, T1 CUE = 127, MAIN OUT = 127; MAIN
fed T2's record buffer, CUE fed T3's, T1 fed T4's directly (no level
stage — the unity reference). 24-bit WAV, bit-exact, no converters:

| path | coefficient | dB | level stages |
|---|---|---|---|
| direct track tap | 1.0 | 0 | 0 |
| CUE | 0.984436035 (32258/32768) | -0.1362 | 1 |
| MAIN | 0.968964 (31751/32768) | -0.2738 | 2 |

MAIN carries two stages (T1's MAIN level, then MAIN OUT); CUE carries one.
Both buses are pure scalars: `out[n] = round(in[n]·k) + c` reproduces the
captures to 1-2 LSB with no filtering or drift, and every `k` is an exact
multiple of 256 in 24-bit terms.

Sweeping CUE confirms the square law against `(L/128)²`, exact at 96 and
127 (2 LSB of a 15-bit scale high at 32 and 64 — open, section 3).

## 2. The code path

**ColdFire: the raw integer crosses untouched .** The per-frame
dispatcher at `0x4000d2a0` reads two bytes (`0x8000005e`, `0x8000005f`),
sign-extends and stores them into the per-track DSP record at `X:0x080`
words `0x32`/`0x33` — `0x4000d2c6`-`0x4000d2da`. No scaling. The encoder
handlers at `0x40066b64`/`0x40066ba8` clamp 0..127 and mirror to
`0x100b14be`/`0x100b14bf` for persistence. Which byte is MAIN and which is
CUE is unresolved.

**DSP: shift and square .** In the summing mixdown (`P:0x292`-`0x3a0`,
module record at `P:0x2bf`), immediately before the coefficient loop
(`P:0x2f4`-`0x2fb`): each of `x:(r0+$32)` and `x:(r0+$33)` is shifted left
16 (`L/128` as a fraction) and squared against itself (`mpy x0,x0`), giving
`x1`/`y1` — one coefficient per bus, applied by the 16-sample loop at
`P:0x2ff`-`0x30a` to two separate stereo destinations. `mpy` in
fractional mode yields `2(L/128)²` in the accumulator; a scale-down
transfer to `x1` would give exactly `(L/128)²` as measured, but the status
register bits were not checked, so this is the leading explanation rather
than an established one.

## 3. Open

- Which of `0x8000005e`/`0x8000005f` is MAIN and which is CUE.
- Whether these two bytes are the MAIN/CUE levels at all: the project
  parse (`0x40087ae0..0x40087b64`, read from the image) stores
  `METRONOME_CUE_VOLUME` at `0x8000005e` and `METRONOME_MAIN_VOLUME` at
  `0x8000005f` (mirrors `0x100b14be/bf`), and `MAIN_LEVEL` / `CUE_LEVEL`
  at `0x80000035` / `0x80000036` (`0x40087348`, `0x4008738c`; mirrors
  `0x100b1495/96`). The dispatcher copy (`0x4000d2c6..0x4000d2da`) and the
  DSP squaring below are as read; which bytes the encoder handlers
  `0x40066b64`/`0x40066ba8` serve (the LEVEL knobs or the METRONOME menu)
  decides it. Under the port neither pair poked after a load changes the
  main output (`tools/emu/README.md`, the voice-silence entry).
- The +1/32 excess at CUE 32 and 64 (absent at 96, 127): candidates are the
  loop's other term (`seed + x1·y0`, `y0` from `Y:0x280`, neither read) or
  sweep-direction state (a first capture at 127 landed low, later ones
  exact) — untested.
- MAIN measures 3 counts under two stacked CUE stages (31751 vs 31754),
  plausibly the same cause.
- The pan table at `X:0x6c00` (128-entry quarter sine, read forwards and
  backwards with a one-index offset for constant-power pan — not level)
  is asymmetric at centre by -0.1079 dB; unrelated to the level law, not
  confirmed by measurement.

## 4. Consequences

The control is far more aggressive at the bottom of its range than a
linear reading suggests: 64 is a quarter amplitude, not a half. For
feedback/sound-on-sound work, a loop closed through one level stage at 127
decays by 0.1362 dB per pass — if a loop is growing, the gain above unity
is elsewhere in the chain. `tools/harness/mixer.py`'s per-track LEVEL
(`tools/harness/README.md`) is the same `(L/128)²` law measured under the
port; this note is the first measurement of MAIN/CUE, which that harness
does not model.

## 5. No gain table

All four measured coefficients, and the underlying linear values `T[64] =
16392`/`T[32] = 8200`, were searched for across the whole image (six
encodings, five strides) and directly in the DSP data blocks at `X:0x438`,
`X:0x1cd9`, `X:0x4840`, `X:0x6c00`. Nothing. The coefficient is computed.

## 5a. NEIGHBOR chains at the mixer

Once a frame the frame builder `0x40004db8` (from the frame interrupt,
`0x4000d0de`) writes one record per track into the mixer page core 0 mixes
from (`[0x80003c10]`, one of four 0x80-byte pages at `0x80005460`;
[STEM_REC.md](STEM_REC.md) section 18.1): four halfwords, cue send, MAIN,
XLV and split.

- **MAIN** is the smoothed LEVEL (`0x80000c60 + 4t`, from the LEVEL byte
  `0x80000c50 + 2t`), zeroed by the track's mute bit and, while any track
  is soloed, by not being soloed (`MUTE_STATE` `0x80000008`: bits 0-7
  solo, 8-15 mute, 16-23 cue). The smoothing moves 1/16 of the way a
  frame and settles at `0x003f` for LEVEL 0, not 0: about 51 dB under
  LEVEL 127, where a mute is silence.
- **Cue send** is the smoothed cue word (`0x80000c62 + 4t`) when the
  track's cue bit is set, else 0. With the SOLO flag `0x80000037` set the
  builder takes its other branch (`0x40004dd4`), where the cue word follows
  the solo and mute rule as MAIN does, and the cue bit is not read.
- **XLV** is the crossfader's scene level, `0x80000c80 + 2t`.
- **Split** is `0x8000485a + 8t`.

The builder's last loop (`0x40004e22`-`0x40004ed6`) reads the machine types
of this half (`0x80000eb4 + [0x800000e0] × 8 + t`) for T2-T4 and T6-T8 and,
for each NEIGHBOR (type 3), zeroes the MAIN halfword of the track to its
left. Nothing else of that track's record changes: its cue send stays. So
on stock a chain is heard only from its last track, under that track's own
record, and the source's MAIN never reaches the mix.

These gains are applied by core 0's mixdown, after both cores' effects. The
read-back a NEIGHBOR takes as its input (`0x80003190`, section 9.2 of
STEM_REC.md) is post-FX and before them, so moving or zeroing a record
changes what is heard of a track, not what its NEIGHBOR receives.

## 6. Reference

| thing | address |
|---|---|
| level bytes (MAIN/CUE, one per stage) | `0x8000005e`, `0x8000005f` |
| SRAM mirrors | `0x100b14be`, `0x100b14bf` |
| encoder handlers writing them | `0x40066b64`, `0x40066ba8` |
| dispatcher copying them into the DSP record | `0x4000d2c6`-`0x4000d2da` |
| DSP record words they land in | `X:0x080` record, `0x32`/`0x33` |
| the squaring | DSP `P:0x2f4`-`0x2fb` |
| coefficient loop consuming `x1`/`y1` | DSP `P:0x2ff`-`0x30a` |
| summing mixdown function | DSP `P:0x292`-`0x3a0` |
| constant-power pan table | DSP `X:0x6c00` (and `X:0x6d02`, reversed) |

## 7. Provenance: what was checked

Hardware capture (24-bit WAV, no converters in the path) plus a static
read of our image, both his. Re-read and matching his objdump: the
dispatcher site (`0x4000d2c6`-`0x4000d2da`, the raw byte into the
per-track DSP record at `X:0x080`+`0x32`/`0x33`), the encoder handlers
(`0x40066b64`/`ba8`) and their SRAM mirrors, the squaring
(`P:0x2f4`-`0x2fb`), and the coefficient loop (`P:0x2ff`-`0x30a`). Not
re-derived here: the hardware captures themselves (his capture setup, not re-run).
This is the same `(L/128)²` law `tools/harness/mixer.py` measured under
the port for per-track LEVEL (`tools/harness/README.md`); his note is the
first measurement of MAIN/CUE, which that harness explicitly does not
model.
