WAVE, CX OSC and OCTA-303 tracks have a NOTE SETUP of their own, laid out like [MIDI NOTE SETUP](chords.md). It gives each of these tracks its own scale, the bank's chords, and an arpeggiator that the track's own trigs start.

## Opening it

On a [WAVE](wavecf.md), [CX OSC](cxosc.md) or [OCTA-303](octa303.md) track, press **SRC** to show the SRC page, then press **SRC** again. **UP** and **DOWN** choose a row, and the six knobs edit it as you turn. **NO** or **SRC** closes it.

![The SCALE row on a machine track.](../../img/machine-arp/scale.png)

The scale and the arp belong to the track in the current Part.

## The rows

- **TRACK**: **A CHAN** is the MIDI channel that plays the track. It is the same setting as PROJECT > MIDI > CHANNELS, so it applies to the whole project.
- **SCALE**: **A KEY** and **B SCAL** choose the track's scale. Every note the track plays moves to the nearest note of it. Push **B** for the scale window; its **FOLLOW PART** row puts the track on the [Part scale](scales.md#the-part-scale). A WAVE track follows the Part scale until you change it. CX OSC and OCTA-303 start on OFF.
- **CHORD n** and **VOICES** edit the bank's 16 chord slots, exactly as [on a MIDI track](chords.md#editing-chords-in-note-setup). MIDI and audio tracks share the slots. Hold a trig key to hear its slot: WAVE plays the chord, and CX OSC and OCTA-303 play its notes one after another.
- **ARP** is the arpeggiator.

Changing the scale never changes the notes you wrote. Set KEY back and the line plays as before.

## The arp

![The ARP row.](../../img/machine-arp/arp.png)

| knob | values | what it does |
| --- | --- | --- |
| A CHRD | UNI to STCK, SL1 to SL16 | the chord the arp plays: one of WAVE's 32 shapes, or one of the bank's chord slots |
| C MODE | OFF, UP, DOWN, CYCL, RND | the order of the notes; CYCL goes up and back down |
| D SPD | 1/64 to 1/1 | the time between notes |
| E RNGE | 1 to 4 | how many octaves |
| F NLEN | 1 to 16 | how long each note lasts; 16 joins them |

On a WAVE track the arp plays the chord of the SRC page's CHRD, so CHRD shows `--` here. You can lock CHRD on a step to change the arp's chord there.

1. Turn **MODE** to UP.
2. On CX OSC or OCTA-303, choose a chord with **CHRD**. On UNI the arp repeats the track's own note.
3. Set **HOLD** on the AMP page: it is how long the arp runs. At INF it runs until the next trig.
4. Place a trig, or hold a key in CHROMATIC mode.

Each trig starts the arp again from its own note, and the trig's parameter locks last for the whole run. An arp you start with a key or a MIDI note stops when you let go.

## Saving

The settings are saved with the project. Saving, reloading, clearing, copying and pasting a Part take them along. A [Kit](kits.md) does not carry them. A project saved before this feature plays as it did.
