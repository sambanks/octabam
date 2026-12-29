CHORDS FACTORY gives each MIDI track a bank of 16 chords per bank, one per trig key. You can build chords manually or voice them from one another to minimize voice movement. Chords can be played from the trig keys, sequenced in patterns, and routed through the arpeggiator.

## Access

On a MIDI track, open **MIDI NOTE SETUP** (**FUNC + SRC**). Chords are saved with the project.

## Editing chords in NOTE SETUP

NOTE SETUP works like LFO SETUP. The list on the left has four rows, and **UP** and **DOWN** choose one. The six knobs edit the row you chose.

![MIDI NOTE SETUP with its four rows](../../img/chords/note-setup.png)

- **TRACK** is the track's own setup (CHAN, BANK, PROG, RFOL, SBNK), as on the stock OS. Turn a knob, then press **YES** or the knob to apply it.
- **SCALE** is the track's scale with [SCALES](scales.md#a-midi-tracks-own-scale): KEY, SCAL and HARM. They apply as you turn.
- **CHORD n** edits the chosen slot as you turn. No YES is needed.
- **VOICES** edits the slot's individual voices as you turn.

Under the rows, the screen shows the slot's chord, its notes and all 16 slots. A filled slot holds a chord, and the line under a slot marks the one you are editing. NOTE SETUP opens on the row you used last.

![The CHORD row](../../img/chords/chord-row.png)

The **CHORD** row:

- **A ROOT** and **B TYPE** choose the chord's root note and quality. When placed after a slot that already holds a chord, the new chord is automatically voiced from it with the smoothest voice leading.
- **C INV**, **D SPRD**, and **E OCT** set a generated chord's inversion, spread (CLS, DRP2, DRP3, OPEN, BASS, 10E, WIDE, from narrowest to widest), and octave. These fields appear blank on a voiced or manually edited chord; turning any of them rebuilds the chord from scratch.
- **F DEGR** steps through the scale's chords, one degree at a time, when SCALES is active and the track has a KEY.

![The VOICES row](../../img/chords/voices-row.png)

The **VOICES** row:

- **A–D VX1–VX4** move one voice by a semitone.
- **E BASS** chooses whether the bass stays on the root (ROOT) or moves freely (FREE).
- **F LEAD** cycles through alternative voicings from the slot before, ordered from smoothest onward.

On the CHORD and VOICES rows, hold a **trig key** to choose its slot and hear the chord. Hold **FUNC** to turn the trig keys into a keyboard starting at the slot's octave (trig 1 = C), where pressing a key adds or removes that note. The trig LEDs light green for notes in the chord; when SCALES is active, they also show the track's scale (tonic in yellow, other scale degrees in red). On the TRACK row the trig keys work as on the stock OS.

**SRC** pressed again on the MIDI NOTE page does nothing, as on the stock OS.

## Playing the chords

Hold the track key and select **CHORDS** in the trig-mode list (FUNC + DOWN). CHORDS stays selected after a power cycle; the other trig modes come back in TRACKS, as on the stock OS. The trig keys then trigger the chord slots, lighting green when populated and yellow while held. The arpeggiator plays the notes of the triggered chord.

Each chord plays exactly as you built it at octave 3, the keyboard's octave at power-up. **FUNC + LEFT / RIGHT** changes the octave, as in CHROMATIC mode, and moves the whole progression up or down together, keeping the spacing between its chords.

The box on the main screen shows the octave on the left, as in CHROMATIC mode, and the name of the last chord played. In GRID RECORDING, holding a trig displays that step's chord instead, so you can read it before changing it; no name shows when the step has no chord.

To record chords into a pattern, record live (press REC + PLAY and play the trig keys), or hold trigs in GRID RECORDING and press **UP** to select a chord from the list (use UP and DOWN to audition each slot, then press **YES**). When SCALES is active, sequenced chord steps play as written regardless of the KEY setting. On a track with [HARM](scales.md#notes-follow-the-scale-harm) ON, a chord is written as the keys that play it, so it plays as you chose it and then follows the track's KEY.

## Playing on a WAVE track

On a [WAVE](wavecf.md) track, CHORDS takes the place of the SLOTS trig mode
(FUNC + DOWN). The trig keys play the bank's chords through WAVE, each exactly
as built at the keyboard's octave at power-up; **FUNC + LEFT / RIGHT** moves
them by octaves. Pressing **SRC** again on WAVE's SRC page opens the CHORDS
page, and the chords you audition there sound through WAVE. The page has the
CHORD row's six knobs; hold **FUNC** for the VOICES row's VX1–VX4 and BASS,
and for DEGR on F. Its F without FUNC is LEAD.

A chord step on a WAVE track is two locks: TUNE, the bass, and CHRD SL1 to
SL16, the slot. Live recording and the GRID RECORDING chooser write both.

All chords are saved with the project in `chords.work`.
