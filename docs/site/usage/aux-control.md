Press **[TEMPO]** twice for the sends page: every track's sends to the delay and
reverb, the two return levels, and whether the sends are taken before or after
the fader. Press **[TEMPO]** again to go back to the delay and reverb
[settings](tempo-bus.md), and **[NO]** to close the window.

## The sends page

| Control | Does |
|---|---|
| LEFT / RIGHT | TRK: the track to edit (hold to keep moving) |
| A / B | DRTN / RRTN: the delay and reverb return levels (their WET) |
| D / E | DEL / REV: that track's sends |
| F | TAP: one line per bus, D and R. The arrow leaves before the fader (PRE) or after it (POST). Turning steps through both POST, delay PRE, reverb PRE and both PRE |

The selected track's number is large, over the bars. The bars show the DEL and REV sends of all eight tracks. The sends,
returns and TAP belong to the Part and travel with its Kit. On a track with
[SEND](send.md) on FX2, DEL and REV are SEND's own knobs. With TAP on POST a
muted track sends nothing; on PRE it keeps sending. Turning a send down lets the
tail ring out. Track 8 does not send while MASTER TRACK is on.

Changes are kept by the next bank save. Use SAVE PROJECT before powering off.

## Control it by MIDI

With AUDIO CC IN on, the delay, the reverb, all sixteen sends and TAP take MIDI
CCs on one shared channel. Set it in **PROJECT → MIDI → CHANNELS → BUS**:

- **1–16** uses that channel. New projects start on 16.
- **AUTO** listens on every channel assigned to an audio track, and on AUTO CH.
- **OFF** ignores the bus CCs.

With AUDIO CC OUT on EXT or INT+EXT, the unit sends the Part's values back to
the controller on the same channel. The CC numbers are in the
[octabam-bus README](https://github.com/sambanks/octabam/blob/main/remixes/octabam-bus/README.md#midi-control).
