# SCALES

One catalogue of scales that every module can use, one scale per Part
that every track follows, a scale chooser of MAIN MENU's size, and the
CHROMATIC trig keys lit with the scale.

- **The catalogue**: 52 scales in 9 families, each a 12-bit mask over the
  semitones above its tonic (IONIAN, written from the tonic up, is
  `1010 1101 0101`: C . D . E F . G . A . B). A scale's ID names it for
  good: a saved ID never changes meaning, a new scale takes the next ID.
- **The chooser**: a window of MAIN MENU's size, drawn as SYSTEM >
  PERSONALIZE is (the band, the title, an icon, five rows, the scroll
  arrows), in two levels: the families, then one family's scales. RIGHT
  or YES enters a family, LEFT goes back to the families, YES picks a
  scale, NO closes it. The scale in use is marked: its short name on its
  family's row, a ticked box on its own row. A module opens it with
  `sc_pick` and gets the ID.
- **The Part scale**: one scale and tonic per bank and Part (`sc_alib`).
  With MACHINE ARP it is set in KITS' LOAD KIT (CHORDS FACTORY draws it: A
  the tonic, B the scale, B pushed the chooser: `sc_pscale_turn`,
  `sc_part_pick`). Without, FUNC + encoder F pushed and released, from any
  track and page, opens the chooser on it (title `PART` and the tonic, a
  first row OFF, encoder F turns the tonic). Every track follows it: the MIDI tracks that have no
  scale of their own, [SCALE QUANTIZER](../quantizer/README.md)'s snaps
  (its `SCALE_AT` accessor answers the Part scale; its SCALE / ROOT bytes are
  kept equal to it), WAVE, CX OSC and OCTA-303's keys through `SCALE_AT`,
  CHORDS FACTORY through `sc_track`. A Kit ([KITS](../kits/README.md))
  carries it.
- **ARP SETUP's KEY** (a MIDI track, FUNC + AMP, encoder F) gives the track
  a scale of its own. It reads `PART` while the track follows. Turned: the
  tonic (OFF, C .. B), one a detent, the scale kept (a following track
  starts from the Part scale's); no quick edit: a turn with F pushed is one
  step too. Pressed and released without a turn: the chooser, with a first
  row FOLLOW PART. The sequencer's and the arpeggiator's notes snap to the
  scale (nearest note, ties downward); beside CHORDS FACTORY a chord step
  (its NOT2-4 not all 64) plays as written, on any KEY, stock's Major /
  Minor included (without it, a chord step snaps as any). The field shows
  the tonic and the scale's short name (`C#` `PHRD`).
- **NOTE SETUP**, beside CHORDS FACTORY (which draws the row), has the
  track's place in the Part scale (`sc_track_follow`) and HARM: SCAL (D) and
  HARM (F) on its CHORD row with MACHINE ARP; without it a SCALE row, the
  Part's KEY (A) and SCAL (B, pushed the chooser), FOLW (C) and HARM (F).
- **A track off the scale** (MACHINE ARP): an audio track's keys and snaps
  pass as they are (`sc_part_mask` asks `ar_ui_off`). A following MIDI track
  with `AR_F_STAY`, which new Parts have, keeps its placed notes when the
  scale changes (`sc_output`).
- **The CHROMATIC keys** light the track's scale in stock's colours: the
  tonic yellow, the scale's other notes red, the rest dark. On a MIDI
  track key 1 is C, as stock's keyboard is; on an audio track the Part
  scale, key 1 = the tonic, as SCALE QUANTIZER's keyboard plays.

- **HARM** (a MIDI track's NOTE SETUP, encoder F) makes every note the
  track plays follow its scale: [below](#harm).

OFF keeps stock's C major. `Kind.CF_PATCH`: two DRAM units (`scales.s`,
and HARM's `harmony_unit.s`), five detours (six beside SCALE QUANTIZER),
five pokes and six pointers.

| family | scales (ID, short name) |
| --- | --- |
| MAJOR | 1 IONIAN (MAJOR) `MAJ`, 2 DORIAN `DOR`, 3 PHRYGIAN `PHR`, 4 LYDIAN `LYD`, 5 MIXOLYDIAN `MIX`, 6 AEOLIAN (MINOR) `MIN`, 7 LOCRIAN `LOC` |
| MELODIC MINOR | 8 MELODIC MINOR `MMIN`, 9 DORIAN b2 `DOb2`, 10 LYDIAN AUGMENTED `LYD+`, 11 LYDIAN DOMINANT `LYDD`, 12 MIXOLYDIAN b6 `MXb6`, 13 LOCRIAN #2 `LC#2`, 14 SUPERLOCRIAN `ALT` (the altered scale) |
| HARMONIC MINOR | 15 HARMONIC MINOR `HMIN`, 16 LOCRIAN #6 `LC#6`, 17 IONIAN #5 `IO#5`, 18 DORIAN #4 `DO#4`, 19 PHRYGIAN DOMINANT `PHRD`, 20 LYDIAN #2 `LY#2`, 21 ALTERED bb7 `ALT7` |
| HARMONIC MAJOR | 22 HARMONIC MAJOR `HMAJ`, 23 DORIAN b5 `DOb5`, 24 PHRYGIAN b4 `PHb4`, 25 LYDIAN b3 `LYb3`, 26 MIXOLYDIAN b2 `MXb2`, 27 LYDIAN AUG #2 `LA#2`, 28 LOCRIAN bb7 `LCb7` |
| DOUBLE HARMONIC | 29 DOUBLE HARMONIC `DHAR`, 30 LYDIAN #2 #6 `L#26`, 31 ULTRAPHRYGIAN `UPHR`, 32 HUNGARIAN MINOR `HUNG`, 33 ORIENTAL `ORNT`, 34 IONIAN #2 #5 `I#25`, 35 LOCRIAN bb3 bb7 `LC37` |
| PENTATONIC | 36 MAJOR PENTATONIC `PMAJ`, 37 EGYPTIAN `EGYP`, 38 MAN GONG `MGNG`, 39 RITUSEN `RITU`, 40 MINOR PENTATONIC `PMIN` |
| BLUES | 41 BLUES `BLUS`, 42 MAJOR BLUES `BMAJ` |
| JAPANESE | 43 HIRAJOSHI `HIRA`, 44 IN-SEN `INSN`, 45 IWATO `IWAT`, 46 KUMOI `KUMO`, 47 PELOG `PELG` |
| SYMMETRIC | 48 WHOLE TONE `WHOL`, 49 DIMINISHED W-H `DWH`, 50 DIMINISHED H-W `DHW`, 51 AUGMENTED `AUG`, 52 CHROMATIC `CHRM` |

A family with modes lists them in the order of its parent scale's degrees.
SCALE QUANTIZER's 24 scales are all in the catalogue.

**IDs.** A scale's ID is what a project keeps (`scales.work`) and what
other modules name it by, so a published ID never changes meaning and is
never reused; a name can still be corrected, nothing stores it. IDs
1..127 are the catalogue's: a new scale takes the next one. IDs 128..254
are kept for scales a module declares (none yet); 0 (the KEY's own mode)
and 255 are never a scale. The chooser's rows come from `sc_order`, each
family's IDs in turn, not from the IDs, so a scale added later can join
any family at any row.

## Service

For other modules: register calls, d0-d1 / a0-a1 scratch, the rest kept.

| entry | input | result |
| --- | --- | --- |
| `sc_count` | | d0 = the number of IDs (52) |
| `sc_mask` | d0 ID | d0 = its mask (bit d = d semitones above the tonic), 0 for no such ID |
| `sc_name` | d0 ID | a0 = its name, as the chooser lists it; d0 = 0 for no such ID |
| `sc_short` | d0 ID | a0 = its 4-character name (NUL-padded), d0 = 0 for no such ID |
| `sc_family` | d0 ID | d0 = its family 0..8, -1 for no such ID |
| `sc_snap` | d0 note 0..127, d1 = ID << 4 \| tonic | d0 = the nearest note of the scale, ties downward; every other register kept |
| `sc_track` | d0 MIDI track 0..7 | d0 = ID << 4 \| tonic of its scale (the Part scale while it follows), -1 for OFF |
| `sc_part` | d1 a STORE context (bank * 4 + Part, 0..63) | d0 = ID << 4 \| tonic of that Part's scale, -1 for OFF |
| `sc_part_mask` | | d0 = the UI Part's scale's pitch classes on its tonic (bit k = pitch class k from C), 0 for OFF; every register but d0 / a0 kept (`SCALE_AT`'s contract) |
| `sc_follows` | d0 MIDI track, d1 a STORE context | d0 = 1 when the track follows the Part scale; d1 kept |
| `sc_audio` | d1 a STORE context | d0 = ID << 4 \| tonic of `sc_alib`'s entry, -1 for OFF |
| `sc_audio_mask` | d1 a STORE context | d0 = that entry's pitch classes on its tonic, 0 for OFF |
| `sc_audio_set` | d0 = ID << 4 \| tonic, or -1 for OFF; d1 a STORE context | d0 = 0 and `scales.work` due; -1 and nothing written for a context past 63 or an ID or tonic that is none |
| `sc_kit_put` / `sc_kit_get` | a0 a KITS record, d1 a STORE context | the context's Part scale into the record's reserved bytes +12..+15 (`S`, ID, tonic, 0) / from them when they hold one; every register kept |
| `sc_keyboard` | C call: track, first note, green mask (bit k = key k) | the sixteen trig LEDs as a keyboard from that note (key k sounds it + k), the CHROMATIC keys' colours for the track's scale, a masked key green (the caller's notes: CHORDS FACTORY's chord while FUNC types it); d0 = 1, or 0 and nothing drawn on KEY OFF; d2-d7 / a2-a6 kept |
| `sc_pick` | d0 the ID shown first, a0 the routine to call | the chooser (UI task only); a0 is called with the chosen ID in d0, as a C routine |
| `sc_pick_mode` | as `sc_pick`, d1 the mode: 0 plain, 1 the Part's (OFF row, encoder F the tonic), 2 a track's (FOLLOW PART row) | the extra row gives the routine ID 0 |

A module that needs a scale asks here rather than carrying its own table,
and one that lets the player choose a scale calls `sc_pick` rather than
drawing its own list. A module's new scales come here: the catalogue's
next IDs, or later IDs from 128 that the module declares.

## A MIDI track's scale

The KEY (setup record `+0x11`) keeps what stock (1..24: 12 tonics x Major /
Minor) and [MIDI SCALES](../midi-scales/README.md) (25..84: Dorian,
Phrygian, Lydian, Mixolydian and Locrian per tonic) wrote, so a project
saved with either plays the same. The KEY is stored as stock's ARP SETUP
writer stores it (`0x4007a3ea..`): the Part byte, the CS1 mirror, the four
unsaved flags, `0x40027e00`, the live byte.

A scale outside the seven diatonic modes keeps its ID in `sc_lib`, one
byte per bank, Part and MIDI track (512 bytes), saved with the project in
`scales.work`; the KEY then holds the tonic in Major or Minor (Minor when
the scale has a minor third and no major one), which is what stock plays
for it. The native setup record has no byte to spare: its four setup
pages' empty slots (NOTE SETUP D and F, ARP SETUP A, B, D and E, CTRL1
SETUP A and B, read from the pages drawn under the port) are MIDI FOLLOW's
and radiohagen's MIDI Harmony's (`modules/store/parts.py`), but for NOTE
SETUP F, which is HARM's byte (below). SCALES writes no native byte
beyond the KEY and HARM.

**The ID holds while the KEY agrees with it**: KEY OFF (the ID waits for a
tonic), or the Major or Minor that stands for it, on any tonic. A KEY
changed another way (a Part reload or paste, a KEY turned on stock, a
MIDI SCALES mode) gives the KEY's own mode back, so `sc_lib` never plays
a scale the Part no longer asks for.

**Which Part.** The playing notes use the Part the MIDI engine plays
(`store_part_midi_context`), the KEY field, the chooser and the keys the
Part the UI edits (`store_part_ui_context`); the KEY is read through
STORE (`store_part_midi_key`). SCALES is registered as a STORE Part client
with the MIDI setup window to read and no byte to write.

**Follow or own** (`sc_own`, a word per bank and Part): bit t = MIDI track
t has its own scale, bit 15 = the tracks' bits are set, bit 14 = the Part
scale is set. A Part without bit 15 (a file older than version 3, or none)
gives a track its own scale when its KEY is not OFF, which is what it played
before; the first change to a track's state sets the eight bits from the
KEYs. A Part without bit 14 answers SCALE QUANTIZER's SCALE and ROOT; the
quantizer reads project.work's `#SEQUENCER_SCALE` / `#SEQUENCER_ROOT` after
the banks. `sc_migrate` writes that answer into every such Part before a
Part scale is written (a pick, a Kit, Part Clear) and at SAVE PROJECT, never
at the bank writer, which stock runs in the background after a load and
before the quantizer's read. A new project: every track following, no Part
scale set. Part Clear: that Part's scale OFF, every track following.

**scales.work** (a STORE client, `modules/store`): a 16-byte header
(`SCLS`, version 3, length 768, the CRC-32 of what follows) then `sc_lib`
(512 bytes), `sc_alib` (128 bytes: bank * 4 + Part, then the Part scale's
ID and tonic) and `sc_own` (128 bytes), beside the bank files. Versions 1
(`sc_lib` alone) and 2 (no `sc_own`) still read, what they lack as 0, and
the next write makes it version 3; an older build refuses a version 3 file.
Written by the bank writer and before the project store when anything
changed; `scales.strd` is its copy at the project store, copied back at a
project reload. A load of every bank reads every bank, a masked load those
banks. A file that is not version 1, 2 or 3 or fails its CRC is refused:
STORE's prompt (client 6, SCALES NOT LOADED), never written over unless the
answer says so.

## How

| site | what |
| --- | --- |
| `0x400442e2` (12 bytes: `clrl %d5; clrl %d4; clrl %d6; lea 0x400135b0,%a3`) | the trig-LED pass's CHROMATIC branch: `kl_chromatic` |
| `0x40056ab8` (6 bytes: `tstl 0x460d1e4c`) | the UI task's per-tick routine: `kl_tick` (the choosers' push, SCALE QUANTIZER's SCALE / ROOT, the load's migration, the LED refresh) |
| `0x4007a3e2` (8 bytes: `moveq #5,%d1; cmpl %d0,%d1; bnew 0x4007a4cc`) | ARP SETUP's encoder handler: `sc_encoder`, encoder F |
| `0x4009fb58` (6 bytes: `tstl %fp@(-64); bles 0x4009fb80`) | stock's output quantization: `sc_output` |
| poke `0x400d4096` 25 -> 85 | ARP SETUP KEY's value count |
| pointer `0x400d40c6` `0x4003b790` -> `sc_format` | ARP SETUP KEY's formatter |
| `0x400d2ca8` (beside SCALE QUANTIZER: its `SCALE_AT`, whose stub unit the quantizer leaves out) | `jmp sc_part_mask` |

The encoder and output sites and the poke are MIDI SCALES' own, which
SCALES takes over (it reads MIDI SCALES' values and plays its modes).

**The push.** Stock does nothing on encoder F's push in ARP SETUP, and its
FUNC key map has no encoder-push record. `kl_tick` watches the push
switch's key record (code `0x3d`, `0x46c7d8de + 0x10 + code * 0x18`, as
CXOSC reads it) and FUNC (`0x46c7dd26`) at the push. A release with no
list, dialog or text editor open (`0x460e5e30`, `0x460e5cd0`, `0x460e7612`)
opens the Part's chooser when FUNC was held (nothing with MACHINE ARP), else, ARP SETUP open
(`0x400cfebe` nonzero) in MIDI mode with no F turn since the push (stock's
quick edit turns with the knob pushed), the track's; from the UI task.

**SCALE QUANTIZER's bytes.** Each tick, once the UI Part's scale is set,
`kl_tick` writes SCALE (`0x100b14ec`: the quantizer's number for the ID,
MAJOR's for a scale it has not, 0 for OFF) and ROOT (`0x100b14ee`: the
tonic), which its code reads as on / off and as key 1. Its project.work
lines then carry the Part scale to an image without SCALES.

**The chooser** is STEMS's window recipe (`docs/firmware/MAINMENU.md`
section 5): `0x4005829c(118, 64, -1, 0, 5, sc_close)`, its own key layer
pushed (`0x40031494`: UP, DOWN, LEFT, RIGHT, YES, NO), and each key ends
in `sc_draw`, which draws as MAIN MENU draws PERSONALIZE: MAIN MENU's band
(`<set>/<project>`), the inside cleared, the title right-aligned (SCALES,
or the family), the icon, a rule, five rows from the top row with the
cursor's inverted from x 3 to 107, the scroll arrows. NO and a pick
destroy the window (`0x40055db4`) and pop the layer. A level's rows are a
run of one table of name pointers, so nothing is built at run time.

**The turn.** `sc_encoder` maps the KEY to an ordinal (OFF, C .. B), adds
stock's detent accumulator's step (`0x40032510(5, movement, 1024)`, four
counts a step, one step a report, as MIDI SCALES does), and gives stock's
store the change in d5. The mode is kept; from OFF it is `sc_lib`'s
scale's (Major for none).

**The output.** `sc_output` snaps the note at `(a2)` for track d7 to the
Part scale when the track follows it (OFF: as written), and to its own
scale when that is one stock does not play (MIDI SCALES' modes, `sc_lib`'s
IDs); a track's own Major / Minor and OFF go to stock's own path.

**The keys.** `kl_chromatic` asks `kl_source` for the current track's
(`0x80000000`) scale and sets the 32 levels and bits as stock's loop does,
then goes where stock goes after the 16th key (`0x400444f4`, d3 = 0);
without an answer stock's loop runs. Stock runs the pass when a key or a
mode change asks the LED dispatcher (`0x4007e998(slot)`), not when a KEY,
a SCALE or a ROOT is turned, so `kl_tick`, in CHROMATIC, asks `kl_source`
each tick and calls `0x4007e998(0)` when the answer differs from the one
the keys show.

## Sources

The keys ask one question; the answers are chosen at build time
(`remix.inc`, `manifest._sources`).

| entry | input | result in d0 |
| --- | --- | --- |
| `kl_source` | d0 = track 0..7, d1 = 0 audio / 1 MIDI | `mask << 8 \| key1 << 4 \| tonic`: mask bit p = pitch class p is in the scale, key1 = the pitch class trig key 1 sounds, tonic = the scale's (C = 0 .. B = 11); or -1: stock's keyboard |

| side | in the remix | the source |
| --- | --- | --- |
| MIDI | always | `sc_track`: the Part scale, or the KEY and `sc_lib`; key 1 = C |
| audio | always | `sc_part` on the Part the UI edits (`store_part_ui_context`), key 1 sounds the tonic (SCALE QUANTIZER's keyboard plays ROOT on key 1); OFF: stock's keyboard |

A module that knows a track's scale answers here instead of drawing LEDs
of its own: one more `HAVE_<NAME>` in `_sources` and its branch in
`kl_source`, calling the module's own routine.

## Guards

- **Every table index is checked.** An ID outside 1..52 is refused by
  every service entry; a KEY past 84 or 0 is OFF; an ID in `sc_lib` past
  52, or one the KEY does not agree with, means the KEY's own mode.
- **Stock's scales stay stock's.** KEY 1..24 with no ID goes to stock's
  output path, as without the module.
- **The push is only a press.** In ARP SETUP a push with a turn is stock's
  quick edit; nothing opens over the chooser, stock's list window, a dialog
  or a text editor; without FUNC, nothing opens outside ARP SETUP on a MIDI
  track.
- **No native byte but the KEY.** The setup record's other bytes are
  stock's or other modules' (`+0x12` is radiohagen's MIDI Harmony's); the gate checks
  every chooser run leaves `+0x12` as the project had it. On stock, a
  track with an ID plays the KEY's Major or Minor, and stock leaves
  `scales.work` alone.
- **Only the CHROMATIC branch.** The other trig modes, the running light
  and every other LED are untouched.

## Conflicts

MIDI SCALES, declared: both own ARP SETUP's KEY (the same encoder and
output detours and poke). SCALES reads MIDI SCALES' KEY values and plays
its modes, so a project made with MIDI SCALES keeps its scales.
BLACKPYRAMIDS_303 detours the trig-LED pass at `0x40044006`, a different
span.

SCALE QUANTIZER as pinned (v2.9) does not snap MIDI tracks' notes. Its
author's later line does, at `0x4009fb80` (timhastie, #980), where
`sc_output` (`0x4009fb58`) ends: with that line in the same image,
SCALES' scale applies first and SCALE QUANTIZER's SCALE / ROOT after it,
the order SCALE QUANTIZER documents for stock's KEY. Inferred from the
two sites; not run until that line is pinned.

## HARM

HARM ON on a MIDI track's NOTE SETUP makes every note the track plays
follow its scale: each white key is a degree, so changing KEY moves the
whole part with it, chords included. The idea is radiohagen's
([@radiohagen](https://github.com/radiohagen), #1019); this is a separate
implementation of its core, by [Sam Banks](https://github.com/sambanks).
How to play it: [the manual](../../docs/site/usage/scales.md#notes-follow-the-scale-harm).

| page | knob | values | what it does |
|---|---|---|---|
| NOTE SETUP beside CHORDS FACTORY, CHORD row (SCALE without MACHINE ARP) | F: HARM | OFF, ON | OFF: stock. ON: every note follows the scale. Applies as it turns. |
| NOTE SETUP without CHORDS FACTORY | F: HARM | OFF, ON | the same; press F to apply |
| NOTE | NOTE | `1:-1` … `7:9` under HARM | the degree (its white key in C) and its octave |
| NOTE | NOT2-4 | as stock | under HARM each shows the note it plays |

- **Where HARM is kept.** NOTE SETUP's encoder F is an empty slot in stock.
  Its byte is the setup record's `+5`, which stock already saves with the
  Part, copies with it and applies to the live record
  ([`docs/firmware/MIDI_TRACKS.md`](../../docs/firmware/MIDI_TRACKS.md)
  section 1). The manifest names the slot, gives it two values, stock's
  boolean widget and a formatter, and sets its enable bit in the NOTE
  page's descriptor ([`docs/firmware/PARAM_PAGES.md`](../../docs/firmware/PARAM_PAGES.md)).
  Stock commits the slot when encoder F is pressed, as it commits CHAN.
  Beside CHORDS FACTORY the enable bit stays stock's (F empty on the TRACK
  row) and its CHORD or SCALE row writes the byte, and slot F's staged long
  `0x460d5cc8`, since YES on the TRACK row stores all six.
- **The trig.** At `0x4009fa2a` stock has built the trig's four notes at
  `fp-4` from the step lane (`a5 + 544`: NOTE, VEL, LEN, NOT2-4, offsets
  around 64) and is about to hand them to the arpeggiator. `hm_seq` reads
  HARM from the live record (`fp-24`, `+0x25`) and, under ON, writes the
  four again: NOTE and NOTE plus each NOT offset, each read as a key in C
  and played on the scale (`hm_play`). The scale is the track's for the
  Part the MIDI engine plays (`store_part_midi_context`, `sc_track_ctx`,
  `sc_mask`). A note outside 0..127, a NOT of 0 or a note already played
  is `0xff`, which stock sends as no note. Stock's TRAN and KEY correction
  then run as they do for any trig, and the notes are already in the scale.
- **A scale of seven notes** plays degree for degree, a sharp as the key
  below. Any other plays its note nearest the key, sharps included, the
  lower on a tie, in the key's octave: every note of the scale has a key,
  and pitch never falls as the key rises.
- **CHORDS FACTORY** writes and records pitches. On a HARM track it asks
  `hm_key` for the key that plays each one (the scale's nearest note for a
  pitch off the scale), and reads a step back through `hm_sound`.
- **SEQ.** Its fills read the Part's NOTE through `hm_sound` and write NOTE
  locks through `hm_key`, and NOT2-4 as the offset between keys.
- **The pages.** The formatters of NOTE and NOT2-4 read HARM and NOTE from
  the Part the pages show (`0x80000000`, `0x80000003`), and the track's
  scale.
- **For other modules**: `hm_play(key, scale)`, `hm_scale_play(t)`,
  `hm_key(t, pitch)` and `hm_sound(t, key)` are C functions (arguments on
  the stack; d0-d1 and a0-a1 clobbered). A module beside SCALES tests for
  `SCALES` in the remix, as CHORDS FACTORY and SEQ set `HAVE_HARM`.

`harmony.c` holds the rules and the formatters; `harmony_hooks.s` the
detour and the register calls to SCALES and STORE. `generate.py` builds
`harmony_unit.s` from both.

![The Part's scale in LOAD KIT.](../../docs/site/img/kits/scale.png)
![The NOTE page with HARM ON.](../../docs/site/img/scales/harm-note.png)

`tools/verify/verify_scales_harm.py`: the image's routines under Unicorn
against a model and the rules above (every scale on four tonics and every
note; chords; the formatters; `hm_key` against `hm_sound`), then a project
played under the port whose tracks 1-4 play HARM OFF and ON on D minor and
KEY OFF. `verify_chords` places and records a CHORDS FACTORY chord on a
HARM track.
