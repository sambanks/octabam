# `machine-arp` — MACHINE ARP

NOTE SETUP for WAVE, CX OSC and OCTA-303 tracks: a scale of the track's own, the bank's chord slots, and an arpeggiator the track's own trigs start.

A machine track plays its own notes, so it holds its own note settings: nothing comes from a MIDI track. The
screen is MIDI NOTE SETUP's (`modules/chords`), with the same rows and knobs, plus ARP. Everything on it but CHAN
and the chord slots belongs to the track in one Part.

## The screen

SRC pressed again on the SRC page of a WAVE, CX OSC or OCTA-303 track. UP / DOWN choose the row, the six knobs edit
it as they turn, and NO, or SRC again, closes it.

![The SCALE row.](../../docs/site/img/machine-arp/scale.png)

| encoder | TRACK | SCALE | CHORD n | VOICES | ARP |
|---|---|---|---|---|---|
| A | CHAN | KEY | ROOT | VX1 | CHRD |
| B |  | SCAL (push: the chooser) | TYPE | VX2 |  |
| C |  |  | INV | VX3 | MODE |
| D |  |  | SPRD | VX4 | SPD |
| E |  |  | OCT | BASS | RNGE |
| F |  |  | DEGR | LEAD | NLEN |

| row | knob | values | what it does |
|---|---|---|---|
| TRACK | CHAN | OFF, 1..16 | the MIDI channel that plays the track: PROJECT > MIDI > CHANNELS' setting, for the whole project |
| SCALE | KEY | OFF, C..B, PART | the scale the track's notes move to when they play, the nearest note, ties down; PART follows the Part scale. WAVE starts on PART, CX OSC and OCTA-303 on OFF |
| SCALE | SCAL | SCALES' 52 | the scale; pushed, the chooser, whose FOLLOW PART row sets KEY to PART |
| CHORD, VOICES | | | CHORDS FACTORY's slot editor on the bank's sixteen slots, which the MIDI tracks share |
| ARP | CHRD | UNI..STCK, SL1..SL16 | the chord the arp runs over: WAVE's shapes, then the bank's slots. `--` on a WAVE track, whose arp runs over its own CHRD, locks included |
| ARP | MODE | OFF UP DOWN CYCL RND | the order of the notes |
| ARP | SPD | 1/64..1/1 | the time between notes |
| ARP | RNGE | 1..4 | octaves |
| ARP | NLEN | 1..16 | a note's length in sixteenths of SPD; 16 joins the notes |

![The TRACK row.](../../docs/site/img/machine-arp/track.png)
![The CHORD row.](../../docs/site/img/machine-arp/chord.png)
![The VOICES row.](../../docs/site/img/machine-arp/voices.png)
![The ARP row.](../../docs/site/img/machine-arp/arp.png)
![The ARP row on a WAVE track.](../../docs/site/img/machine-arp/arp-wave.png)

## How the arp plays

- A trig, a key or a MIDI note starts it on the track's own pitch. It runs for the track's **AMP HOLD**: at INF, until
  the next trig, the sequencer's stop, or the end of the key or MIDI note that started it.
- A trig inside a run starts it over. The trig's locks stay for the whole run, and the track's trigs are never held back.
- A chord's note that repeats another an octave up is left out; RNGE adds the octaves.
- Every note moves to the track's KEY, a slot's notes too.
- On a WAVE track with the arp on, a CHORDS trig key runs the arp over its slot, from TUNE.

On the CHORD and VOICES rows a held trig key sounds its slot: as a chord on WAVE, one note after another over the
track's pitch on CX OSC and OCTA-303, which play one voice.

The CHROMATIC keys light the track's scale. On WAVE they are the notes the keys play, from TUNE.

## Saved

With the project in `arp.work` (`arp.strd` at SAVE PROJECT), a STORE client (id 17): eight bytes for each track of each
Part, then the same for each saved Part. Part Save, Reload, Clear, Copy, Paste and undo, and SAVE and RELOAD CUR BANK,
take the settings with the rest of the Part. A project saved without the module plays as it did.

## Limits

- **Kits** do not carry the settings: LOAD KIT leaves the Part's as they are.
- **CHROMATIC keys on CX OSC and OCTA-303 with a Part scale set** are placed on the Part scale first, from its tonic,
  then on the track's own KEY.
- **Locks.** The settings take no step or scene locks. AMP HOLD does, and on WAVE CHRD does.

## How it works

`ar_hook` (`hooks.s`) is a detour at `0x4000d0ae`, between the frame builder, which has written the records with the
locks, the scenes and the LFOs, and the packer, which starts the voices. A note of the arp is the START bit the
machines read (`0x46104d0c` + track) with the AMP command, and an offset on the track's PTCH word every frame. Nothing
goes through stock's trig path.

The clock counts 2^19 units a sequencer step from the tempo and goes on the sequencer's step when it is near it. A
START takes what the frame before worked out for it, and the rest of its work waits for the next frame, away from the
sequencer's own at a step. A note due waits about 2 ms, so a trig due with it comes first. A frame with nothing to do
reads one cache line for the clock and one for each armed track.

WAVE moves its own notes to the scale at each START (`ar_scale`, in place of the Part scale); CX OSC's and OCTA-303's
notes are moved here, on the PTCH word, so slides and LFOs keep their fraction.

`page.c` is a PAGES client. Its CHORD and VOICES rows are CHORDS FACTORY's editor, lent by `ch_host_row` and
`ch_host_draw`; the scales, their order and the chooser are SCALES'.
