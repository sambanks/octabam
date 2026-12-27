# Make MIDI tracks work together

The eight MIDI tracks have five tools that work together. This page says
what each one decides. Then it builds a part from them: a chord track, a
bass that follows the chords, and the bass played by a machine on an audio
track.

octabam and octabam-verbs have all five tools. octabam-bus has all but MIDI
ROUTING, so step 3 below needs one of the other two.

| tool | what it decides | where |
| --- | --- | --- |
| [SCALES](../reference/manual/midi-usb/scales.md) | the scale a track plays in | ARP SETUP (**FUNC + AMP**), encoder **F** (KEY); the Part scale with **FUNC + push F** |
| [HARM](../reference/manual/midi-usb/scales.md#notes-follow-the-scale-harm), part of SCALES | whether the notes follow the scale when KEY changes | NOTE SETUP (**FUNC + SRC**), encoder **F** |
| [CHORDS FACTORY](../reference/manual/midi-usb/chords.md) | which chords a track plays | **SRC** twice opens the CHORDS page; CHORDS trig mode (**FUNC + DOWN**) |
| [MIDI FOLLOW](../reference/manual/midi-usb/midi-follow.md) | which notes a track plays: another track's | NOTE SETUP, encoder **D** (RFOL) |
| [MIDI ROUTING](../reference/manual/midi-usb/midi-routing.md) | where a track's notes go | NOTE SETUP, encoder **A** (CHAN), then press **A** |

A track's notes pass through them in this order. CHORDS FACTORY or the
steps give the notes. HARM moves them onto the scale. FOLLOW can swap them
for another track's. MIDI ROUTING sends the result to the ports, to the
Octatrack's own MIDI input, or to one audio track.

## Build a part

### 1. A chord track

1. Press **MIDI**, then **TRACK 1**.
2. Give it a scale. Open ARP SETUP (**FUNC + AMP**), turn **F** to the
   tonic, then push **F** to choose the scale.
3. Fill a few CHORDS slots from the scale and put them on steps.
   [Chords from a scale](midi-chords-scales.md) shows how, step by step.
4. To have the chords move when you change KEY later, open NOTE SETUP
   (**FUNC + SRC**), turn **F** (HARM) to ON and press **F**.

### 2. A bass that follows the chords

1. Press **TRACK 2**. Place trigs where the bass should play. Their notes
   don't matter: FOLLOW replaces them.
2. Open NOTE SETUP and turn **D** (RFOL) to **T1**. Track 2 now plays track
   1's root at its own rhythm, velocity and length.
3. Press **D** to open FOLLOW. **REG** FIXED with **OCT** 3 keeps the bass
   in one octave. GRAV keeps it near that octave with the smallest moves.
   SOURCE follows track 1's own octave.
4. **UPDT** TRIG changes the bass note at its next trig. LIVE also moves a
   held bass note when the chord changes.

Several tracks can follow one track, and a track can follow a follower.
**TRAN** on the follower shifts it in semitones, and the result then snaps
to track 1's scale.

### 3. Play the bass on an audio track

1. On track 2's NOTE SETUP, turn **A** (CHAN) past 16 to **T5** and press
   **A**. The bass now plays audio track 5 and leaves no MIDI port.
2. Press **AUDIO**, **TRACK 5**, and choose a machine that plays notes, such
   as CX OSC or OCTA-303.

Change track 1's KEY and press **PLAY**. The chords move to the new scale
and the bass follows their roots.

## How they combine

- **HARM and FOLLOW.** A follower of a HARM ON track takes the root that
  track plays, not its NOT2 to NOT4 notes. A track with HARM ON plays its own
  notes, even with RFOL set.
- **SCALES and FOLLOW.** A follower snaps to its source's scale, any of the
  52. Its own KEY field still shows its own key, which comes back when RFOL
  is OFF.
- **CHORDS FACTORY and FOLLOW.** A follower of a chord track with HARM OFF
  plays the chord's notes that are on the step (NOTE and NOT2 to NOT4) in its
  own register; with HARM ON, the root.
- **MIDI ROUTING and FOLLOW.** A follower's notes go where its own CHAN
  sends them, including LIVE note changes.

## Credits

MIDI FOLLOW is radiohagen's. MIDI ROUTING is octabam's copy of radiohagen's
MIDI Loopback. SCALES and CHORDS FACTORY are djib's. HARM is Sam Banks's,
after an idea by radiohagen.
