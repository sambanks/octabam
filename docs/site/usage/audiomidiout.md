AUDIO MIDI OUT sends a MIDI note on the DIN MIDI OUT, and on USB MIDI in a remix with
USB, for each trig of an audio track. You choose the channel and the outputs per pattern and per track. A
track set to OFF, the default, sends nothing.

## Access

On an MKI, press **[FUNC]** + **[BANK]** to open PATTERN SETTINGS, then choose
a track tab T1..T8. `MIDI OUT` is the seventh row, below TRIG QUANT, and
`MIDI DEST` the eighth; scroll down to reach them.

![](../../img/audiomidiout/row-off.png)

## Operation

`MIDI OUT` sets the channel:

| value | what the track sends |
|---|---|
| `OFF` | nothing |
| `1`..`16` | its notes on that MIDI channel |

Turn the encoder to change the value, or press the row's key to step to the
next one (`16` wraps to `OFF`). The value belongs to the pattern shown in the
window.

![](../../img/audiomidiout/channel.png)

`MIDI DEST` sets where the track's notes go:

| value | the notes go to |
|---|---|
| `BOTH` | the DIN MIDI OUT and USB MIDI (the default) |
| `DIN` | the DIN MIDI OUT only |
| `USB` | USB MIDI only |

It changes the same way (`USB` wraps to `BOTH`), and it also belongs to the
pattern shown and to the track. `BOTH` is how every track played before
`MIDI DEST` existed: a project saved before then opens with every track on
`BOTH`. In a remix without USB, `DIN` and `BOTH` both send on the DIN MIDI OUT,
and `USB` sends nothing.

![](../../img/audiomidiout/dest.png)

A note always ends where it started. If you change `MIDI DEST` while a note
sounds, that note still ends on its outputs, and the next note goes to the new
ones, so no note is left hanging.

The settings are written to the card when you close PATTERN SETTINGS, so they
survive a power-off with or without SAVE PROJECT. SAVE PROJECT also keeps them
in the saved project, which RELOAD returns to.

Each note has:

- **pitch:** C4 (note 60) plus the whole semitones shown for the track's
  PTCH. PTCH 0.0 is note 60, -12.0 is note 48 and +12.0 is note 72. The
  decimal is ignored, as on the display: +3.4 plays note 63 and -3.4 plays
  note 57. A PTCH lock or a chromatic trig moves the note too.
- **velocity:** 100.
- **length:** about 58 ms.

A muted track sends no new notes: it does not matter whether you muted it with
the stock mute, with PATTERN MUTE, or by soloing another track. A note already
sounding when you mute the track still ends at its normal length. Unmute the
track and its next trig sends notes again.

A retrig sends the note again for each repeat. A new trig on the track, a
pattern change, or a machine, Part or project change ends the note at once.
In a remix with USB, a track on `BOTH` or `USB` sends its notes on USB MIDI
while a computer has the Octatrack's USB MIDI port open.

## Limits

- With TRACK PATTERNS, a track playing its own pattern still uses the channel
  set for it in the pattern the sequencer plays.
- With AUDIO NOTE OUT set to EXT, a **[TRIG]** key that previews a track also
  sends the stock note on the track's AUDIO channel. Set AUDIO NOTE OUT to INT
  to hear only these notes.
- A track whose machine is CX OSC, OCTA-303, WAVE or SAWWW sends nothing.
- Velocity and length cannot be changed.
- A change is written when the window closes: power off with PATTERN SETTINGS
  still open and the change is lost.
- In a remix that also has USB MIDI TRACKS, a track with a MIDI OUT channel
  sends both: AUDIO MIDI OUT's note, to its `MIDI DEST`, and USB MIDI TRACKS'
  CCs and note, which go to USB MIDI only, on the track's TRIG CHANNEL. A
  retrig sends both again. With `MIDI DEST` on `BOTH` or `USB`, a computer on
  USB MIDI gets both notes. Set the track's `MIDI DEST` to `DIN` and the
  computer gets only USB MIDI TRACKS' note, while the DIN MIDI OUT gets AUDIO
  MIDI OUT's; or set USB MIDI TRACKS' SEND to OFF to keep only AUDIO MIDI
  OUT's.
