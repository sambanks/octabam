# Play chords and scales on a MIDI track

This page sets up one MIDI track to play an external synth. It gives the
track a scale, builds a chord progression, plays it from the trig keys and
puts it in a pattern. The arpeggiator comes last, as an extra.

You need a remix with [SCALES](../reference/manual/midi-usb/scales.md) and
[CHORDS FACTORY](../reference/manual/midi-usb/chords.md). All three
published remixes have both.

## 1. Connect the synth

Use either connection:

- **DIN:** the Octatrack's MIDI OUT to the synth's MIDI IN.
- **USB:** USB MIDI sends what the DIN port sends. It is on by default
  (BRAIN > SETTINGS > USB > MIDI).

Set the synth to receive on one MIDI channel and note the number.

## 2. Select a MIDI track

Press **MIDI**. The track keys now select MIDI tracks 1 to 8, and the
parameter keys open MIDI pages: SRC is NOTE. Press **MIDI**
again to return to the audio tracks.

Press **TRACK 1** to select MIDI track 1.

## 3. Set the channel

Press **FUNC + SRC** to open NOTE SETUP. Turn encoder **A** (CHAN) to the
synth's channel. On OFF the track sends nothing.

Press a trig key with the trig mode set to CHROMATIC (step 5) to check that
the synth plays.

## 4. Choose a scale

Press **FUNC + AMP** to open ARP SETUP. The scale lives on this page, but it
works with the arpeggiator off. Encoder **F** is KEY.

1. Turn **F** to choose the tonic: OFF, then C to B.
2. Press and release **F** to open the SCALES window. UP and DOWN move
   through the families. RIGHT or YES opens a family. YES on a scale
   chooses it and closes the window.

The KEY field shows the tonic and the scale's short name, for example `D`
and `DOR` for D Dorian.

From here on, notes the sequencer plays are moved to the nearest note of the
scale. A step that holds a chord plays as written.

## 5. Choose a trig mode

The trig mode sets what the 16 trig keys do. Hold **FUNC** and press
**DOWN** to open the trig-mode list. Keep FUNC held and press **DOWN** to
move. Release FUNC to choose. A MIDI track has four trig modes:

| trig mode | the trig keys |
| --- | --- |
| TRACKS | select tracks, as on stock |
| CHROMATIC | a keyboard from C; the scale's tonic lights yellow, its other notes red |
| CHORDS | play the 16 chord slots of the bank |
| QUICK MUTE | mute tracks, as on stock |

CHORDS stays chosen after a power cycle. Every other trig mode returns as
TRACKS, as on stock.

## 6. Build the chords

Press **SRC** to open the NOTE page, then **SRC** again to open the CHORDS
page. **SRC** a third time closes it.

The page holds 16 chord slots, one per trig key. A bank has its own 16
slots for each MIDI track.

1. Press **trig 1** to select slot 1. Holding a trig key plays its chord.
2. Turn **A** (ROOT) and **B** (TYPE) to make the chord, for example D and
   MIN7.
3. Turn **C** (INV), **D** (SPRD) and **E** (OCT) to change its inversion,
   spread and octave.
4. Press **trig 2** and set its ROOT and TYPE, for example G and 7. A chord
   after a slot that holds one is voiced from it with the fewest moving
   notes.
5. Turn **F** (VOIX) to try the other voicings, smoothest first.

With a scale chosen (step 4), **FUNC + F** sets the slot to the scale's
chord on the next degree. Turn it to walk the slot through the scale's
chords.

To enter notes by hand, hold **FUNC**: the trig keys become a keyboard from
C in the slot's octave. Each key adds or removes its note. The chord's notes
light green.

A chord has at most four notes.

## 7. Play the chords

Close the CHORDS page (**SRC**) and choose the **CHORDS** trig mode
(step 5). Each trig key plays its slot. Keys that hold a chord light green;
a held key lights yellow. The box on the main screen shows the last chord
played.

## 8. Put the chords in a pattern

Either way works:

- **Live:** hold **REC** and press **PLAY**, then play the trig keys in
  CHORDS mode. Each chord is recorded as one trig with its notes.
- **GRID RECORDING:** press **REC**. Hold the trig keys of the steps to
  fill, press **UP**, choose a chord with UP and DOWN (each one plays) and
  press **YES**.

A step with a chord plays its notes as written, whatever the KEY.

## 9. Save

SAVE PROJECT keeps the chords (`chords.work`) and the scale (`scales.work`)
in the project folder. A scale chosen and not saved is lost at power-off;
the track then plays Major or Minor on its KEY's tonic.

## 10. Arpeggiate the chords

Press **AMP** to open the ARP page and turn **C** (MODE) away from OFF. In
CHORDS mode, hold a trig key: the arpeggiator plays that chord's notes.
The arpeggiator's notes follow the KEY.

## Nothing plays

| what you see | why |
| --- | --- |
| No sound from the synth | CHAN is OFF (step 3), the synth is on another channel, or the cable is in MIDI IN on the Octatrack. |
| The trig keys select tracks | the trig mode is TRACKS (step 5). |
| The trig keys place trigs | GRID RECORDING is on. Press REC to leave it. |
| A slot's key stays dark in CHORDS mode | the slot holds no chord (step 6). |
| A chord step ignores the scale | a chord step plays as written. |
