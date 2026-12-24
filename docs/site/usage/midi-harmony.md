MIDI HARMONY makes a MIDI track's notes follow its scale. Write the part in
C, then change the track's KEY and every note moves with it, chords
included.

## Operation

1. Press **MIDI** and a track key, then **FUNC + SRC** for NOTE SETUP.
2. Turn **F** (HARM) to ON and **press F** to apply it, as you apply CHAN,
   BANK and PROG.

   ![NOTE SETUP with HARM ON.](../../img/midi-harmony/setup.png)

3. Set the scale on **ARP SETUP**'s KEY (FUNC + AMP), or leave the track on
   the Part scale. Every SCALES scale works. KEY OFF plays C major.
4. Write the part in C. Each white key is a degree of the scale: C is
   degree 1, D degree 2, and so on to B, degree 7. On the NOTE page, NOTE
   shows the degree and its octave: `1:3` is degree 1 in octave 3.

   ![The NOTE page with HARM ON.](../../img/midi-harmony/note.png)

5. NOT2, NOT3 and NOT4 work as stock's, and the notes they add follow the
   scale too. Each NOT shows the note it plays. A C major chord written on
   any degree (NOT2 +4, NOT3 +7) plays the scale's own triad on that degree.

In D minor, the C, F and G of a part written in C play D, G and A. With
NOT2 +4 and NOT3 +7 they play D minor, G minor and A minor. Change KEY to
C major and the same steps play C, F and G major.

Chords from CHORDS FACTORY keep their notes on a track with HARM ON, whether
you place them with the chooser or record them live. A chord note outside
the track's scale plays the scale's nearest note. SEQ's notes and chords
keep theirs the same way.

Step locks of NOTE and NOT2-4 work as they do on any MIDI track. HARM is
saved with the Part, so Part save, reload and copy keep it.

## Scales without seven notes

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

## Limits

- The NOTE knob still steps through every semitone, so two turns in a row
  can show the same degree.
- Turning HARM on reads the notes already on the track as keys in C. A part
  written in another key changes pitch when it is switched on.
- Notes you play live from the trig keys or MIDI IN play as written, and
  record as played. CHORDS FACTORY's chords and SEQ's fills are the
  exceptions above.
- A key whose note would pass 127 plays no note.
