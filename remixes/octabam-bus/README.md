# octabam-bus

A remix of Octatrack OS 1.40C, built from your own copy of it, that adds a
**delay and reverb bus** on their own stereo returns, three new FX1 effects
(SPECTRUM, CHARACTER, MODULATION), and the
[core modules](../octabam/README.md#the-core-modules) and the extra ColdFire
modules of `octabam` (see `remix.py`). The USB settings are at their defaults
here (TRACKS PRE, MAIN, CUE, MIDI on). The WAVE, OCTA-303 and CX OSC machines are the same three as `octabam`'s.
The 13 stock effects other than DELAY
give up their DSP code to the bus; the FX1 chooser lists NONE and the three
new effects.

- Send each track to delay and reverb with any FX2 effect. T8 stops sending while MASTER TRACK is on.
- Any track's FX2 can be changed to the stock DELAY and back.
- The delay and reverb return into MAIN, or into T8's input with MASTER TRACK on.
- The delay and reverb controls are in the TEMPO window, stored per bank and Part in `auxbus.work`. The next bank write saves changes. Use SAVE PROJECT before powering off to save the bus settings and Kits together.
- Hold a scene and turn a control in TEMPO to lock it to that scene. Push the knob with the scene held to clear it. Scene copy, paste, clear and undo include these locks.

## Sends mixer

Open TEMPO, then press TEMPO again for the mixer page. Each press of
TEMPO switches between the engine controls and the mixer. NO closes the
window. The page is laid out like a parameter page: each knob sits where
its encoder is, DRTN and RRTN on the top row and DEL, REV and TAP
under them. DRTN and RRTN are the delay and reverb return levels (the
engines' WET). LEFT and RIGHT select the track, shown large over
the bars; hold one to keep moving. DEL and REV are that track's sends. The
bars on the left show every track's DEL and REV sends, with the selected
track's number inverted. UP, DOWN and encoder C do nothing on the mixer
page.

| Control | Does |
|---|---|
| LEFT / RIGHT | TRK: the track |
| A / B | DRTN / RRTN: the delay / reverb return (WET) |
| D / E | DEL / REV: the selected track's delay / reverb sends |
| F | TAP: one line per bus, D and R. The arrow leaves before the fader (PRE) or after it (POST). Turning steps through both POST, delay PRE, reverb PRE and both PRE. |

POST follows the MAIN gain, so a muted track sends nothing. PRE keeps
sending with the fader down or the track muted. TAP covers the SEND effect
too. On a track with SEND on FX2, DEL and REV here are SEND's own knobs.
Both start on POST. Turning down a send lets the tail decay.
The mixer levels and tap positions belong to the Part and travel with
its Kit. Edit scene locks on the engine screen.

## Limits

- The original SEND effect in FX2 still feeds the buses pre-fader. Its levels add to the mixer sends. Start with one source per track to avoid doubling a send. The automatic gain stops compensating after eight active sends per bus. Older projects start with all mixer sends at zero.
- A Kit includes the Part's bus settings and scene locks. `octabam` and `octabam-verbs` keep them with the Kit. An image from release 0.7.2 or earlier refuses a `kits.work` that holds bus settings and leaves it untouched, except `octabam-bus` 0.7.1 and 0.7.2.
- An effect this remix lacks is dry: its page is NONE, and the Part keeps the effect and its knobs for the remix that has it.
- Bus settings from an `octabam-bus` project are not imported; the buses start at their defaults.
- A send, tap or engine CC edits the Part that is current when it arrives. One sent as the Part changes goes to the Part that was playing; send it again after the change.

## MIDI control

Enable AUDIO CC IN and open **PROJECT → MIDI → CHANNELS**. Move right
past track 8 to **BUS** beside AUTO CH. Turn LEVEL or use UP and DOWN.
Both buses share one receive setting per project.

- **OFF** disables bus CCs.
- **1–16** selects one channel. New projects and older projects without a
  stored bus channel start on 16.
- **AUTO** listens on every assigned audio track channel and AUTO CH.
  In MIDI mode it skips AUTO CH, even when an audio track shares it.

SAVE PROJECT saves the channel in `auxbus.work` and `auxbus.strd`.
Version 3 reads versions 1 and 2. Earlier BUS2 images refuse version 3.
MIDI SYNC controls program change and clock separately.

| Delay CC | Control | Reverb CC | Control |
|---:|---|---:|---|
| 70 | FDBK | 81 | SIZE |
| 71 | TONE | 82 | SHMR |
| 72 | PING | 83 | SHFT |
| 73 | WET | 84 | WET |
| 74 | MODE | 85 | MODE |
| 75 | SCTR | 86 | TONE |
| 76 | DENS | 87 | DIFF |
| 77 | SIZE | 88 | GATE |
| 78 | PTCH | 89 | DLY |
| 79 | TIME | 90 | TIME |

Send values from 0 to 127. MODE takes 0–2, delay SIZE takes 0–3 and
reverb SHFT takes 0–5. Higher values select the last option. Send MODE
first because changing the delay mode resets some controls. The names
shown in TEMPO depend on the mode.

Engine CCs edit the current Part. Hold a scene on the audio tracks to
write an engine lock. Mixer CCs always edit the Part.

### Mixer CCs

Use the same BUS channel as the engines. Each send takes 0–127.

| Track | T1 | T2 | T3 | T4 | T5 | T6 | T7 | T8 |
|---|---|---|---|---|---|---|---|---|
| DEL | 91 | 92 | 93 | 94 | 95 | 62 | 63 | 13 |
| REV | 2 | 3 | 4 | 5 | 9 | 10 | 11 | 12 |

CC 1 selects both taps. Values 0–3 follow encoder F in order.
Values above 3 select PRE/PRE. CC 40 and 41 on a track's own channel
still address the SEND effect in FX2.

### Controller feedback

Use a dedicated BUS channel for a controller. Some synths use these
CCs for pan, expression or effects. Keep those synths on other channels.

With AUDIO CC OUT set to EXT or INT+EXT, the controller receives the
Part's engine and mixer values on the BUS channel. Changes from panel
turns, incoming CCs and Kit loads share the track feedback rate limit.
Scene movements leave the controller showing the Part's stored values.

OFF stops both directions. AUTO sends on the first enabled audio track
channel that no MIDI track uses. A fixed channel shared with a MIDI
track suppresses feedback.
