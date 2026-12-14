# `wavecf` — WAVE (ColdFire)

A 4-voice wavetable voice that runs on the Octatrack MKI's ColdFire, one per track, as a machine of its
own: **WAVE**, a row of the track's machine list. It needs no sample. The voice is a fixed-point reduction of
[CHOMPI WAVE](https://github.com/CHOMPI-Club/CHOMPI)'s: the wavetable oscillator and the attack / release
envelope. The filter, the LFOs and the 33-frame table are not carried over; the Octatrack has its own FILTER effect,
SPECTRUM and its LFOs.

Author: sambanks. **The code was written by Claude (Anthropic)**. Not affiliated with or endorsed by CHOMPI
Club or Chase Bliss; CHOMPI is CHOMPI Club's trademark (their `TRADEMARKS.md`), used here only to say where
the code comes from. A DSP effect with the same voice, played by a sine carrier on FX2 (`wave`, on the unit as image 93), was removed
on 7 Nov 2026 in favour of this machine (`git show 755a02ac:modules/wave/README.md`).

Markers as in `CHIP.md`: ✅ measured, 🟡 inferred.

## Limit: two machines in a Part

One limit covers every machine: a Part holds at most **two** machines of any kind (OCTA-303 and WAVE together).
Choosing a third shows `MACHINE LIMIT` and the track becomes plain FLEX; a paste or an undo that
would bring a third is refused with it by HOOKS' paste guard (`wc_admit`). With CLYPS, the count (`wc_nsigned`) also covers the loads waiting for the pattern change: a choice or a paste is refused when the Part now, or the Part once those loads land, would go past the limit. A load waiting for the chosen track itself replaces the choice when it lands, so there the Part now alone decides. CLYPS answers through a weak entry, `cl_mc_after` (a0 = Part', d0 = a track → −1 when no waiting load writes the track, 0 when one does and the track will not be a machine, else the signature it lands with: three bytes, then 0); without it the count is the Part now. A Part loaded with more has its first
two signed tracks kept and the rest unsigned by the Part validator. The count is HOOKS's (`MC_LIMIT`,
`mc_sig_table`: every present machine's three signature bytes). ANALOG BD and CX OSC are counted by it, but their
own choose-a-machine code is a submodule's and does not enforce it.

Beside MACHINES, WAVE is one of its clients and the limit is MACHINES' `limit` for WAVE: two WAVE tracks in a
Part, whatever DRUMMER and ANALOG BD hold (they have none). A third choice shows `MACHINE LIMIT` and the track
stays FLEX; a Part loaded with more keeps its first two. HOOKS' paste guard still asks `wc_admit` before a paste
or an undo.

## Beside MACHINES

When MACHINES is in the remix, WAVE is its client (`CLIENTS` in `modules/machines/manifest.py`): MACHINES holds
the machine list, SRC SETUP, the Part validator and the page, so WAVE shares one list with DRUMMER and ANALOG BD.
WAVE then keeps only its engine's sites (the CHROMATIC keys and the START's command byte), and answers MACHINES
through `wc_mc_page` (its PLAYBACK page), `wc_mc_defaults` and `wc_mc_sign`: a first signing gives the track's
AMP page ATK 0, HOLD 40, REL 56 and copies its knobs into the live lane. Its row is MACHINES' (`wc_mc_row`).
Without MACHINES, WAVE keeps its own scaffold, alone or on HOOKS' chain beside OCTA303 and CX OSC.

## Using it

1. Double-tap the track key (the machine list), choose **WAVE**, **YES**. FUNC + SRC opens the same list.
2. Sequence it like any track. The CHROMATIC keys play semitones from TUNE: TRIG 13 plays TUNE's note, and the octave
   (FUNC + LEFT / RIGHT) adds 12; beside SCALE QUANTIZER, on a track it takes for a synth, the octave is its -4..+4.
   Notes stay within TUNE's range, C1..C5. The track's AMP page (ATK, HOLD, REL) shapes the
   notes, and WAVE applies it itself: the DSP's own AMP envelope restarts from zero at every START, which with any
   attack but 0 drops the level to silence and fades back in on a tone that is still sounding (measured under the port:
   the output fell to 0 within one sample at each START; heard on the unit as a click on every note). So, as
   SYNTH MACHINE does, the DSP is left at ATK 0 / HOLD INF / REL INF, where its restart is invisible, and the engine
   runs the AMP page's values with the DSP's measured laws (Tim Hastie, `modules/cxosc/poly.s`): ATK a linear ramp to
   full in 3.85 ms x 2^(ATK / 8.53) with a floor of 16 frames (5.8 ms); HOLD a timer from the START in 1/128 steps
   (frames a step timed from the sequencer); REL exponential, tau 0.295 ms x 2^(REL / 8.53) floored at 1 ms, 127 =
   INF. A START on a sounding track continues from its level. A finished note stops the engine's voices, and so does STOP (the transport word `0x800065b8` going from 1 to anything else: `wcf_kill`). STOP STOP ends a note played with the transport stopped: `wc_amp` calls `wcf_kill` while the track's bit is set in stock's kill mask `0x8000184b`, which stop-and-rewind (`0x400a10fc`) sets for all eight tracks and a trig of the track clears. A track newly
   chosen as WAVE gets AMP ATK 0, HOLD 40, REL 56: the stock page (HOLD INF, REL INF) holds a note forever
   (measured on the unit, 7 Nov 2026: with REL left at full the tones never stopped).
3. Notes follow SCALE QUANTIZER's scale when one is set: each chord note moves to the nearest degree, ties down
   (a MAJ shape in a minor scale comes out MIN), as SYNTH MACHINE and CX OSC do through the quantizer's pinned
   accessor. Without the quantizer in the image, or with SCALE OFF, notes play as they are.

### PLAYBACK page

| slot | name | range | what it does |
|---|---|---|---|
| 0 | TUNE | C1..C5 (raw 40..88) | semitones, shown as note names; raw 64 = C3 |
| 1 | FRAM | 0..127 | position in the table: sine, triangle, saw, square, pulses 1/4, 1/8, 1/16, 1/32; morphs between neighbours |
| 2 | CHRD | 0..31 (0..47 with CHORDS FACTORY) | one of 32 chord shapes (UNI OCT PWR MAJ MIN SUS2 SUS4 DIM AUG MAJ7 MIN7 DOM7 DIM7 M7B5 MAJ6 MIN6 ADD9 MADD9 ADD11 QRT 5TH OPEN SPRD LYD DOR MIX PNT PNTM 6/9 M9 M6/9 STCK); beside CHORDS FACTORY, SL1..SL16: its bank's slots (*Chords* below) |
| 3 | VOIC | 1..4 | how many notes of the chord sound; in POLY, the size of the voice pool |
| 4 | SPRD | 0..127 | voicing spread: 0 close; each 32 steps lifts the next upper note of the chord an octave (the 2nd, then the 3rd, then the 4th); chord mode only |
| 5 | GLID | 0..127 | pitch glide: 0 is about 3 ms (it removes the click of a pitch step), up to a time constant of about 0.23 s |

A new WAVE track starts at TUNE C3, FRAM 0, CHRD MAJ, VOIC 3, SPRD 0, GLID 0 (a chord). The engine's own attack
(1.5 ms) and release (13 ms) are fixed: its voices run from the first START and the AMP page does the shaping. CHRD and VOIC are lockable per step
like any PLAYBACK parameter.

### SETUP page (WAVE's own, from CHOMPI WAVE's controls)

| slot | name | range | CHOMPI control | what it does |
|---|---|---|---|---|
| 6 | VIBR | 0..127 | pitch LFO depth | vibrato, up to +-2 semitones, a triangle LFO |
| 7 | VRAT | 0..127 | pitch LFO rate | 0.14 Hz .. 65 Hz, CHOMPI's rate law |
| 8 | OCT | -1, 0, +1 | octave offset | read at each START |
| 9 | DETN | 0..127 | | detune spread between the voices, centred (four voices: -26, -9, +8, +25 cents at 127; one voice: none), read at each START |
| 10 | COMP | 0..127 | final comp | 0 off; above it a drive into a cubic soft clip with makeup (its saturation half: CHOMPI's compressor half is not ported) |
| 11 | MODE | CHORD, POLY | | CHORD: a trig plays the chord and replaces the last one. POLY: each trig takes the next of the VOIC voices, one note (CHRD ignored); older notes keep sounding until the track's AMP closes them |

Defaults VIBR 0, VRAT 40, OCT 0, DETN 0, COMP 0, MODE CHORD. COMP and the others sit in the bytes where FLEX keeps
LOOP SLIC LEN RATE TSTR TSNS (OCTA-303 does the same with FINE SLID DRIV); the Part validator's clamp is undone for
a signed track. 🟡 COMP is in FLEX's TSTR byte: values 1..3 are stock time-stretch modes and 4 is VARISPEED's on a
track that has one; OCTA-303's DRIV is in the same place and has not been seen to matter.

CHOMPI's global pitch is not carried over as a fine tune (the OCTATRACK's LFO moves TUNE by fractions of a semitone). CHOMPI controls not carried over: the filter (cutoff, resonance, filter LFO), gain and pan (the AMP page's VOL and
BAL), the delay / reverb macro (DELAY and the reverbs), table select (one generated table).

## Chords

Beside CHORDS FACTORY (`HAVE_CHORDS`; without it WAVE is byte-identical), WAVE plays its chords:

- CHRD 32..47 shows SL1..SL16 (`wc_fmt_chrd`) and plays slot 1..16 of CHORDS' bank on TUNE as its bass.
- At each START, `wc_start` asks CHORDS' `ch_wave_chord(track, chrd, iv, &p)` for the chord: its notes
  as intervals above the bass, how many (0: WAVE's own chord), and for a chord key of CHORDS' trig mode
  the pitch itself (the chord as built at the keys' octave). `wcf_note_iv` (`wcf_iv.c`) plays them on the
  first n voices, without the scale snap or SPRD: CHORDS' chords play as built.
- `wcf_chords_api` tells CHORDS this WAVE plays its chords; CHORDS serves WAVE tracks (its trig mode,
  page and chooser) only when it is defined.
- `generate.py` builds `wcf_iv.c` into a block of its own under `.if HAVE_CHORDS`, its local labels renamed.

## How it works

- **Audio.** The FLEX entry of the renderer kind table (`0x400d6438`) points at `wc_render`. On a WAVE track it
  writes the header the stock renderer would (the count, the start, rate 1.0, the ring word) and the engine's
  samples into it, without calling the stock renderer, as OCTA303 does (`modules/octa303/octa303.s` has the
  call's contract). The last call of a frame with a START still runs the stock renderer, neutralised, so a track
  set back to FLEX plays. Every other track is stock.
- **The engine** (`engine.c`): 4 voices, 1,024-sample frames, linear interpolation in the frame and between
  two neighbouring frames, an attack / release one-pole per voice. Q27 samples, the EMAC's fractional multiply.
  The engine renders a voice at a time over the call's samples (at most 16), and works out at control rate what does
  not need audio rate: the frame position holds for a call, at the point its per-sample slew reaches by the call's
  end, and a voice's envelope is stepped through the call and played as a linear ramp of gain x envelope. On a
  position that sits on a frame (FRAM 0 and 127) only that frame is read. The two sample loops are hand-written
  ColdFire (`run1`, `run2`), with a C twin for the host build; `test_wavecf.py` holds the model, the host build and
  the ColdFire build to the same samples. Against the per-sample engine this cuts its instructions by about 40 % to
  55 %.
- **The note layer** (`wcf.c`): pitch from a 2^(k/384) table (1/32 semitone) with interpolation, the chord shapes,
  the knob laws. `tables.py` generates `tables.s` (the frames) and `wcf_data.c`.
- **The machine row** is the scaffold of `octa303`, copied (`wavecf.s`; signature `'W','V',1` in the Part,
  `Part + 0x3c + 30·track`). Beside OCTA303 the shared sites go through HOOKS (`machine_rows`, `chrom_pitch`).
- `generate.py` compiles the C into the block of `wavecf.s` between its GENERATED ENGINE markers;
  `--check` refuses a stale one.

## Open

- Not flashed. The load with two machines playing, and with a stream open, is not measured.
- No LFO-destination names and no UP / DOWN octave. A note's own hold is the AMP page's: the engine's voices are not gated
  by it.
- **A silent track costs almost nothing.** Once the track's AMP level has closed and nothing will open it before a
  START (`wcf_silent`), the track goes silent (`S_DORM`): its calls write the header, silent pairs and the DSP's held
  AMP before the register frame, and a live stock voice under it is stopped. The next START wakes it, and the step
  clock that times HOLD takes its first step change as a first (`wcf_wake`).
- Clicks on key presses and on SRC, reported on the unit with the first build (W1): not explained. With W1 the SETUP
  page was FLEX's (TSTR AUTO) and AMP held forever.

## Credits and sources

- **CHOMPI Club**, CHOMPI WAVE (https://github.com/CHOMPI-Club/CHOMPI, `a73d732`, MIT, Copyright (c) 2026 CHOMPI
  Club): the oscillator and envelope this reduces. The notice is `LICENSE-CHOMPI`.
- **MaMarko**, `octa303`: the machine scaffold copied here.
- **repeat98**, `analog-bassdrum`: the machine-list seams that scaffold uses.
- **Tim Hastie**, SYNTH MACHINE 2.9 (https://github.com/timhastie/octatrick-modules, MIT): the FLEX renderer
  integration.
