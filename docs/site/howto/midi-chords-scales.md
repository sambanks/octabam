# Play chords from a scale on a MIDI track

This page gives a Kit a scale and fills its 16 chords from that scale. Then it plays them, puts them in a pattern and, last, runs
them through the arpeggiator.

The example scale is **D Phrygian Dominant** (`D` `PHRD`): D, Eb, F#, G, A,
Bb, C. It is the fifth mode of harmonic minor, the sound of flamenco and much
Middle Eastern music.

You need a remix with [SCALES](../reference/manual/midi-usb/scales.md) and
[CHORDS FACTORY](../reference/manual/midi-usb/chords.md). All three
published remixes have both.

## 1. Choose the scale

1. Press **FUNC + PART** (MKI: **FUNC + MIDI**, then **FUNC + BANK**). EDIT
   KIT opens, with the scale of the Kit you are on at the right.
2. **Turn A** (KEY) to **D**.
3. **Push B** (SCAL) in like a button. The scale window opens.
4. Press **DOWN** to **HARMONIC MINOR** and press **RIGHT**.
5. Press **DOWN** to **PHRYGIAN DOMINANT** and press **YES**. The window
   closes.

KEY now shows `D` and SCAL `PHRD`. All the Kit's tracks share the scale.

## 2. Send to the synth

1. Connect the Octatrack's **MIDI OUT** to the synth's MIDI IN, or use USB.
   USB MIDI sends what the DIN port sends and is on by default (BRAIN >
   SETTINGS > USB > MIDI).
2. Press **FUNC + SRC** to open NOTE SETUP. On its **TRACK** row (press
   **UP** if another row is chosen), turn **A** (CHAN) to the synth's
   channel and press **YES**. On OFF the track sends nothing.

## 3. Fill the chords from the scale

A Kit has 16 saved chords, one per trig key. They are in EDIT KIT too.

1. In EDIT KIT (**FUNC + PART**), press **RIGHT**. CHORD FACTORY opens, with a box for each
   chord.
2. Press **YES**. With every box empty, it fills all 16: a triad on each step
   of the scale, the first again an octave up, then their seventh chords.
3. Press a **trig key** to choose a chord and hear it. The knobs change it:
   **D** (DEGR) moves it to another step of the scale, **A** (SHPE) changes
   its shape, **B** (STYL) and **C** (BASS) its voicing, **E** its octave.
4. Press **NO** to close it.

The seven triads of D Phrygian Dominant:

| I | II | III | IV | V | VI | VII |
| --- | --- | --- | --- | --- | --- | --- |
| D | Eb | F#dim | Gm | Adim | Bbaug | Cm |

### What STYL does

The same C major triad, C, E and G, in each style:

| STYL | the notes, low to high | |
| --- | --- | --- |
| ROOT | C3 E3 G3 | the root at the bottom, the rest close above it |
| CNTR | G2 C3 E3 | the notes gathered round the root, so chords move less from one to the next |
| SPRD | C3 G3 E4 | every other note an octave up, for a wide, open sound |

### Build a chord by hand

A chord can have any notes, in the scale or not. In CHORD FACTORY, hold
**FUNC** and press trig keys. While FUNC is held, the 16 trig keys are a piano from C to D#:

| trig | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| note | C | C# | D | D# | E | F | F# | G | G# | A | A# | B | C | C# | D | D# |

For example, Csus4 (C, F, G):

1. Press the trig key of the chord you want to change, and let go.
2. Hold **FUNC**. The notes already in the chord light green. Press each green
   key to take its note out.
3. Still holding FUNC, press **trig 1** (C), **trig 6** (F) and **trig 8**
   (G). Each press plays the chord so far.
4. Let go of FUNC. The trig keys choose chords again.

A chord holds up to four notes. **E** (OCT) moves it up or down. SHPE reads
**USER** when the notes match none of its shapes, and turning SHPE puts one of
them in place of your notes.

## 4. Switch the trig keys to CHORDS mode

The **trig mode** sets what the 16 trig keys do when you press them. A MIDI
track has four:

| trig mode | pressing a trig key |
| --- | --- |
| TRACKS | selects a track |
| CHROMATIC | plays one note, as a keyboard from C; the scale is lit: tonic yellow, its other notes red |
| CHORDS | plays that key's saved chord |
| QUICK MUTE | mutes a track |

To switch to CHORDS mode:

1. Press **MIDI** and **TRACK 1**.
2. Hold **FUNC** and press **DOWN**. The trig-mode list opens.
3. Keep **FUNC** held and press **DOWN** until **CHORDS** is marked.
4. Release **FUNC**.

The 16 trig keys now light green: they all hold chords. Press **trig 1**
to play its chord, D. A held key lights yellow. The box on the main
screen shows the octave and the last chord played.

CHORDS mode stays chosen after a power cycle. Every other trig mode returns
as TRACKS.

## 5. Put the chords in a pattern

- **Live:** in CHORDS mode (step 4), hold **REC** and press **PLAY**, then
  play the trig keys. Each chord is recorded as one trig with its notes.
- **GRID RECORDING:** press **REC**. Hold the trig keys of the steps to fill,
  press **UP**, choose a chord with UP and DOWN (each one plays) and press
  **YES**.

A step that holds a chord plays as written.

To have the chords follow a later change of scale, turn on HARM in NOTE SETUP
(**FUNC + SRC**, CHORD row, **F**) first ([SCALES](../reference/manual/midi-usb/scales.md#notes-follow-the-scale-harm)). The
chords then play as you chose them, and move with the scale when it
changes.

## 6. Save

Press **FUNC + PART**, then **YES** on SAVE ALL: the Kits of the bank are
saved with their scale and chords. SAVE PROJECT keeps them
with the project. A scale chosen and not saved is lost at power-off.

## 7. Arpeggiate the chords

The arpeggiator plays a held chord's notes one after another. It runs with
the sequencer stopped or playing.

1. Press **AMP** to open the ARP page.
2. Turn **C** (MODE) to **UP**. The arpeggiator is now on.
3. In CHORDS mode (step 4), hold **trig 1** (D). The arpeggiator plays D, F# and A in turn and repeats
   them while you hold the key. Let go to stop.
4. Hold **trig 2**, then **trig 3**: each plays its own chord's notes.
5. Turn **D** (SPD) to change the speed, **E** (RNGE) to spread the notes
   over more octaves, and **F** (NLEN) to change each note's length.
6. Turn **C** (MODE) back to **OFF** to play the chords as chords again.

The other MODEs play the notes in other orders: down, up and down, in the
order pressed, and at random. The arpeggiator's notes stay in the scale.

## Which scales give chords

| scales | YES in CHORD FACTORY |
| --- | --- |
| MAJOR (Ionian to Locrian) | seven triads, seven sevenths |
| MELODIC MINOR, HARMONIC MINOR, HARMONIC MAJOR | seven triads; one degree has no seventh |
| DOUBLE HARMONIC | seven chords, some without a common name |
| BLUES | chords built from its own six notes |
| WHOLE TONE, AUGMENTED, the two DIMINISHED | all augmented or all diminished |
| PENTATONIC, JAPANESE | chords built from their five notes |
| CHROMATIC, or no scale | C major's chords; SHPE lists plain chords |

## Nothing happens

| what you see | why |
| --- | --- |
| There is no scale beside the list of Kits | that is LOAD KIT (**PART**). The scale is in EDIT KIT (**FUNC + PART**). |
| CHORD FACTORY shows ROOT where DEGR should be | the Kit has no scale (step 1). ROOT picks the chord's note instead. |
| YES in CHORD FACTORY does nothing | some boxes are filled already. It only fills when all 16 are empty. |
| No sound from the synth | CHAN is OFF (step 2), the synth is on another channel, or the cable is in MIDI IN. |
| The trig keys select tracks | the trig mode is TRACKS (step 4). |
| The trig keys place trigs | GRID RECORDING is on. Press REC to leave it. |
