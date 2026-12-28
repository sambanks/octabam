# `microtuning` — MICROTUNING

Microtonal and psychoacoustic pitch tables for audio sample tracks (`STATIC`, `FLEX`, `PICKUP`), chosen live in **PROJ > BRAIN > SETTINGS**: **12-TET** (stock), **5-LIM JI**, **7-LIM HARM**, **PYTHAG**, **MAQAM RAST**, **MAQAM BAYT**, **BOHLEN-PRC** or **CARLOS ALP**, anchored around **ROOT** (**C**..**B**).

| TUNE | Interval law | Musical character |
|---|---|---|
| `12-TET` | $2^{s/12}$ (`100.0` cents/step) | Stock equal temperament, bit for bit |
| `5-LIM JI` | `1/1, 16/15, 9/8, 6/5, 5/4, 4/3, 45/32, 3/2, 8/5, 5/3, 9/5, 15/8, 2/1` | Pure beatless 5-limit major (`4:5:6`) and minor (`10:12:15`) triads |
| `7-LIM HARM` | `1/1, 15/14, 9/8, 7/6, 5/4, 4/3, 7/5, 3/2, 8/5, 5/3, 7/4, 15/8, 2/1` | Strict 7-limit septimal ratios (`15/14`, `7/6`, `7/5`, `7/4`) minimizing Plomp–Levelt roughness |
| `PYTHAG` | `1/1, 256/243, 9/8, 32/27, 81/64, 4/3, 729/512, 3/2, 128/81, 27/16, 16/9, 243/128, 2/1` | Chain of pure `3:2` fifths (`701.96` c) and `4:3` fourths (`498.04` c) |
| `MAQAM RAST` | `1/1, 16/15, 9/8, 6/5, 11/9, 4/3, 45/32, 3/2, 8/5, 27/16, 16/9, 11/6, 2/1` | Zalzalian neutral third `11/9` (`347.4` c) and neutral seventh `11/6` (`1049.4` c) on Ionian degrees |
| `MAQAM BAYT` | `1/1, 16/15, 12/11, 6/5, 5/4, 4/3, 45/32, 3/2, 8/5, 18/11, 16/9, 15/8, 2/1` | Zalzalian three-quarter-tone second `12/11` (`150.6` c) and Huseyni sixth `18/11` (`852.6` c) |
| `BOHLEN-PRC` | $3^{s/13}$ (`146.304` cents/step) | Non-octave odd-harmonic scale dividing the `3:1` tritave (`1901.96` c) into 13 equal steps |
| `CARLOS ALP` | $(3/2)^{s/9}$ (`77.995` cents/step) | Wendy Carlos's non-octave Alpha scale: 9 equal steps per pure `3:2` fifth |

## Using it

Open **PROJ > BRAIN > SETTINGS** and scroll to **MICROTUNING**:

- **TUNE** selects the tuning table (`12-TET` by default). Changes apply live on the next audio frame, retuning sustaining loops, parameter locks, CHROMATIC trig keys, LFO pitch modulation and crossfader scene morphs simultaneously.
- **ROOT** (`C` through `B`, default `C`) anchors the chosen tuning's intervals around that root pitch class (`PTCH = 0` is `C` on a C-tuned sample). In `12-TET`, `ROOT` is ignored and stock code runs unmodified.
- Composes directly with **SCALES** and **SCALE QUANTIZER**: selecting `IONIAN` with `MAQAM RAST` plays Rast (`1/1, 9/8, 11/9, 4/3, 3/2, 27/16, 11/6, 2/1`); selecting `AEOLIAN` with `MAQAM BAYT` plays Bayati (`1/1, 12/11, 6/5, 4/3, 3/2, 8/5, 16/9, 2/1`).
- In **BOHLEN-PRC** with `ROOT = C`, `PTCH = 0` (`TRIG 13` on the default CHROMATIC keyboard) stays at `1.0x` unison, and any 13-step span across `-12..+8` semitones (such as `TRIG 1` at `-12` st to `TRIG 14` at `+1` st on the default 16-key CHROMATIC keyboard) spans a `3:1` tritave (`3.0000x`). With other `ROOT` selections, anchoring that root (`PTCH = +r` st) to its 12-TET reference $2^{r/12}$ and stepping in `146.304`-cent Bohlen–Pierce intervals shifts the pitch at `PTCH = 0` accordingly.

## How it works

Stock `0x40004008` computes each audio track's Q26 playback increment (`0x04000000` = `1.0x`, stored at `0x80004898 + 40·t + 36`) every frame from the 16-bit `PTCH` parameter word at `0x80000510 + 48·t + 0` (`0x4000` neutral, `5` raw units per semitone, low byte carrying LFO and scene-morph fractions). Stock folds `PTCH <= 0x4000` into one `2:1` octave table at `0x400aa294` and halves the result (`asr.l %d6,%d0`), while the granular timestretcher `0x40007960` indexes a 130-entry Q14 reciprocal table at `0x400aad08` (`0x400081de` forward, `0x400089b6` reverse) so `TSTR = NORM` and `BEAT` keep loop tempo constant as pitch moves.

Because `SYNTH MACHINE` and `CX OSC` read `0x400aa294` directly with their own `2:1` octave folder, `MICROTUNING` leaves both stock ROM tables intact and detours only the three 6-byte `lea` instructions in the sample voice engine:

1. `0x400040b2` (`lea 0x400aa294,%a1` -> `jmp mt_pitch_hook`): when `TUNE` is `12-TET`, replays the `lea` and resumes at `0x400040b8`. Otherwise stores `24(%a3)`, reads the unfolded `PTCH` word (`0x0400..0x7c00`), interpolates the precomputed `(TUNE, ROOT)` 130-entry Q26 table in DRAM `.rodata` using ColdFire EMAC fractional `msac.l`/`mac.l` over the 8-bit sub-knob fraction, sets `%d6 = 0`, and resumes at `0x400040d6` before stock `RATE` scaling and `VARISPEED`'s `0x40004100` detour (on non-`VARI` tracks `vem_frame` preserves the `MICROTUNING × RATE` Q26 increment untouched; on `TSTR = VARI` tracks `PTCH` becomes `VARISPEED`'s `QUAN` ratio switch as usual).
2. `0x400081de` and `0x400089b6` (`lea 0x400aad08,%a5/%a0` -> `jsr mt_tstr_fwd` / `mt_tstr_rev`): return the matching 130-entry Q14 reciprocal table in `.rodata` (or `0x400aad08` for `12-TET`). As in stock `12-TET`, `mt_pitch_hook` interpolates fractional 16-bit `PTCH` smoothly during slow pitch LFOs and crossfader scene morphs while the overlap-add granular timestretcher (`TSTR = NORM` / `BEAT`) indexes its 130-entry Q14 grain-rate reciprocal table in rounded `0.2`-semitone steps without glitches or timing drift.
3. Shared runtime service `uint32_t mt_lookup_q26(uint32_t ptch_u16)`: exported from the DRAM unit for other ColdFire synthesis or pitch modules. Given an unfolded 16-bit `PTCH` word (`0x0400..0x7c00`, `0x4000` neutral), it returns the active Q26 frequency ratio (`0x04000000` = `1.0x`) in `%d0` — folding stock `0x400aa294` bit for bit when `TUNE` is `12-TET` and interpolating the active `(TUNE, ROOT)` Q26 table otherwise — while preserving `%d2-%d7/%a2-%a6` and `%macsr/%acc0/%accext01`.

## Limits

- **Hardware `2.0x` playback rate ceiling.** Each track's ColdFire-to-DSP voice eDMA slot is 336 bytes per 16-sample frame, capping sample playback rate at `2.0x` (`0x08000000` in Q26). In `BOHLEN-PRC` (or high `ROOT` transpositions), steps whose unclamped ratio exceeds `2.0x` (above `+8.15` st at `ROOT = C`) clamp cleanly to `2.0x`; full 13-step `3:1` tritaves play unclamped from `-12 -> +1` st (`TRIG 1 -> TRIG 14`) through `-5 -> +8` st.
- **Audio sample tracks only.** `THRU` and `NEIGHBOR` have no `PTCH` knob, MIDI tracks transmit MIDI note numbers, and `SYNTH MACHINE` / `CX OSC` run their own internal oscillator pitch curves.
- **CARD scope.** `TUNE` and `ROOT` apply card-wide across audio sample tracks.
