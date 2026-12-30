# Tips and Tricks

Small things that save a few key presses. They all work on octabam,
octabam-verbs and octabam-bus. For every shortcut, see
[Key Combinations](../keys.md).

## Playing

### Play a fill with one hand

Hold **PAGE** (MKI: **SCALE**) while the pattern plays. FILL is on until you let
go. It works with grid recording off and the trig keys in TRACKS or QUICK MUTE
mode. Anywhere else, use **UP + PAGE** as on stock.
[More](../reference/manual/sequencer/onehandfill.md)

### Let the reverb ring when you mute

Go to **PROJ > SYSTEM > PERSONALIZE** and set **MUTE MODE** to **OTFX**. A muted
track's dry sound stops and its effects ring out. With **DT-T** the note that is
playing finishes too.
[More](../reference/manual/sequencer/mute-modes.md)

### Change how the crossfader feels

Go to **PROJ > BRAIN > SETTINGS** and choose **CURVE**, the last row. **CUT A**
keeps scene B until the very end of the crossfader, for scratch-style cuts.
**S-CURVE** gives you more room at both ends.
[More](../reference/manual/parts/xfcurve.md)

### Keep a trig mode on each track

Choose CHROMATIC, SLOTS or SLICES on a track (**FUNC + DOWN**), and the trig keys
go back to it whenever you select that track. So the chopped break can stay on
SLICES and the bass on CHROMATIC.
[More](../reference/manual/sequencer/track-trig-mode.md)

### Turn live quantize on or off

Hold **REC** and press **PLAY**. The screen shows whether live recording is
quantized. Press **PLAY** again while the message is up to change it. This also
starts live recording.
[More](../reference/manual/sequencer/quantize-live-rec-toggle.md)

## Recording

### Start recording when the sound starts

1. Press **FUNC + REC AB** (MKII: **FUNC + REC1**) and turn **TRIG** past HOLD to
   **THR**.
2. Press **FUNC + REC CD** (MKII: **FUNC + REC2**). Play, watch **IN**, and set
   **LEV** a few dB below it.
3. Close the window, hold the track's key and press **REC AB** (MKII: **REC1**).
   The track's icon blinks while it waits.

It records from the first sound that is louder than LEV.
[More](../reference/manual/sampling/rec-threshold.md)

### Record exactly one pass of the pattern

In RECORDING SETUP 1, turn **RLEN** one step past MAX to **PLEN** and set
**TRIG** to **ONE**. In RECORDING SETUP 2, set **QREC** to **PLEN**. Press the recorder key once: it waits for
the pattern to start, records one pass and stops.
[More](../reference/manual/sequencer/rlen-plen.md)

### Keep a recording from being recorded over

Hold a track's key and press **REC**. Its recorder trigs are muted, so the loop
you just caught keeps playing. The same keys turn them back on. They are all on
again after a power cycle.
[More](../reference/manual/sampling/rec-trig-mute.md)

### Don't lose what you recorded

SAVE PROJECT now asks when a recorder holds something you have not saved. Press
**YES** and it is written to the card and loads with the project next time.
[More](../reference/manual/sampling/buffer-saver.md)

## Naming

### Let the Octatrack pick a name

In a name window, press **FUNC + CUE** for a random name. A new project gets the date and
two words. Press it again for another. It works for projects, samples, folders
and Kits.
[More](../reference/manual/utilities/rnd-name.md)
