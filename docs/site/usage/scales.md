SCALES gives each [Kit](kits.md) one scale, from 52. The Kit's tracks play in
it: the CHROMATIC keys and the PTCH knob on the audio tracks (with
[Scale Quantizer](quantizer.md)), the MIDI tracks' notes, and
[CHORDS FACTORY](chords.md)'s chords. Each track can be taken off it. The
CHROMATIC keyboard lights the scale.

[Put a Kit in one scale](../../howto/kit-scale.md) goes through it step by step.

## The Kit's scale

Press **FUNC + PART** (MKI: **FUNC + MIDI**, then **FUNC + BANK**) to open
EDIT KIT. The scale of the Kit you are on is on the right.

![The Kit's scale in EDIT KIT.](../../img/kits/scale.png)

- **A, KEY:** the tonic, C through B.
- **B, SCAL:** the scale's short name, or OFF. Turn it for the next or
  previous scale. Push it to open the scale window.

Each change applies as you make it. **NO** closes the list.

The scale window lists the scale families under **OFF**. Move with UP / DOWN
and open a family with **RIGHT** (or **YES**). Press **LEFT** to return to the
families. **YES** on a scale selects it and closes the window, and **NO**
closes it without changing the scale. The active scale shows its short name on
its family's row and a ticked box on its own row.

Changing Kit, Part or bank changes the scale. Notes are quantized to the
nearest note in the scale, rounding down on a tie.

## Taking a track off the scale

Each track has a **SCAL** setting on encoder **D**: **KIT** plays in the Kit's
scale, **OFF** plays the notes as they are, for a drum track for example.

| track | where |
| --- | --- |
| MIDI | **FUNC + SRC** (NOTE SETUP), CHORD row |
| WAVE, CX OSC, OCTA-303 | **FUNC + AMP** (AMP SETUP), CHORD row |
| FLEX, STATIC | **FUNC + AMP** (AMP SETUP), SCALE row |

## Notes already on steps

On a Kit or track that starts new, notes you have placed stay where they are
when the scale changes. The keys you play next follow the new scale. In a
project from before this, the tracks whose placed notes moved with the scale
still do.

## A MIDI track's own KEY

MIDI ARP SETUP (**FUNC + AMP**) keeps its stock **KEY** on encoder **F**.
Turning it takes the track off the Kit's scale and gives it a KEY of its own.
Press and release **F** for the scale window, whose first row, **FOLLOW
PART**, puts the track back on the Kit's scale. NOTE SETUP's SCAL then shows
**KEY**. A project saved on the stock OS with a KEY plays as it did there.

The KEY then shows the tonic and the scale's short name, for example **C#**
**PHRD** for C# Phrygian Dominant.

On a track with its own KEY, notes from the sequencer and the arpeggiator are
quantized to it. Any step containing a
chord (NOT2, NOT3, or NOT4 set) plays as written so the chord keeps its
voicing.

| family | scales |
| --- | --- |
| MAJOR | Ionian (Major), Dorian, Phrygian, Lydian, Mixolydian, Aeolian (Minor), Locrian |
| MELODIC MINOR | Melodic Minor, Dorian b2, Lydian Augmented, Lydian Dominant, Mixolydian b6, Locrian #2, Superlocrian (the altered scale) |
| HARMONIC MINOR | Harmonic Minor, Locrian #6, Ionian #5, Dorian #4, Phrygian Dominant, Lydian #2, Altered bb7 |
| HARMONIC MAJOR | Harmonic Major, Dorian b5, Phrygian b4, Lydian b3, Mixolydian b2, Lydian Aug #2, Locrian bb7 |
| DOUBLE HARMONIC | Double Harmonic, Lydian #2 #6, Ultraphrygian, Hungarian Minor, Oriental, Ionian #2 #5, Locrian bb3 bb7 |
| PENTATONIC | Major Pentatonic, Egyptian, Man Gong, Ritusen, Minor Pentatonic |
| BLUES | Blues, Major Blues |
| JAPANESE | Hirajoshi, In-Sen, Iwato, Kumoi, Pelog |
| SYMMETRIC | Whole Tone, Diminished W-H, Diminished H-W, Augmented, Chromatic |

The scales are saved with the project. A project made with
[MIDI Scales](midi-scales.md) keeps its modes. In a project saved before
the shared scale, a MIDI track with a KEY keeps it as its own scale, and every
Kit takes Scale Quantizer's SCALE and ROOT as its scale.

## The CHROMATIC keyboard

Hold the track key and choose **CHROMATIC** in the trig-mode list to light the
trig keys according to the track's scale. The tonic is lit yellow, other notes
in the scale are red, and notes outside the scale stay unlit. On a MIDI track,
key 1 is always C.

On an audio track the keys light the Kit's scale. Key 1 plays the tonic, so
keys 1 and 13 are yellow. On a WAVE track the keys play up from its TUNE, and
the lights follow them. A track with SCAL OFF shows C major's keys.

The lit keys update immediately when the scale changes while CHROMATIC mode
is active. When the scale is OFF, the keyboard shows C major.

Other modules can also light the trig keys using this same keyboard layout
starting from any note (via the `sc_keyboard` service) and mark their own
notes in green; CHORDS FACTORY uses this when FUNC enters a chord's notes.

## Notes follow the scale (HARM)

HARM, on a MIDI track's NOTE SETUP, makes the track's notes follow its
scale. Write the part in C, then change the scale and every note moves
with it, chords included. The idea is radiohagen's.


1. Press **MIDI** and a track key, then **FUNC + SRC** for NOTE SETUP, and
   press **DOWN** to the CHORD row.
2. Turn **F** (HARM) to ON. It applies as you turn it.
3. Set the scale in [EDIT KIT](#the-kits-scale), or give the track a KEY of
   its own. Every SCALES scale works. With no scale the part plays in C major.
4. Write the part in C. Each white key is a degree of the scale: C is
   degree 1, D degree 2, and so on to B, degree 7. On the NOTE page, NOTE
   shows the degree and its octave: `1:3` is degree 1 in octave 3.

   ![The NOTE page with HARM ON.](../../img/scales/harm-note.png)

5. NOT2, NOT3 and NOT4 work as stock's, and the notes they add follow the
   scale too. Each NOT shows the note it plays. A C major chord written on
   any degree (NOT2 +4, NOT3 +7) plays the scale's own triad on that degree.

In D minor, the C, F and G of a part written in C play D, G and A. With
NOT2 +4 and NOT3 +7 they play D minor, G minor and A minor. Change the scale to
C major and the same steps play C, F and G major.

Chords from CHORDS FACTORY keep their notes on a track with HARM ON, whether
you place them with the chooser or record them live. A chord note outside
the track's scale plays the scale's nearest note. SEQ's notes and chords
keep theirs the same way.

Step locks of NOTE and NOT2-4 work as they do on any MIDI track. HARM is
saved with the Part, so Part save, reload and copy keep it.

### Scales without seven notes

A scale with seven notes plays degree for degree. Any other scale plays its
note nearest the key you wrote, and a key between two of its notes plays the
lower one. On these scales the sharps count too, so every note of the scale
has a key: on the blues scale, F# plays the flat fifth. Every key plays a
note in its own octave, and a higher key never plays a lower note.

| scale | C | D | E | F | G | A | B |
|---|---|---|---|---|---|---|---|
| C major pentatonic | C | D | E | E | G | A | A |
| C minor pentatonic | C | Eb | Eb | F | G | Bb | Bb |
| C chromatic | C | D | E | F | G | A | B |

### Limits

- The NOTE knob still steps through every semitone, so two turns in a row
  can show the same degree.
- Turning HARM on reads the notes already on the track as keys in C. A part
  written in another key changes pitch when it is switched on.
- Notes you play live from the trig keys or MIDI IN play as written, and
  record as played. CHORDS FACTORY's chords and SEQ's fills are the
  exceptions above.
- A key whose note would pass 127 plays no note.
- On stock firmware a track with HARM ON plays its notes as written, in C.

## On stock firmware

Projects saved with SCALES can still be opened on stock 1.40C. A track using
one of the seven diatonic modes maps to stock's Major or Minor scale (as with
MIDI Scales), while any other scale falls back to Major or Minor on the KEY
tonic. The original scale returns when you reopen the project with SCALES,
provided the bank was not re-saved on stock firmware with a different choice.

SCALES stores the Kits' scales and each track's scale in `scales.work` inside
the project folder whenever you save. Any scale selection that has not been saved is lost
on power-off, and the track reverts to Major or Minor on its KEY until you
select the scale again.
