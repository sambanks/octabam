# Play chords from a scale on a MIDI track

This page gives a MIDI track a scale and fills its chord slots with that
scale's chords. Then it plays them, puts them in a pattern and, last, runs
them through the arpeggiator.

The example scale is **D Phrygian Dominant** (`D` `PHRD`): D, Eb, F#, G, A,
Bb, C. It is the fifth mode of harmonic minor, the sound of flamenco and much
Middle Eastern music.

You need a remix with [SCALES](../reference/manual/midi-usb/scales.md) and
[CHORDS FACTORY](../reference/manual/midi-usb/chords.md). All three
published remixes have both.

## 1. Choose the scale

1. Press **MIDI**. The track keys now select MIDI tracks 1 to 8. Press
   **TRACK 1**.
2. Press **FUNC + SRC** to open NOTE SETUP, and press **UP** or **DOWN** to
   choose the **SCALE** row. The scale lives here: **A** (KEY) is the tonic
   and **B** (SCAL) the scale.
3. **Turn A** to **D**. KEY sets the tonic only (OFF, then C to B). The
   scale stays as it was, Major at first.
4. **Push B** in like a button. The SCALES window opens.
5. Press **DOWN** to **HARMONIC MINOR** and press **RIGHT**.
6. Press **DOWN** to **PHRYGIAN DOMINANT** and press **YES**. The window
   closes.

KEY now shows `D` and SCAL `PHRD`. A scale's short name stands on its
family's row in the window, and the scale in use has a ticked box. KEY on
ARP SETUP (**FUNC + AMP**, encoder **F**) is the same setting and shows
`D` `PHRD` too.

The scale is per MIDI track and per Part.

## 2. Send to the synth

1. Connect the Octatrack's **MIDI OUT** to the synth's MIDI IN, or use USB.
   USB MIDI sends what the DIN port sends and is on by default (BRAIN >
   SETTINGS > USB > MIDI).
2. Press **FUNC + SRC** to open NOTE SETUP. On its **TRACK** row (press
   **UP** if another row is chosen), turn **A** (CHAN) to the synth's
   channel and press **YES**. On OFF the track sends nothing.

## 3. Fill the chord slots from the scale

CHORDS FACTORY holds 16 chord slots, one per trig key. You edit them in
NOTE SETUP, on its **CHORD** row. There, **F** (DEGR) sets a slot to the
scale's chord on a degree of the scale (I to VII).

1. Open NOTE SETUP (**FUNC + SRC**) if you closed it after step 2. Press
   **DOWN** to choose the **CHORD** row, under SCALE.
2. Press **trig 1**. Turn **F** one detent: DEGR shows **I** and the slot is
   **D** (D major).
3. Press **trig 2**. Turn **F** two detents right: **II**, **Eb**.
4. Press **trig 3**. Turn **F** four detents right: **IV**, **Gm**.
5. Press **trig 4**. Turn **F** two detents left: **VII**, **Cm**.

The first detent on a slot always gives I, in either direction. Each further
detent moves one degree, and VII wraps round to I.

Hold a trig key to hear its slot. Slots 2 to 4 are voiced from the slot
before them with the fewest moving notes. Press **DOWN** to the **VOICES**
row and turn **F** (LEAD) to try the other voicings, smoothest first.

The seven chords of D Phrygian Dominant:

| I | II | III | IV | V | VI | VII |
| --- | --- | --- | --- | --- | --- | --- |
| D | Eb | F#dim | Gm | Adim | Bbaug | Cm |

### Seventh chords

DEGR gives four-note chords when the slot's TYPE has four notes. On the
CHORD row, turn **B** (TYPE) to **7** first, then **F**. On D Phrygian Dominant degree VI
has no seventh chord: turning right, F stops at V. Turn left from I to reach
VII and VI.

### Chords outside the scale

**A** (ROOT) and **B** (TYPE) set a chord's root note and kind directly, for
example D and MIN7. They are not a scale. A chord set this way can hold notes
outside the scale.

## 4. Switch the trig keys to CHORDS mode

The **trig mode** sets what the 16 trig keys do when you press them. A MIDI
track has four:

| trig mode | pressing a trig key |
| --- | --- |
| TRACKS | selects a track |
| CHROMATIC | plays one note, as a keyboard from C; the scale is lit: tonic yellow, its other notes red |
| CHORDS | plays that slot's chord |
| QUICK MUTE | mutes a track |

To switch to CHORDS mode:

1. Press **NO** to close NOTE SETUP.
2. Hold **FUNC** and press **DOWN**. The trig-mode list opens.
3. Keep **FUNC** held and press **DOWN** until **CHORDS** is marked.
4. Release **FUNC**.

Trig keys 1 to 4 now light green: those slots hold chords. Press **trig 1**
to play slot 1's chord, D. A held key lights yellow. The box on the main
screen shows the slot and the last chord played.

CHORDS mode stays chosen after a power cycle. Every other trig mode returns
as TRACKS.

## 5. Put the chords in a pattern

- **Live:** in CHORDS mode (step 4), hold **REC** and press **PLAY**, then
  play the trig keys. Each chord is recorded as one trig with its notes.
- **GRID RECORDING:** press **REC**. Hold the trig keys of the steps to fill,
  press **UP**, choose a chord with UP and DOWN (each one plays) and press
  **YES**.

The sequencer moves single notes to the nearest note of the scale. A step
that holds a chord plays as written.

To have the chords follow a later change of KEY, turn on HARM in NOTE SETUP
first ([SCALES](../reference/manual/midi-usb/scales.md#notes-follow-the-scale-harm)). The
chords then play as you chose them, and move with the scale when KEY
changes.

## 6. Save

SAVE PROJECT keeps the chords (`chords.work`) and the scale (`scales.work`)
in the project folder. A scale chosen and not saved is lost at power-off; the
track then plays Major or Minor on its tonic.

## 7. Arpeggiate the chords

The arpeggiator plays a held chord's notes one after another. It runs with
the sequencer stopped or playing.

1. Press **AMP** to open the ARP page.
2. Turn **C** (MODE) to **UP**. The arpeggiator is now on.
3. In CHORDS mode (step 4), hold **trig 1** (slot 1, D). The arpeggiator plays D, F# and A in turn and repeats
   them while you hold the key. Let go to stop.
4. Hold **trig 2**, then **trig 3**: each plays its own chord's notes.
5. Turn **D** (SPD) to change the speed, **E** (RNGE) to spread the notes
   over more octaves, and **F** (NLEN) to change each note's length.
6. Turn **C** (MODE) back to **OFF** to play the chords as chords again.

The other MODEs play the notes in other orders: down, up and down, in the
order pressed, and at random. The arpeggiator's notes stay in the scale.

## Which scales give chords

| scales | FUNC + F |
| --- | --- |
| MAJOR (Ionian to Locrian) | seven triads, seven sevenths |
| MELODIC MINOR, HARMONIC MINOR, HARMONIC MAJOR | seven triads; one degree has no seventh |
| DOUBLE HARMONIC | some degrees have no chord |
| BLUES | three sus and minor chords |
| WHOLE TONE, AUGMENTED, the two DIMINISHED | all augmented or all diminished |
| PENTATONIC, JAPANESE, CHROMATIC | none: build the chords with ROOT and TYPE |

## Nothing happens

| what you see | why |
| --- | --- |
| Turning KEY shows only Major scales | KEY sets the tonic. Turn or push B (SCAL) to choose the scale (step 1). |
| DEGR shows `--` and F does nothing | KEY is OFF (step 1), or the scale gives no chords (table above). |
| No sound from the synth | CHAN is OFF (step 2), the synth is on another channel, or the cable is in MIDI IN. |
| The trig keys select tracks | the trig mode is TRACKS (step 4). |
| The trig keys place trigs | GRID RECORDING is on. Press REC to leave it. |
