BLKPYRAMD is a TB-303 synthesizer voice implemented as a track machine. It runs on the DSP in 24-bit fixed point with a 2× oversampled filter at 88.2 kHz, based on Robin Schmidt's Open303 and calibrated against the TB-303 circuit and hardware recordings, and is light enough to play beside the heaviest FX setup. You can run one voice per DSP core (one on tracks T1–T4 and one on tracks T5–T8), routed ahead of the track's stock AMP, FX1, and FX2 stages.

## Access

BLKPYRAMD appears in a track's machine list after the stock machines, beside any other added machines. Double-tap the track key, or press [FUNC] + [SRC] and open MACHINE.

![SRC SETUP with BLKPYRAMD: WAVE, TUNE, SLID, GATE, VOL.](../../img/blackpyramids-303/setup.png)

## Controls

![BLKPYRAMD source controls: PTCH, CUT, RES, ENV, DEC, ACC.](../../img/blackpyramids-303/source.png)

The brackets above the knobs group CUT with RES and DEC with ACC to show which pairs shape the filter sweep together.

| Page | Knob | What it does |
|---|---|---|
| SRC | PTCH | Note pitch (C0–C6 by name, a semitone per detent); hold [FUNC] while turning to step by octaves. A higher value from a CC or an older project plays octaves down |
| SRC | CUT | Filter cutoff: 0–100 covers the full TB-303 range evenly; 101–127 extends one octave higher (to about 3.2 kHz) |
| SRC | RES | Filter resonance across the TB-303's range, scaled linearly |
| SRC | ENV | Filter envelope modulation depth across the TB-303's range |
| SRC | DEC | Filter envelope decay time (50 ms to 2 s) |
| SRC | ACC | Accent scaling for accented steps: 127 applies each lock's full accent amount (matching a real TB-303), 0 disables accents, scaled linearly |
| SETUP | WAVE | Continuous equal-loudness blend from saw (0) to square (127) |
| SETUP | TUNE | Master tuning (A4 = 400–480 Hz; 64 is 440 Hz) |
| SETUP | SLID | Slide time (0–198 ms; default 73 matches the TB-303) |
| SETUP | GATE | Note length, calculated as (GATE + 1)/128 of a step (default 74 matches the TB-303) |
| SETUP | VOL | Output level: 0 is silent, 1–64 is clean, and 65–127 drives into soft clipping up to about +7 dB (default 99 is about +5 dB) |

## Playing it

- Each trig plays a note using the current knob settings for that step. Use parameter locks on PTCH for melodies and on ACC for accents.
- Trig Count retriggers the note.
- A note lasts at least one cycle of its pitch, so short low notes never drop out.
- Slide trigs glide smoothly to the target note without retriggering the envelope. Placing trigless locks or trigless trigs immediately after a note ties it across steps.
- Consecutive accented steps stack into the characteristic rising 303 accent sweep.
- A note tied to the end of a pattern keeps holding through ties at the start of the next pattern.
- At a pattern or Part change the voice carries on, as a stock machine's sound does, until the track's own first trig in the new pattern: the last step plays and rings over the change. A BLKPYRAMD on another track of the same core in the new Part takes the voice at its own first trig. Each note plays with the GATE of its own Part.
- You can play notes live while holding the track key, the chromatic trig keys (spanning four octaves of absolute notes, with [PAGE] as the 17th key), or incoming MIDI notes. Press TRIG + YES to preview a step.
- SLOTS and SLICES modes do not apply to this machine, so their LEDs remain off.

## Notes

- Underneath, a BLKPYRAMD track is stored as a FLEX track. Stock OS opens the project with the track set to FLEX, and switching the track back to another machine restores its FLEX values.
- Like other machines, BLKPYRAMD retains its parameter values when you switch a track to another machine and back.
- You can run one BLKPYRAMD per DSP core. The machine list, TRACK PASTE and an SRC page paste refuse a second one on a core with MACHINE LIMIT, and nothing changes. A project saved with two on a core keeps the lower-numbered one; the other goes back to FLEX.
- A Part holds two added machines at most, BLKPYRAMD and the other synth machines and GRANULAR together. A third, chosen or pasted, shows MACHINE LIMIT and the track stays FLEX.
- Copying a BLKPYRAMD's SRC page copies the machine: pasted onto another track, it makes that track a BLKPYRAMD with the same knobs. A FLEX or STATIC page pasted onto a BLKPYRAMD makes it that machine with the pasted values; choosing BLKPYRAMD again brings its knobs back.
- With VARISPEED in the remix, a VARI track switched to BLKPYRAMD and back comes back on VARI with its PTCH and QUAN.
- The synth engine needs one block of about 920 words of DSP program memory, so a remix with BLKPYRAMD gives up stock effects to make room: SPRING REV and PLATE REV together are enough, and DARK REV stays. It can share a remix with other DSP effects whose memory does not overlap its own. A Part that names an effect the remix gave up plays that slot as NONE, passing audio through dry.
- BLKPYRAMD shares a machine list with OCTA-303 and WAVE, each track showing its own letter (BLKPYRAMD's is 3). It can't share a remix with ANALOG BD or SAWWW: their voices start from the same place in the DSP's code.
- When paired with SCALE QUANTIZER, a BLKPYRAMD track retains its four chromatic octaves and keyboard layout while other tracks follow the quantizer. That pairing has not yet been tested on hardware.
