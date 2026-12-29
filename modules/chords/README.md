# CHORDS FACTORY

Chords for the MIDI tracks and for WAVE, CX OSC and OCTA-303: a chord for each
track, and sixteen saved chords on the trig keys. A chord is a shape on a
note of the scale, in a style, with a bass. At most four voices: one MIDI
trig's NOTE and NOT2-4.

Where things are depends on MACHINE ARP, which keeps them per Part (and per
Kit):

| | with MACHINE ARP | without |
| --- | --- | --- |
| the sixteen saved chords | a Part's own, edited in KITS' LOAD KIT; `arp.work` | a bank's, edited on MIDI NOTE SETUP's CHORD 01 row; `chords.work` (a STORE client) |
| a track's chord | MIDI NOTE SETUP's CHORD row, AMP SETUP's on the three machines | none |
| the scale | LOAD KIT | MIDI NOTE SETUP's SCALE row, or FUNC + push F |

A Part with no saved chords of its own plays its bank's.

## A chord

| setting | values | |
| --- | --- | --- |
| SHPE | OFF, 135, 1357, 1359, 15, 125, 145, 1356, 1379, 1457 | the scale's notes, by their place over the chord's root. In a scale of five to nine notes |
| | OFF, MAJ, MIN, 7, MAJ7, MIN7, HDIM, DIM, DIM7, AUG, SUS2, SUS4, 7SU4, 6, MIN6, ADD9, MAD9, MMA7, 9, MIN9, MAJ9, 5 | without one |
| STYL | ROOT, CNTR, SPRD | the root lowest and close; centred round it; every other note an octave up |
| BASS | OFF, -1, -2, -3 | the root one to three octaves down as well (four notes: instead of one) |

One number holds both kinds of shape (`chords.h`), and `ch_shape_as` gives
the nearest of the other kind, so a chord stays one when the scale goes.

## A track's chord

SHPE, STYL, BASS on A-C, SCAL on D (KIT: the track plays in the Part's scale;
OFF: not; KEY on a MIDI track with a KEY of its own on ARP SETUP), and on a
MIDI track HARM on F. Under the list, the chord on the scale's tonic. A MIDI
track's CHROMATIC key plays it (`ch_midi_key_hook`), the arpeggiator takes
its notes as keys held, and live recording records them. Notes on steps do
not change.

## The saved chords

![CHORD FACTORY in LOAD KIT.](../../docs/site/img/chords/factory.png)

SHPE, STYL, BASS on A-C, D DEGR (the scale's degree the chord stands on;
ROOT without a scale), E OCT. The row of boxes is the sixteen: filled when it
holds a chord, the one edited underlined; under it the chord on two octaves
of keys. With MACHINE ARP it is a second screen of LOAD KIT: PART opens the
list with the Part's KEY and SCAL beside it (A, B; B pushed, SCALES' chooser)
while the cursor is on the loaded Kit, RIGHT goes to CHORD FACTORY and LEFT
back. KITS calls `ch_km_*`.

- A trig key chooses its chord and sounds it while held. UP / DOWN step.
- FUNC held, the trig keys are a keyboard from the chord's C (key 1 = C): a
  key adds or removes its note, and SHPE reads USER. They light as that
  keyboard: the chord green and, with SCALES, the scale in its CHROMATIC
  colours (`sc_keyboard`).
- YES with all sixteen empty: a triad on each degree and the first again an
  octave up, then their sevenths. C major without a scale.
- FUNC + YES: the chord last played on a track.

A saved chord keeps its notes when the scale changes. SRC pressed again on
MIDI NOTE opens nothing, as on stock.

## The trig mode

CHORDS is a MIDI trig mode (FUNC + DOWN's list: TRACKS, CHROMATIC, CHORDS,
QUICK MUTE; mode 2, which is SLOTS on the audio tracks). The trig keys
play the saved chords through stock's CHROMATIC note, one call per voice,
so the arpeggiator and the KEY take the chord as keys held. LEDs: green
for a slot that holds a chord, yellow while held.

A key plays its chord as built at the keys' octave 3, the CHROMATIC
keyboard's power-up octave (MIDI's `0x400beba2`, shown as the word minus 1).
FUNC + LEFT / RIGHT steps that octave in CHORDS as in CHROMATIC
(`0x400458a0`'s trig mode tests), and each step moves the whole progression
by 12 semitones, its spacing kept; a note past 0..127 is left out. Live
recording records the notes as played.

The trig mode box on the main screen shows `n/16`, CHROMATIC's octave column
(its keyboard picture with the keys cleared, the octave printed as
CHROMATIC prints it) and the chord last played's name. In GRID RECORDING,
while a trig is held, it shows that step's chord instead (from its slot, or
from its notes when no slot holds it); a step with no chord shows no name.

On a WAVE track (WAVE CF, when it plays CHORDS' chords: it defines
`wcf_chords_api` and asks `ch_wave_chord` for a chord key's notes at its
START), trig mode 2 is CHORDS instead of SLOTS: the same keys, LEDs, box,
octave (the WAVE keyboard's) and chooser. A chord step there is two locks,
TUNE (the bass) and CHRD 32 + slot (WAVE's SL1..SL16); live recording writes
both on the recorded step. Without such a WAVE CF in the image, a FLEX or
STATIC track's mode 2 stays SLOTS. With MACHINE ARP, CX OSC and OCTA-303
tracks have the mode too, and run the chord as an arpeggio (`ar_chord_key`);
the chooser serves MIDI and WAVE tracks.

CHORDS stays chosen over a power cycle. Stock forgets the trig mode at
power-up (it comes back in TRACKS); CHORDS keeps four bytes of battery RAM
(`0x100f859c`) that say whether the MIDI tracks' trig mode is CHORDS, and
puts it back at the first display tick after the boot.

A chord goes on a trig by live recording (one trig: NOTE and NOT2-4) or,
in GRID RECORDING, with trigs held and **UP**: a chooser of MAIN MENU's
size lists the saved chords (UP / DOWN, heard; YES places it on the held
trigs, NO closes it). Beside SCALES a chord step plays as written
(SCALES' `HAVE_CHORDS`). On a track with SCALES' HARM ON, both write
and record the keys that play the chord (`hm_key`; `ch_harm_key` in
hooks.s), and the box reads a step back through `hm_sound`.

## Detours and pokes

| site | | |
| --- | --- | --- |
| `0x400359fa` | `ch_lbl_list` | the trig modes' list: mode 2 named CHORDS in MIDI mode and on a WAVE track |
| `0x40036046` | `ch_lbl_bar` | the trig mode's name on the screen |
| `0x40050294` | `ch_mode_key` | the trig key handler's mode 2: a slot's chord in MIDI mode and on a WAVE track, SLOTS on the other audio tracks |
| `0x400441f6` | `ch_mode_led` | the trig LED pass's mode 2: the slots' LEDs in MIDI mode and on a WAVE track |
| `0x40044006` | `ch_kbd_pass` | the LED pass's trig mode test: the keyboard while the page types notes |
| `0x40035f92` | `ch_box_head` | the trig mode box's header for mode 2 |
| `0x40044b74` | `ch_box_pic` | the trig mode box's picture for mode 2 |
| `0x400458b0`, `0x400458e4` | `ch_oct_l`, `ch_oct_r` | FUNC + LEFT / RIGHT's trig mode test: the octave steps in CHORDS too |
| `0x40045502` | `ch_box_bar` | the box's sample play bar (modes 2 / 3): none in MIDI mode and on a WAVE track |
| `0x40059948` | `ch_ns_open_hook` | MIDI NOTE SETUP opened: the row list's layer (UP / DOWN) and the row's own pushed |
| `0x40056808` | `ch_ns_close_hook` | MIDI NOTE SETUP closed: both popped |
| `0x40036548` | `ch_ns_draw_hook` | MIDI NOTE SETUP drawn: stock's draw, then the list and the row's cells |
| `0x40043664` | `ch_midi_key_hook` | a MIDI track's CHROMATIC note: the track's chord on it, its note on the scale (MACHINE ARP) |
| `0x4005872e` | poke `7003` -> `7004` | the MIDI trig modes' list has four rows |
| `0x40035a24`, `0x40051efc`, `0x40051f6c` | `ch_midimodes` | the MIDI trig modes: 0, 1, 2, 4 |
