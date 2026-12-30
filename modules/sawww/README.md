# `sawww` — SAWWW

A super saw machine, one per track: **SAWWW**, a row of the track's machine list. It needs no sample.

A track chosen as SAWWW plays up to three notes of seven detuned saws each, the sound of the Roland JP-8000's Super
Saw as Adam Szabo described it (*How to Emulate the Super Saw*, KTH 2010: the six side saws' offsets, the detune
curve and the two mix curves are his). A filter follows the note; there is no envelope: the track's AMP page shapes
each note, and its FX and LFOs act on it as on any track.

Author: MaMarko (the idea, the name, the listening). **The code was written by Claude (Anthropic)**. Not affiliated
with or endorsed by Roland; no Roland code or ROM data was read or used.

## Limit: two machines in a Part

One limit covers every machine: a Part holds at most **two** machines of any kind (OCTA-303, WAVE and SAWWW
together). Choosing a third shows `MACHINE LIMIT` and the track becomes plain FLEX; a paste or an undo that would
bring a third is refused with it by HOOKS' paste guard (`sw_admit`). With CLYPS the count (`sw_nsigned`) also
covers the loads waiting for the pattern change. A project loaded with more keeps its first two signed tracks; the
Part validator unsigns the rest. The count is HOOKS's (`MC_LIMIT`, `mc_sig_table`).

The limit is the list's, shared so that every machine counts alike. SAWWW itself costs the ColdFire about 80
instructions a frame over a plain FLEX track; its voice is the DSP's (below).

Beside OCTA303 (ColdFire or with OCTA303 SEAM), WAVE CF or CX OSC it shares the machine list through HOOKS. With
OCTA303 SEAM in the same image, both DSP voices share the per-track source seam and the stock curve bank. SAWWW
cannot be in an image with MACHINES, whose ANALOG BD takes the same DSP seam.

## Using it

1. Double-tap the track key (the machine list), choose **SAWWW**, **YES**. FUNC + SRC opens the same list.
2. Sequence it like any track. The CHROMATIC keys play semitones. A new SAWWW track gets a finite AMP HOLD and
   REL, so a note ends; the stock values (HOLD INF, REL INF) hold it until STOP.
3. With AMP ATK above 0, a note trigged while the one before still sounds starts from silence: keep ATK at 0 for
   legato lines.
4. STOP ends the note. STOP STOP ends a note played while stopped.

The saws never restart: a chord's beating is different at every note.

### PLAYBACK page

| slot | name | range | what it does |
|---|---|---|---|
| A | TUNE | C1..C5 (raw 40..88) | the note, a semitone a step, shown as a note name; raw 64 = C3. An LFO moves it smoothly |
| B | DETN | 0..127 | how far the six side saws are detuned: gentle up to half, wide in the last quarter |
| C | MIX | 0..127 | the side saws' level against the centre saw's (64 steps) |
| D | CHRD | 16 chords | MONO OCT 5TH MAJ MIN SUS2 SUS4 DIM AUG MAJ7 MIN7 PWR MAJ1 MIN1 SUB OCT2: up to three notes, seven saws each |
| E | FILT | 0..127 | the filter's frequency, from the chord's lowest note. FTYP HP: in semitones, 64 = on the note, and what is below it goes. FTYP LP: 0 = on the note, 127 = five octaves above it (never past 6.5 kHz), and what is above it goes |
| F | SPRD | 0..127 | opens the sound and lifts it: the side saws go from where DETN has them to their widest, and the pitch rises to a fifth above at 127 |

### SRC SETUP page

| slot | name | range | what it does |
|---|---|---|---|
| A | GLID | 0..127 | each note slides from the one before; 0 = off, 127 = a time constant of about 1.5 s |
| B | OCT | -2..+2 | octaves |
| C | VIB | 0..127 | vibrato depth, to a semitone each way |
| D | VSPD | 0..127 | vibrato speed, to 25 Hz |
| E | PENV | -64..+63 | each note starts up to two octaves above (+) or below (-) its pitch and falls to it in about a tenth of a second |
| F | FTYP | HP, LP | the filter: high-pass or low-pass (2-pole, no resonance) |

LFO SETUP names the track's PLAYBACK destinations TUNE DETN MIX CHRD FILT SPRD.

The track is stored as FLEX with the signature `'S','W',1` in its three unused PLAYBACK bytes, and its SETUP
values in FLEX's SETUP bytes. On an image without SAWWW, or on a stock OS, it plays as a FLEX track: OCT is read as
FLEX's SLIC, and PENV as TSTR.

## How it works

Two halves.

**The ColdFire unit** (`sawww.s`) is the machine: the list row, SRC SETUP, the signature, the Part validator, the
page clone and the limit are WAVE CF's scaffold, which is OCTA303's, renamed. It takes the FLEX renderer entry
(`sw_render`). On the last call of a frame it writes a record of eight 16-bit words into the track's source slot
of the packer (`0x80001c90 + (ping & 1) * 0xa80 + 336 * track`):

| word | what |
|---|---|
| 0, 2 | the signature, `$55a7` and `$5a57` |
| 1 | bit 0: the track's first record (the DSP clears the filter); bit 1: FTYP |
| 3 | the note, MIDI number << 8 with a fraction, 0..`0x7fff` |
| 4 | DETN, widened by SPRD |
| 5, 6, 7 | MIX, CHRD, FILT |

The note is `sw_pitch`'s, once a frame (2,756 times a second), in 1/256 semitone: TUNE's word, plus SPRD (up to
a fifth), OCT, the glide (the pitch moves `1 / (1 + GLID^2 / 4)` of the way to its target each frame), PENV (an
exponential of 93 ms restarted at each START) and the vibrato (a triangle).

Under a latched track the stock FLEX renderer is not called: `sw_render` writes the header itself and silent
pairs, as WAVE CF does. The last call of a frame with a START still runs it, so that a track set back to FLEX
plays, with PTCH and RATE neutral, the positions pinned and the TSTR byte (PENV's) cleared for the call.

STOP (the transport going from running to stopped) and stock's kill mask (STOP STOP) end the note: the track is
latched but dead, no record goes, until its next START. A signature that goes without a trig (another Part, the
machine list) unlatches the track at the next frame.

**The DSP voice** (`ssaw.asm`, or `ssaw_chain.asm` beside OCTA303 SEAM; generated by `tools/supersaw/gen_ssaw.py`)
takes the per-track source seam, the hook ANALOG BD and OCTA303 SEAM use: the stock `move a,x:>$20e` before the
source (payload A `P:0x39c`, B `P:0x1a2`) becomes a `jsr`. A record with the signature is rendered into X:0 and
the stock code continues after the source (AMP, FX1, FX2); any other record returns into the stock source
untouched, or chains into OCTA303 SEAM (`oh01s + 2`) when both are in the image. Once a frame it works the
voice's numbers out of the record from its tables (the notes' phase steps, Szabo's detune curve, the gains, the
chords: 471 words, the module's ptable); each sample it steps up to 21 phase counters (the saw is the counter's
word), mixes the centre and side saws and runs a state-variable filter whose frequency follows the chord's lowest
note. The voice's state is the track's 64 words at `X:$7c00 + 2 * x:$418` (`X:$7b00 + 2 * x:$418` beside
OCTA303 SEAM).

The saws are naive (not band-limited), as the original's are: above about C5 their aliasing is audible.

`tools/supersaw/README.md` has the generator, the integer model, the bench and the tests.

## Cost

- ColdFire: about 80 instructions a frame over a plain FLEX track.
- DSP: one note 146 cycles a sample, a three-note chord 227, on the core that runs the track
  (tracks 1 to 4 on one, 5 to 8 on the other). The voice runs from the track's first START until STOP, between
  notes too: the DSP half does not see the AMP envelope close.
- DSP memory: 336 P words (337 chained beside OCTA303 SEAM), and 471 table words. The build parks the table in the
  stock curve bank DJ EQ reads, so an image with SAWWW gives up DJ EQ; the P words come from a stock effect the
  remix gives up on both choosers.

## Limits

- No sleep between notes on the DSP (above).
- MIX moves in 64 steps.
- Not with MACHINES in one image (above).
