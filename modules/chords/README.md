# CHORDS FACTORY

Chord progressions for a MIDI track. Each bank holds sixteen chord slots,
one per trig key. A chord is built (root, type, inversion, spread, octave),
typed on the trig keys, or voiced from the slot before it by voice leading:
the module offers the voicings that move the voices least (common notes
kept, no crossing), best first. At most four voices: one MIDI trig's NOTE
and NOT2-4. The slots are saved with the project (`chords.work`, a STORE
client).

## The editor: MIDI NOTE SETUP

A MIDI track's chords are edited in MIDI NOTE SETUP (FUNC + SRC), laid out
like LFO SETUP: a list on the left (TRACK, SCALE, CHORD n, VOICES; SCALE
with SCALES in the remix), UP / DOWN
choosing the row, and the six knobs editing the row chosen. NOTE SETUP opens
on the row used last. Under the list: the slot's chord name, its notes, and
the sixteen slots (a filled box holds a chord; the slot edited underlined).

| encoder | TRACK | CHORD | VOICES |
| --- | --- | --- | --- |
| A | CHAN | ROOT | VX1: voice 1 a semitone up / down (EDIT) |
| B | BANK | TYPE (21 types: MAJ, MIN, 7, MAJ7, MIN7, HDIM, DIM, DIM7, AUG, SUS2, SUS4, 7SU4, 6, MIN6, ADD9, MAD9, MMA7, 9, MIN9, MAJ9, 5) | VX2 |
| C | PROG | INV | VX3 |
| D | RFOL | SPRD: CLS, DRP2, DRP3, OPEN, BASS (OPEN, its bass an octave down), 10E (the bass, the rest an octave up), WIDE (voice k k octaves up) | VX4 |
| E | SBNK | OCT | BASS: free or the root |
| F | empty | DEGR: the scale's chord on the next degree (SCALES) | LEAD: the next / previous voice-leading answer, from any chord after a slot that holds one |

SCALE is the track's scale, SCALES' settings: A KEY (the same setting as ARP
SETUP's KEY; PART while the track follows the Part scale), B SCAL (turned,
the next scale; pushed, the chooser), C HARM. Under the list, the Part
scale. They apply as they turn (`ch_sc_layer` takes the knobs and their
presses; the trig keys stay stock's).

TRACK is stock's: its cells, the staged value highlighted, YES or a knob
press applying it. CHORD and VOICES edit the slot as they turn (ch_layer
takes the knobs, their presses and the trig keys while one of them is
chosen). SRC pressed again on MIDI NOTE opens nothing, as on stock.

A slot is **built** (ROOT .. OCT), **led** (LEAD) or **edited** (notes
moved or typed by hand). INV, SPRD and OCT only shape a built chord: on a
led or edited one their cells are empty, and turning one builds the chord
again.

The trig keys, on the CHORD and VOICES rows: alone, the slot is chosen and heard while held (on the
track's MIDI channel); with FUNC held they are a keyboard from the slot
octave's C (key 1 = C), a key adds or removes its note. While FUNC is held
the keys light as that keyboard: the chord's notes green and, with SCALES,
the track's scale in its CHROMATIC colours (`sc_keyboard`: tonic yellow,
scale red); without SCALES or on KEY OFF, C major in the same colours.

## The trig mode

CHORDS is a MIDI trig mode (FUNC + DOWN's list: TRACKS, CHROMATIC, CHORDS,
QUICK MUTE; mode 2, which is SLOTS on the audio tracks). The trig keys
play the bank's slots through stock's CHROMATIC note, one call per voice,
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
both on the recorded step. SRC pressed again on WAVE's page opens MACHINE
ARP's NOTE SETUP, whose CHORD and VOICES rows are this editor (`ch_host_row`,
`ch_host_draw`), the chord heard through WAVE. In a remix without MACHINE ARP
it opens the CHORDS page (PAGES, after DRUMMER's on the audio tracks). That page's band shows `CHORDS n/16` and the chord name over the notes,
the slots and the CHORD row's cells, its F being LEAD; with FUNC held, VX1-4,
BASS and DEGR. Without such a WAVE CF in the image, the audio tracks stay stock's.

CHORDS stays chosen over a power cycle. Stock forgets the trig mode at
power-up (it comes back in TRACKS); CHORDS keeps four bytes of battery RAM
(`0x100f859c`) that say whether the MIDI tracks' trig mode is CHORDS, and
puts it back at the first display tick after the boot.

A chord goes on a trig by live recording (one trig: NOTE and NOT2-4) or,
in GRID RECORDING, with trigs held and **UP**: a chooser of MAIN MENU's
size lists the bank's chords (UP / DOWN, heard; YES places it on the held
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
| `0x40059948` | `ch_ns_open_hook` | MIDI NOTE SETUP opened: the row list's layer (UP / DOWN) and, on a chord row, ch_layer pushed |
| `0x40056808` | `ch_ns_close_hook` | MIDI NOTE SETUP closed: both popped |
| `0x40036548` | `ch_ns_draw_hook` | MIDI NOTE SETUP drawn: stock's draw, then the list, the chord and the slots, and a chord row's cells |
| `0x4005872e` | poke `7003` -> `7004` | the MIDI trig modes' list has four rows |
| `0x40035a24`, `0x40051efc`, `0x40051f6c` | `ch_midimodes` | the MIDI trig modes: 0, 1, 2, 4 |
