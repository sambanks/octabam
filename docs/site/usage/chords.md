CHORDS FACTORY gives each Kit 16 saved chords, one per trig key, and each track a chord of its own. The saved chords are played from the trig keys, placed on steps and run through the arpeggiator. A track's own chord turns every note it plays into a chord.

## A track's chord

- On a MIDI track, press **FUNC + SRC** (NOTE SETUP) and **DOWN** to the **CHORD** row.
- On a WAVE, CX OSC or OCTA-303 track, press **FUNC + AMP** (AMP SETUP) and **DOWN** to the [CHORD row](machine-arp.md#chord).

![The CHORD row in MIDI NOTE SETUP](../../img/chords/chord-row.png)

| knob | values | what it does |
| --- | --- | --- |
| A SHPE | OFF, 135, 1357, 1359, 15, 125, 145, 1356, 1379, 1457 | the chord, counted in steps of the scale from the note you play |
| B STYL | ROOT, CNTR, SPRD | the notes close above the root, centred round it, or spread over two octaves |
| C BASS | OFF, -1, -2, -3 | adds the root one to three octaves down |
| D SCAL | KIT, OFF | whether the track plays in the Kit's [scale](scales.md) |
| F HARM | OFF, ON | MIDI tracks only: [notes follow the scale](scales.md#notes-follow-the-scale-harm) |

With no scale, SHPE lists 21 plain chords instead: MAJ, MIN, 7, MAJ7 and so on. The keyboard on the left shows the chord on the scale's first note.

On a MIDI track the chord applies to the keys you play in CHROMATIC mode, and live recording records its notes. Notes already on steps do not change. NOTE SETUP's other row, **TRACK**, is the stock page (CHAN, BANK, PROG, RFOL, SBNK).

## The Kit's 16 chords

The saved chords are in [EDIT KIT](kits.md#the-kits-scale-and-chords). Press **FUNC + PART** (MKI: **FUNC + MIDI**, then **FUNC + BANK**), then **RIGHT**. CHORD FACTORY opens, and **LEFT** goes back.

![CHORD FACTORY in EDIT KIT](../../img/chords/factory.png)

The row of boxes shows the 16 chords. A filled box holds a chord, and the line under a box marks the one you are editing. Press a **trig key**, or UP and DOWN, to choose one and hear it.

- **A SHPE**, **B STYL** and **C BASS** work as on a track's CHORD row.
- **D DEGR** is the step of the scale the chord stands on, I to VII. With no scale it is **ROOT**, the note.
- **E OCT** is the octave.
- **YES** fills all 16 when every box is empty: a triad on each step of the scale, then the seventh chords.
- Hold **FUNC** and press trig keys to type the notes yourself. Trig 1 is C, and pressing a key again takes its note out. SHPE shows USER. The trig keys light as a keyboard: the chord's notes green, the scale's first note yellow and its others red.
- **FUNC + YES** keeps the last chord you played on a track.

A saved chord keeps its notes when the scale changes.

Every Kit has its own 16. A Kit from an older project starts with its bank's chords.

## Playing the saved chords

Hold the track key and select **CHORDS** in the trig-mode list (**FUNC + DOWN**), on a MIDI, WAVE, CX OSC or OCTA-303 track. The trig keys then play the 16 chords, lighting green when filled and yellow while held. On a MIDI track CHORDS stays selected after a power cycle.

WAVE and the MIDI tracks play the chord at once. CX OSC and OCTA-303 play one note at a time, so they run the chord as an arpeggio, at the speed on their [ARP row](machine-arp.md#arp).

Each chord plays exactly as you built it at octave 3, the keyboard's octave at power-up. **FUNC + LEFT / RIGHT** moves all the chords up or down together.

The box on the main screen shows the octave on the left and the name of the last chord played. In GRID RECORDING, holding a trig shows that step's chord instead.

To put a chord on a step:

- **Live:** press REC + PLAY and play the trig keys.
- **GRID RECORDING**, on a MIDI or WAVE track: hold the steps' trigs and press **UP**, choose a chord with UP and DOWN (a MIDI track plays each one) and press **YES**.

On a MIDI track a chord step holds the chord's notes. On a WAVE track it is two locks, TUNE for the bass and CHRD SL1 to SL16 for the chord. On CX OSC and OCTA-303 a step keeps the bass note only.

A chord step plays as written whatever the scale is. On a MIDI track with [HARM](scales.md#notes-follow-the-scale-harm) ON, a chord is written as the keys that play it, so it then follows the scale.

## Saving

The chords are saved with the project and with each Kit.
