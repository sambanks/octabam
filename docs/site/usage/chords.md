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

Hold the track key and select **CHORDS** in the trig-mode list (FUNC + DOWN). CHORDS stays selected after a power cycle; the other trig modes come back in TRACKS, as on the stock OS. The trig keys then trigger the chord slots, lighting green when populated and yellow while held. The arpeggiator plays the notes of the triggered chord, and the box on the main screen displays the last chord played, its bass note, and how it was built. In GRID RECORDING, holding a trig displays that step's chord instead, so you can read it before changing it; the box is empty when the step has no chord.

To record chords into a pattern, record live (press REC + PLAY and play the trig keys), or hold trigs in GRID RECORDING and press **UP** to select a chord from the list (use UP and DOWN to audition each slot, then press **YES**). When SCALES is active, sequenced chord steps play as written regardless of the KEY setting.

All chords are saved with the project in `chords.work`.

## On a WAVE track

A WAVE track plays the slots too: turn its CHRD knob past the 32 chord shapes to
SL1–SL16, or lock CHRD on a step. The track plays that slot's notes from the bank
it plays, as written, with TUNE moving the chord (TUNE C3 plays it where it was
built). See [WAVE](wavecf.md).

The CHORDS trig mode works on OCTA-303, CX OSC and WAVE tracks too, in audio
mode. Select the track, then FUNC + DOWN and pick the third row. On other audio
tracks that row is SLOTS; on these machines it is CHORDS. The trig keys light as
on a MIDI track.

- **Hold a trig key** to hear its slot. Let go to end it. With several keys held,
  the last one pressed plays. A WAVE track plays the whole chord. OCTA-303 and
  CX OSC play one note at a time, so they play the chord's bass, unless the
  [arpeggiator](audio-arp.md) is on: then it plays the chord's notes in turn.
- **Put a chord on steps** of a WAVE track in GRID RECORDING: hold the steps'
  trig keys and press UP. Pick the chord with UP and DOWN (each one is heard) and
  press YES. The steps get a CHRD lock on that slot (SL1–SL16).

Live recording does not record a chord on these tracks. On WAVE, place it with
TRIG + UP.
