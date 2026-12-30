# Play chords and arps on WAVE, CX OSC and OCTA-303

This page plays a chord from one key on a WAVE track, then turns it into an
arp, and does the same on CX OSC and OCTA-303. It works on octabam,
octabam-verbs and octabam-bus.

First [give the Kit a scale](kit-scale.md). The chords are built from it.

## A chord on every key

1. Press the key of a WAVE track, then **FUNC + AMP**. AMP SETUP opens.
2. Press **DOWN** to **CHORD**.
3. Turn **A** (SHPE) to **135**, a triad. **1357** is a seventh chord.
4. Turn **B** (STYL) to [spread the notes](midi-chords-scales.md#what-styl-does), and **C** (BASS) to add a low root.
   The keyboard shows the chord's notes.
5. Press **NO**, and play the track in **CHROMATIC** mode (**FUNC + DOWN**).

![The CHORD row in AMP SETUP.](../img/machine-arp/chord.png)

Each key plays the scale's own chord on that note, so some come out major and
some minor. With no scale, SHPE lists plain chords instead, such as MAJ and
MAJ7.

If the row shows `SRC:`, the track is using the chord from its SRC page. Turn
**A** and it uses this one.

CX OSC and OCTA-303 play one note at a time. They need the arp to play a
chord.

## Turn it into an arp

1. Open AMP SETUP again (**FUNC + AMP**) and press **DOWN** to **ARP**.
2. Turn **C** (MODE) to **UP**. The line under the list names the chord it
   plays.
3. Press **NO** and hold a key. The arp runs until you let go.
4. Back on the ARP row, turn **D** (SPD) for the speed, **E** (RNGE) for more
   octaves and **F** (NLEN) for the length of each note.
5. Turn **A** (TRAN) while it plays to move the whole arp up or down.

![The ARP row in AMP SETUP.](../img/machine-arp/arp.png)

To keep it running with your hands free, turn **B** (LTCH) to **ON**. Press
the same key again to stop it, or another key to move on.

## Run it from the steps

1. Place a trig on the track.
2. On the AMP page, turn **HOLD** up. It sets how long the arp runs from the
   trig. At **INF** it runs until the next trig.
3. Lock the note, or any sound setting, on the trig. The arp keeps the lock
   for its whole run.

Each trig starts the arp again from its first note.

## Play the Kit's saved chords

A Kit has 16 saved chords, one per trig key.

1. Press **FUNC + PART** (MKI: **FUNC + MIDI**, then **FUNC + BANK**), then
   **RIGHT**. CHORD FACTORY opens.
2. Press **YES** to fill the 16 from the scale, if they are all empty. Press a
   trig key to hear one, and change it with the knobs: **D** (DEGR) moves it to
   another step of the scale, I to VII.
3. Press **NO**. Press the track's key and choose **CHORDS** in the trig-mode
   list (**FUNC + DOWN**).
4. Press the trig keys. WAVE plays each chord at once, or through its arp if
   MODE is on. CX OSC and OCTA-303 play its notes one after another.

![CHORD FACTORY.](../img/chords/factory.png)

To put your own notes in a chord, hold **FUNC** and press trig keys. [Build a
chord by hand](midi-chords-scales.md#build-a-chord-by-hand) goes through it.

To move from chord to chord without a gap, press the next key before you let
go of the last.

## Nothing happens

| what you see | why |
| --- | --- |
| One note instead of a chord | SHPE is OFF, or the track is a CX OSC or OCTA-303 with MODE OFF. |
| The arp stops soon after each trig | HOLD on the AMP page is short. |
| The arp will not stop | LTCH is ON. Press the same key again, or turn it OFF. |
| Every key plays the same kind of chord | the Kit has no scale, or SCAL on the CHORD row is OFF. |
| CHORD FACTORY shows ROOT where DEGR should be | the Kit has no scale. ROOT picks the chord's note instead. Press **LEFT** and set SCAL. |
| YES in CHORD FACTORY does nothing | some boxes are filled already. It only fills when all 16 are empty. |

The full list of settings is in [AMP SETUP on audio
tracks](../reference/manual/machines/machine-arp.md).
