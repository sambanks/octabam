MIDI HARMONY writes a MIDI track's notes as degrees of its scale instead of
fixed pitches. Change the track's KEY and every note moves with it. Under
CHORD, NOT2, NOT3 and NOT4 count steps of the scale, so a chord stays in the
key on every degree.

## Operation

1. Press **MIDI** and a track key, then **FUNC + SRC** for NOTE SETUP.
2. Turn **F** (HARM) to NOTE or CHORD and **press F** to apply it, as you
   apply CHAN, BANK and PROG.

   ![NOTE SETUP with HARM at CHORD.](../../img/midi-harmony/setup.png)

   | HARM | what the track plays |
   |---|---|
   | OFF | stock's notes |
   | NOTE | NOTE as a degree of the scale; NOT2-4 stay semitones above it |
   | CHORD | NOTE as a degree; NOT2-4 count steps of the scale, and 0 adds no note |

3. Set the scale on **ARP SETUP**'s KEY (FUNC + AMP), or leave the track on
   the Part scale. KEY OFF plays C major.
4. On the NOTE page, NOTE now shows the degree and its octave: `1:3` is
   degree 1 in octave 3. Write the part in C: C is degree 1, D degree 2, and
   so on to B, degree 7. A sharp plays as the degree below it.

   ![The NOTE page under CHORD.](../../img/midi-harmony/note.png)

5. For a triad on every step, set NOT2 to +2 and NOT3 to +4 under CHORD. Add
   NOT4 +6 for a seventh chord. Each NOT shows the note it plays.

In D minor, the C, F and G of a part written in C play D, G and A. Under
CHORD with +2 and +4 they play D minor, G minor and A minor. Change KEY to
C major and the same steps play C, F and G major.

Step locks of NOTE and NOT2-4 work as they do on any MIDI track. HARM is
saved with the Part, so Part save, reload and copy keep it.

## Limits

- The NOTE knob still steps through every semitone, so two turns in a row
  can show the same degree.
- Turning HARM on reads the notes already on the track as degrees. A part
  written in another key changes pitch when it is switched on.
- Notes you play live from the trig keys or MIDI IN play as written.
- A scale with fewer than seven notes runs on into the next octave: degree 6
  of a pentatonic scale is its first note an octave up.
- A degree past note 127 plays no note.
