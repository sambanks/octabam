# `midi-harmony` — MIDI HARMONY

HARM ON on a MIDI track's NOTE SETUP makes every note the track plays
follow its scale: each white key is a degree, so changing KEY moves the
whole part with it, chords included.

The idea is radiohagen's ([@radiohagen](https://github.com/radiohagen),
#1019); this module is a separate implementation of its core.

How to play it: [the manual's page](../../docs/site/usage/midi-harmony.md).

## Knobs

| page | knob | values | what it does |
|---|---|---|---|
| NOTE SETUP | F: HARM | OFF, ON | OFF: stock. ON: every note follows the scale. Press F to apply. |
| NOTE | NOTE | `1:-1` … `7:9` under HARM | the degree (its white key in C) and its octave |
| NOTE | NOT2-4 | as stock | under HARM each shows the note it plays |

## How it works

- **Where HARM is kept.** NOTE SETUP's encoder F is an empty slot in stock.
  Its byte is the setup record's `+5`, which stock already saves with the
  Part, copies with it and applies to the live record
  ([`docs/firmware/MIDI_TRACKS.md`](../../docs/firmware/MIDI_TRACKS.md)
  section 1). The manifest names the slot, gives it two values, stock's
  boolean widget and a formatter, and sets its enable bit in the NOTE
  page's descriptor ([`docs/firmware/PARAM_PAGES.md`](../../docs/firmware/PARAM_PAGES.md)).
  Stock commits the slot when encoder F is pressed, as it commits CHAN.
- **The trig.** At `0x4009fa2a` stock has built the trig's four notes at
  `fp-4` from the step lane (`a5 + 544`: NOTE, VEL, LEN, NOT2-4, offsets
  around 64) and is about to hand them to the arpeggiator. `hm_seq` reads
  HARM from the live record (`fp-24`, `+0x25`) and, under ON, writes the
  four again: NOTE and NOTE plus each NOT offset, each read as a key in C
  and played on the scale (`hm_play`). The scale is SCALES' for the Part the
  MIDI engine plays (`store_part_midi_context`, `sc_track_ctx`, `sc_mask`).
  A note outside 0..127, a NOT of 0 or a note already played is `0xff`,
  which stock sends as no note. Stock's TRAN and KEY correction then run as
  they do for any trig, and the notes are already in the scale.
- **A scale of seven notes** plays degree for degree, a sharp as the key
  below. Any other plays its note nearest the key, sharps included, the
  lower on a tie, in the key's octave: every note of the scale has a key,
  and pitch never falls as the key rises.
- **CHORDS FACTORY.** It writes and records pitches. On a HARM track it
  asks `hm_key` for the key that plays each one (the scale's nearest note
  for a pitch off the scale), and reads a step back through `hm_sound`.
- **SEQ.** Its fills read the Part's NOTE through `hm_sound` and write NOTE
  locks through `hm_key`, and NOT2-4 as the offset between keys.
- **The pages.** The formatters of NOTE and NOT2-4 read HARM and NOTE from
  the Part the pages show (`0x80000000`, `0x80000003`), and SCALES' scale of
  that track.

harmony.c holds the rules and the formatters; hooks.s the detour and the
register calls to SCALES and STORE. `generate.py` builds
`harmony_unit.s` from both.

## Screens

![NOTE SETUP with HARM ON.](../../docs/site/img/midi-harmony/setup.png)
![The NOTE page with HARM ON.](../../docs/site/img/midi-harmony/note.png)

## Gate

`tools/verify/verify_midi_harmony.py`: the image's routines under Unicorn
against a model and the rules above (every SCALES scale on four tonics and
every note; chords; the formatters; `hm_key` against `hm_sound`), then a
project played under the port whose tracks 1-4 play HARM OFF and ON on
D minor and KEY OFF. `verify_chords` places and records a CHORDS FACTORY
chord on a HARM track.
