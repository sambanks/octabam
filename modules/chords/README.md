# CHORDS FACTORY

Chord progressions for a MIDI track. Each bank holds sixteen chord slots,
one per trig key. A chord is built (root, type, inversion, spread, octave),
typed on the trig keys, or voiced from the slot before it by voice leading:
the module offers the voicings that move the voices least (common notes
kept, no crossing), best first. At most four voices: one MIDI trig's NOTE
and NOT2-4. The slots are saved with the project (`chords.work`, a STORE
client).

## The page

SRC pressed again on MIDI NOTE opens the atelier (a PAGES client); again
closes it. The band shows `CHORDS n/16` and the slot's chord name, then
the four notes, the sixteen slots, and six cells:

| encoder | | with FUNC held |
| --- | --- | --- |
| A | ROOT | VX1: voice 1 a semitone up / down (EDIT) |
| B | TYPE (21 types: MAJ, MIN, 7, MAJ7, MIN7, HDIM, DIM, DIM7, AUG, SUS2, SUS4, 7SU4, 6, MIN6, ADD9, MAD9, MMA7, 9, MIN9, MAJ9, 5) | VX2 |
| C | INV | VX3 |
| D | SPRD: CLS, DRP2, DRP3, OPEN, BASS (OPEN, its bass an octave down), 10E (the bass, the rest an octave up), WIDE (voice k k octaves up) | VX4 |
| E | OCT | BASS: free or the root |
| F | VOIX: the next / previous voice-leading answer, from any chord after a slot that holds one | GAMME: the scale's chord on the next degree (SCALES) |

A slot is **built** (ROOT .. OCT), **led** (VOIX) or **edited** (notes
moved or typed by hand). INV, SPRD and OCT only shape a built chord: on a
led or edited one their cells are empty, and turning one builds the chord
again.

The trig keys: alone, the slot is chosen and heard while held (on the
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
for a slot that holds a chord, yellow while held. The trig mode box on the
main screen shows `n/16`, the chord last played (name and bass, under them
the spread of a built chord, `VOIX n` or `EDIT`) and the sixteen slots. In
GRID RECORDING, while a trig is held, it shows that step's chord instead:
its slot's, or only its name and bass when no slot holds it; a step with no
chord leaves the box empty.

CHORDS stays chosen over a power cycle. Stock forgets the trig mode at
power-up (it comes back in TRACKS); CHORDS keeps four bytes of battery RAM
(`0x100f859c`) that say whether the MIDI tracks' trig mode is CHORDS, and
puts it back at the first display tick after the boot.

A chord goes on a trig by live recording (one trig: NOTE and NOT2-4) or,
in GRID RECORDING, with trigs held and **UP**: a chooser of MAIN MENU's
size lists the bank's chords (UP / DOWN, heard; YES places it on the held
trigs, NO closes it). Beside SCALES a chord step plays as written
(SCALES' `HAVE_CHORDS`).

## On a WAVE track

Beside [WAVE](../wavecf/README.md), the slots also play on a WAVE track: its CHRD knob goes on past the 32 shapes
to SL1..SL16. WAVE asks for a slot's notes with `ch_slot_notes(bank, slot, out)` (C: n, the notes lowest first
in `out`; 0 for an empty slot or one out of range).

Beside [MACHINE NOTES](../machine-notes/README.md) as well (`HAVE_MN`), the CHORDS trig mode plays a machine
track in audio mode: OCTA-303, CX OSC or WAVE. Mode 2 is SLOTS on every other audio machine; a machine track has no
sample slots, so on it mode 2 is CHORDS. `ch_here()` answers where CHORDS applies (1 a MIDI track, 2 a WAVE track,
3 an OCTA-303 or CX OSC track, 0 elsewhere) and every mode 2 hook asks it through `ch_here_s`, which keeps every
register and answers in the flags. On a machine track a trig key plays its slot, the last key pressed on the
track winning, and its release ends it:

- with [AUDIO ARP](../audio-arp/README.md) on for the track (`HAVE_ARP`, `ar_active`), the arp plays the slot's
  notes (`ar_hold`; none at the release);
- else on WAVE the whole chord (`mn_slot`: a CHRD lock of 32 + slot, TUNE the Part's);
- else, on OCTA-303 and CX OSC, both mono, the chord's bass (`mn_on`).

The LEDs and the box are CHORDS'. On a WAVE track the box reads a held step's CHRD lock in GRID RECORDING, and
TRIG + UP's chooser auditions each row on the track and YES locks CHRD to the slot (SL1..SL16) on the held steps,
in the bank RAM and its battery-backed copy. A mono machine's step holds no chord: no chooser there.

Live recording does not put a chord on a machine track's step; on WAVE, place it with TRIG + UP.
`verify_wave_slots` (`key`, `pick`) gates WAVE's keys and placement; `verify_audio_arp` the arp and the mono
machines' bass.

## Detours and pokes

| site | | |
| --- | --- | --- |
| `0x400359fa` | `ch_lbl_list` | the trig modes' list: mode 2 named CHORDS in MIDI mode |
| `0x40036046` | `ch_lbl_bar` | the trig mode's name on the screen |
| `0x40050294` | `ch_mode_key` | the trig key handler's mode 2: a slot's chord in MIDI mode, SLOTS in audio |
| `0x400441f6` | `ch_mode_led` | the trig LED pass's mode 2: the slots' LEDs in MIDI mode |
| `0x40044006` | `ch_kbd_pass` | the LED pass's trig mode test: the keyboard while the page types notes |
| `0x40035f92` | `ch_box_head` | the trig mode box's header for mode 2 |
| `0x40044b74` | `ch_box_pic` | the trig mode box's picture for mode 2 |
| `0x40045502` | `ch_box_bar` | the box's sample play bar (modes 2 / 3): none in MIDI mode |
| `0x4005872e` | poke `7003` -> `7004` | the MIDI trig modes' list has four rows |
| `0x40035a24`, `0x40051efc`, `0x40051f6c` | `ch_midimodes` | the MIDI trig modes: 0, 1, 2, 4 |
