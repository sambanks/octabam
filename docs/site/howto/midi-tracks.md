# Make MIDI tracks work together

The eight MIDI tracks have four tools that work together. This page says
what each one decides. Then it builds a part from them: a chord track, and a
bass that follows the chords.

octabam, octabam-verbs and octabam-bus have all four tools.

| tool | what it decides | where |
| --- | --- | --- |
| [SCALES](../reference/manual/midi-usb/scales.md) | the scale the tracks play in | EDIT KIT (**FUNC + PART**), **A** (KEY) and **B** (SCAL); NOTE SETUP's CHORD row, **D** (SCAL), takes a track off it |
| [HARM](../reference/manual/midi-usb/scales.md#notes-follow-the-scale-harm), part of SCALES | whether the placed notes follow the scale when it changes | NOTE SETUP (**FUNC + SRC**), CHORD row, **F** |
| [CHORDS FACTORY](../reference/manual/midi-usb/chords.md) | which chords a track plays | NOTE SETUP's CHORD row; the Kit's 16 chords in EDIT KIT (**FUNC + PART**, **RIGHT**); CHORDS trig mode (**FUNC + DOWN**) |
| [MIDI FOLLOW](../reference/manual/midi-usb/midi-follow.md) | which notes a track plays: another track's | NOTE SETUP, encoder **D** (RFOL) |

A track's notes pass through them in this order. CHORDS FACTORY or the
steps give the notes. HARM moves them onto the scale. FOLLOW can swap them
for another track's. The result goes out on the track's channel (CHAN, on
NOTE SETUP's TRACK row).

## Build a part

### 1. A chord track

1. Press **MIDI**, then **TRACK 1**.
2. Give the Kit a scale. Press **FUNC + PART** (MKI: **FUNC + MIDI**, then
   **FUNC + BANK**), turn **A** to the tonic, then push **B** to choose the
   scale.
3. Press **RIGHT** and **YES** to fill the 16 chords from the scale, and put
   some on steps.
   [Chords from a scale](midi-chords-scales.md) shows how, step by step.
4. To have the chords move when you change the scale later, open NOTE SETUP
   (**FUNC + SRC**) and turn **F** (HARM) on its CHORD row to ON.

### 2. A bass that follows the chords

1. Press **TRACK 2**. Place trigs where the bass should play. Their notes
   don't matter: FOLLOW replaces them.
2. Open NOTE SETUP, choose its TRACK row with **UP**, and turn **D** (RFOL)
   to **T1**. Track 2 now plays track 1's root at its own rhythm, velocity
   and length.
3. Press **D** to open FOLLOW. **REG** FIXED with **OCT** 3 keeps the bass
   in one octave. GRAV keeps it near that octave with the smallest moves.
   SOURCE follows track 1's own octave.
4. **UPDT** TRIG changes the bass note at its next trig. LIVE also moves a
   held bass note when the chord changes.

Several tracks can follow one track, and a track can follow a follower.
**TRAN** on the follower shifts it in semitones, and the result then snaps
to track 1's scale.

Change the scale and press **PLAY**. The chords move to the new scale
and the bass follows their roots.

## How they combine

- **HARM and FOLLOW.** A follower of a HARM ON track takes the root that
  track plays, not its NOT2 to NOT4 notes. A track with HARM ON plays its own
  notes, even with RFOL set.
- **SCALES and FOLLOW.** A follower snaps to its source's scale, any of
  the 52. Its own KEY field still shows its own key, which comes back when RFOL
  is OFF.
- **CHORDS FACTORY and FOLLOW.** A follower of a chord track with HARM OFF
  plays the chord's notes that are on the step (NOTE and NOT2 to NOT4) in its
  own register; with HARM ON, the root.
- **CHAN and FOLLOW.** A follower's notes go out on its own channel,
  including LIVE note changes.

## Credits

MIDI FOLLOW is radiohagen's. SCALES and CHORDS FACTORY are djib's. HARM is Sam Banks's,
after an idea by radiohagen.
