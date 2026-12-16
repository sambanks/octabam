SCALES gives each Part one scale, the **Part scale**, from 52 scales. Every
track follows it: the MIDI tracks' notes, the audio tracks' PTCH knob and
CHROMATIC keys (with [Scale Quantizer](quantizer.md)), the synth machines'
keys, and [CHORDS FACTORY](chords.md)'s chords. A MIDI track can have a scale
of its own instead. The CHROMATIC keyboard lights the scale.

## The Part scale

Hold **FUNC** and press and release encoder **F**, on any track. The PART
SCALE window opens. Its title shows the tonic, for example **PART D**.

- **Turn F** to choose the tonic, C through B.
- The first row is **OFF**. Below it are the scale families. Move with UP /
  DOWN and open a family with **RIGHT** (or **YES**). Press **LEFT** to return
  to the families.
- **YES** on a scale selects it and closes the window. **YES** on OFF turns
  the Part scale off. **NO** closes the window without changing the scale.

The active scale shows its short name on its family's row and a ticked box
on its own row.

Each Part of each bank has its own Part scale. Changing Part or bank changes
the scale. A [Kit](kits.md) carries its Part scale: loading a Kit sets it.

Notes are quantized to the nearest note in the scale, rounding down on a
tie.

## A MIDI track's own scale

A MIDI track follows the Part scale until it is given its own. Select the
MIDI track and open MIDI ARP SETUP with **FUNC + AMP**. Encoder **F** is KEY.
It shows **PART** while the track follows the Part scale.

- **Turn F** to give the track its own scale, starting from the Part scale's,
  and choose its tonic: OFF, then C through B.
- **Press and release F** to open the track's scale window. Its first row is
  **FOLLOW PART**, which puts the track back on the Part scale. The other rows
  work as in the PART SCALE window.

The KEY field then shows the tonic and the scale's short name, for example
**C#** and **PHRD** for C# Phrygian Dominant. KEY OFF on a track with its own
scale plays the notes as written, for a drum track for example.

Notes from the sequencer and the arpeggiator are quantized to the track's
scale. When CHORDS FACTORY is included in the remix, any step containing a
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
[MIDI Scales](midi-scales.md) keeps its modes. In a project saved before the
Part scale, a MIDI track with a KEY keeps it as its own scale, and every
Part takes Scale Quantizer's SCALE and ROOT as its Part scale.

## The CHROMATIC keyboard

Hold the track key and choose **CHROMATIC** in the trig-mode list to light the
trig keys according to the track's scale. The tonic is lit yellow, other notes
in the scale are red, and notes outside the scale stay unlit. On a MIDI track,
key 1 is always C.

On an audio track the keys light the Part scale. Key 1 plays the tonic, so
keys 1 and 13 are yellow.

The lit keys update immediately when the scale changes while CHROMATIC mode
is active. When the scale is OFF, the keyboard shows C major.

Other modules can also light the trig keys using this same keyboard layout
starting from any note (via the `sc_keyboard` service) and mark their own
notes in green; CHORDS FACTORY uses this when FUNC enters a chord's notes.

## On stock firmware

Projects saved with SCALES can still be opened on stock 1.40C. A track using
one of the seven diatonic modes maps to stock's Major or Minor scale (as with
MIDI Scales), while any other scale falls back to Major or Minor on the KEY
tonic. The original scale returns when you reopen the project with SCALES,
provided the bank was not re-saved on stock firmware with a different choice.

SCALES stores the Part scales and each track's scale in `scales.work` inside
the project folder whenever you save. Any scale selection that has not been saved is lost
on power-off, and the track reverts to Major or Minor on its KEY until you
select the scale again.
