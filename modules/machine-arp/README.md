# `machine-arp` — MACHINE ARP

A chord and an arpeggiator for WAVE, CX OSC and OCTA-303 tracks, on AMP SETUP, and each audio track's choice to play in the Part's scale or not.

A machine track plays its own notes, so it holds its own chord and arp: nothing comes from a MIDI track. The scale is
the Part's (`modules/scales`), one for all its tracks. The module also keeps, for `modules/chords`, the chord of each
MIDI track and a Part's sixteen saved chords, so a Kit carries all of it.

## The screen

FUNC + AMP on an audio track: AMP SETUP, with a list where stock has a picture, as MIDI NOTE SETUP's. UP / DOWN choose
the row and the knobs edit it as they turn. A track of another kind keeps stock's page alone.

| row | on | knobs |
|---|---|---|
| AMP | FLEX, STATIC, the three machines | stock's page |
| CHORD | the three machines | A SHPE, B STYL, C BASS, D SCAL (CHORDS FACTORY's row, `ch_row_draw`) |
| ARP | the three machines | A TRAN, B LTCH, C MODE, D SPD, E RNGE, F NLEN |
| SCALE | FLEX, STATIC | D SCAL |

| knob | values | what it does |
|---|---|---|
| SHPE STYL BASS | [CHORDS FACTORY](../chords/README.md#a-chord) | the chord the track plays: at once on WAVE while its CHRD is TRCK, through the arp on CX OSC and OCTA-303 |
| SCAL | KIT, OFF | whether the track plays in the Part's scale |
| TRAN | -24..+24 | semitones over the note, to the scale's nearest where the track follows it; turned while the arp runs, from its next note |
| LTCH | OFF, ON | a key let go plays on until the same key again, or another |
| MODE | OFF UP DOWN CYCL RND | the order of the notes |
| SPD | 1/64..1/1 | the time between notes |
| RNGE | 1..4 | octaves |
| NLEN | 1..16 | a note's length in sixteenths of SPD; 16 joins the notes |

![The CHORD row.](../../docs/site/img/machine-arp/chord.png)
![The ARP row.](../../docs/site/img/machine-arp/arp.png)
![The CHORD row on a WAVE track whose SRC page has a chord of its own.](../../docs/site/img/machine-arp/chord-src.png)
![The SCALE row on a FLEX track.](../../docs/site/img/machine-arp/scale.png)

## How the arp plays

- A trig, a key or a MIDI note starts it on the track's own pitch. It runs for the track's **AMP HOLD**: at INF, until
  the next trig, the sequencer's stop, or the end of the key or MIDI note that started it. With LTCH a key's run goes
  on after the key.
- A trig inside a run starts it over. The trig's locks stay for the whole run, and the track's trigs are never held back.
- A chord's note that repeats another an octave up is left out; RNGE adds the octaves.
- The chord is built from the Part's scale on the note played. A WAVE track with a CHRD of its own runs over that, locks
  included.
- In CHORDS (trig mode 2) the arp runs over the saved chord. CX OSC and OCTA-303, which play one voice, run it with
  MODE OFF too, upwards.

## Placed notes and the scale

A key's note goes to the scale as it is played (`ar_key`). WAVE also moves a note to the scale at its START, as it did
before the module, unless the track leaves its placed notes put (`AR_F_STAY`). Tracks, Parts and projects that start new
do; a project from before has no flag, so it sounds the same.

## Saved

With the project in `arp.work` (`arp.strd` at SAVE PROJECT), a STORE client (id 17): 324 bytes for each Part
(`ArPart`, `arp.h`: eight bytes an audio track, four a MIDI track, the sixteen saved chords), then the same for each
saved Part. Part Save, Reload, Clear, Copy, Paste and undo, and SAVE and RELOAD CUR BANK, take them with the rest of the
Part, and a [Kit](../kits/README.md)'s record holds the same 324 bytes. A Part with no saved chords of its own plays its
bank's (`chords.work`) until one is edited. Version 1 of the file, eight bytes a machine track, is read into it; the
scale of its own a track had there is dropped.

## Limits

- **Locks.** The settings take no step or scene locks. AMP HOLD does, and on WAVE CHRD does.
- **A saved chord recorded on CX OSC or OCTA-303** leaves its bass on the step.

## How it works

`ar_hook` (`hooks.s`) is a detour at `0x4000d0ae`, between the frame builder, which has written the records with the
locks, the scenes and the LFOs, and the packer, which starts the voices. A note of the arp is the START bit the
machines read (`0x46104d0c` + track) with the AMP command, and an offset on the track's PTCH word every frame. Nothing
goes through stock's trig path.

The clock counts 2^19 units a sequencer step from the tempo and goes on the sequencer's step when it is near it. A
START takes what the frame before worked out for it, and the rest of its work waits for the next frame, away from the
sequencer's own at a step. A note due waits about 2 ms, so a trig due with it comes first. A frame with nothing to do
reads one cache line for the clock and one for each armed track.

`ar_key_hook` (`0x4004fc84`) takes an audio track's CHROMATIC and CHORDS keys, for the scale and LTCH. AMP SETUP's open
(`0x40059d78`), close (`0x40056880`) and draw (`0x40036794`) are detoured for the list; its rows are CHORDS FACTORY's,
lent by `ch_host_row`. `0x4006d754` is the close of KITS' lists, where CHORDS FACTORY lets go of EDIT KIT.
