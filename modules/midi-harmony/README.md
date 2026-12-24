# `midi-harmony` — MIDI HARMONY

HARM on a MIDI track's NOTE SETUP reads each step's NOTE as a degree of the
track's scale, so changing KEY moves the whole part with it. CHORD also
builds NOT2-4 from steps of the scale.

The idea is radiohagen's ([@radiohagen](https://github.com/radiohagen),
#1019); this module is a separate implementation of its core.

How to play it: [the manual's page](../../docs/site/usage/midi-harmony.md).

## Knobs

| page | knob | values | what it does |
|---|---|---|---|
| NOTE SETUP | F: HARM | OFF, NOTE, CHORD | OFF: stock. NOTE: NOTE is a degree of the scale. CHORD: NOT2-4 count steps of the scale too. Press F to apply. |
| NOTE | NOTE | `1:-1` … `7:9` under HARM | the degree (its white key in C) and its octave |
| NOTE | NOT2-4 | as stock | under CHORD a step of the scale; each shows the note it plays |

## How it works

- **Where HARM is kept.** NOTE SETUP's encoder F is an empty slot in stock.
  Its byte is the setup record's `+5`, which stock already saves with the
  Part, copies with it and applies to the live record
  ([`docs/firmware/MIDI_TRACKS.md`](../../docs/firmware/MIDI_TRACKS.md)
  section 1). The manifest names the slot, gives it three values, stock's
  3-position widget and a formatter, and sets its enable bit in the NOTE
  page's descriptor ([`docs/firmware/PARAM_PAGES.md`](../../docs/firmware/PARAM_PAGES.md)).
  Stock commits the slot when encoder F is pressed, as it commits CHAN.
- **The trig.** At `0x4009fa2a` stock has built the trig's four notes at
  `fp-4` from the step lane (`a5 + 544`: NOTE, VEL, LEN, NOT2-4, offsets
  around 64) and is about to hand them to the arpeggiator. `hm_seq` reads
  HARM from the live record (`fp-24`, `+0x25`) and, under NOTE or CHORD,
  writes the four again. The scale is SCALES' for the Part the MIDI engine
  plays (`store_part_midi_context`, `sc_track_ctx`, `sc_mask`). A note that
  falls outside 0..127, or a CHORD offset of 0, is `0xff`, which stock sends
  as no note. Stock's TRAN and KEY correction then run as they do for any
  trig, and the notes are already in the scale.
- **The pages.** The formatters of NOTE and NOT2-4 read HARM and NOTE from
  the Part the pages show (`0x80000000`, `0x80000003`), and SCALES' scale of
  that track.

harmony.c holds the rules and the formatters; hooks.s the detour and the
register calls to SCALES and STORE. `generate.py` builds
`harmony_unit.s` from both.

## Screens

![NOTE SETUP with HARM at CHORD.](../../docs/site/img/midi-harmony/setup.png)
![The NOTE page under CHORD.](../../docs/site/img/midi-harmony/note.png)

## Gate

`tools/verify/verify_midi_harmony.py`: the image's routines under Unicorn
against a model (every SCALES scale, tonic class and degree; chords under
NOTE and CHORD; the formatters), then a project played under the port whose
tracks 1-4 play HARM OFF, NOTE and CHORD on D minor and KEY OFF.
