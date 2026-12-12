CHORDS FACTORY gives each MIDI track a bank of 16 chords per bank, one per trig key. You can build chords manually or voice them from one another to minimize voice movement. Chords can be played from the trig keys, sequenced in patterns, and routed through the arpeggiator.

## Access

On a MIDI track, press **SRC** a second time while on the MIDI NOTE page to open the CHORDS page. Chords are saved with the project.

## The atelier

Pressing **SRC** again from the MIDI NOTE page opens the CHORDS page, and pressing it once more closes the page. The screen displays the selected slot's four notes, all 16 slots, and six parameters:

- **A ROOT** and **B TYPE** choose the chord's root note and quality. When placed after a slot that already holds a chord, the new chord is automatically voiced from it using VOIX 1 (the smoothest transition).
- **C INV**, **D SPRD**, and **E OCT** set a generated chord's inversion, spread (CLS, DRP2, DRP3, OPEN, BASS, 10E, WIDE, from narrowest to widest), and octave. These fields appear blank on a voiced or manually edited chord; turning any of them rebuilds the chord from scratch.
- **F VOIX** cycles through alternative voicings relative to the preceding chord, ordered from smoothest onward.

Hold a **trig key** to select its slot and audition the chord. Hold **FUNC** to turn the trig keys into a keyboard starting at the slot's octave (trig 1 = C), where pressing a key adds or removes that note. The trig LEDs light green for notes in the chord; when SCALES is active, they also show the track's scale (tonic in yellow, other scale degrees in red). While holding **FUNC**, knobs A–D shift individual voices by a semitone, E toggles whether the bass stays locked to the root, and F steps through the scale's chords (when SCALES is active).

## Playing the chords

Hold the track key and select **CHORDS** in the trig-mode list (FUNC + DOWN). CHORDS stays selected after a power cycle; the other trig modes come back in TRACKS, as on the stock OS. The trig keys then trigger the chord slots, lighting green when populated and yellow while held. The arpeggiator plays the notes of the triggered chord.

Each chord plays exactly as you built it at octave 3, the keyboard's octave at power-up. **FUNC + LEFT / RIGHT** changes the octave, as in CHROMATIC mode, and moves the whole progression up or down together, keeping the spacing between its chords.

The box on the main screen shows the octave on the left, as in CHROMATIC mode, and the name of the last chord played. In GRID RECORDING, holding a trig displays that step's chord instead, so you can read it before changing it; no name shows when the step has no chord.

To record chords into a pattern, record live (press REC + PLAY and play the trig keys), or hold trigs in GRID RECORDING and press **UP** to select a chord from the list (use UP and DOWN to audition each slot, then press **YES**). When SCALES is active, sequenced chord steps play as written regardless of the KEY setting.

All chords are saved with the project in `chords.work`.

## On a WAVE track

With the [WAVE](wavecf.md) machine in the remix, CHORDS also plays on WAVE tracks, on WAVE's four voices.

- Choose **CHORDS** in the trig-mode list (FUNC + DOWN) on a WAVE track: it takes the place of SLOTS there. The trig keys, LEDs, box, octave (FUNC + LEFT / RIGHT) and GRID RECORDING's chord list work as on a MIDI track. A chord plays as built at octave 3; WAVE's keyboard octave goes from -4 to +4 when Scale Quantizer is in the remix, and only 0 or 1 without it.
- A chord on a step is two parameter locks: **TUNE**, the chord's bass, and **CHRD**, the slot (**SL1** to **SL16**). Placing a chord with UP in GRID RECORDING and recording live (REC + PLAY) both write them. You can also turn CHRD to an SL value on a step by hand: the slot's chord then plays from the step's TUNE.
- Press **SRC** again on WAVE's SRC page to open the CHORDS page. The chord you build is heard through WAVE. The bank of chords is the same as on the MIDI tracks.
- A step refers to its slot: change the slot later and the steps that use it change too.
