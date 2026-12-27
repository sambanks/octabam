# `lfo-phase-smooth` — LFO PHASE SMOOTH

PHS and SMT for each LFO of a track, per Part: PHS starts the waveform up to a cycle ahead, SMT glides the LFO's value instead of jumping.

Stock's three LFOs on a track all start their waveform at the same point,
and a square, a random or a ramp's reset jumps. LFO PHASE SMOOTH gives each
LFO of each audio and MIDI track two more values, kept per Part. The idea
is SkinyMonkey's ([@SkinyMonkey](https://github.com/SkinyMonkey), #1319);
this module is a separate implementation.

## Knobs

LFO pressed again on the LFO page shows PHS1-3 over SMT1-3 where the six
knobs are. LFO again, or any other page, goes back to the stock page.

| knob | values | what it does |
|---|---|---|
| A-C PHS1-3 | 0..127 | the waveform is read PHS 128ths of a cycle ahead: 32 a quarter, 64 half; two LFOs at one rate stay PHS apart, and a trig restarts each from its own point |
| D-F SMT1-3 | OFF, 1..127 | the value glides to where the waveform is instead of jumping there: 93 ms to cover two thirds of a jump at 64, twice as long every 8 more (2.9 ms at 24, 3 s at 104, 22 s at 127) |

SMT is a time, not a tempo division: the same SMT glides for the same time
on an audio and on a MIDI track. A MIDI track's LFO moves 96 times a
quarter note, so a glide shorter than one of its steps does nothing there:
at 120 BPM SMT up to 31 is the same as OFF on a MIDI track.

The page edits the track and Part the other pages edit; each track plays
the values of the Part it plays. It closes while a trig or a scene is held,
because stock's step and scene locks then take the knobs.

SAVE PART, RELOAD PART and CLEAR PART take PHS and SMT with the rest of the
Part: each Part has a saved copy, as stock's has. A Part copied and pasted
takes them too, and an undo of the paste or of a clear puts them back.
SAVE CUR BANK and RELOAD CUR BANK take the bank's.

## Saved

With the project, in `lfophs.work` (and `lfophs.strd` at SAVE PROJECT),
as a STORE client (id 16): 96 bytes for each Part of each bank, then 96 for
each saved Part. The page writes `lfophs.work` when LFO closes it after a
change, so a power cut after that keeps the values: stock's battery RAM has
no room left for a copy. A project saved without this module loads with every value
at 0 and OFF.

## Limits

These are not followed yet; each is a follow-up:

- **A power cut with the values not yet written.** Values turned on a page
  that was closed by another key, or by a held trig or scene, are written at
  the next bank change or SAVE PROJECT. A power cut before then loses them.
- **Locks.** PHS and SMT take no step or scene locks.
- **Kits.** A Kit does not carry PHS and SMT: LOAD KIT gives the Part the
  values it was last saved with.

## How it works

Four `jmp` detours, two in each LFO engine (`docs/firmware/LFO.md`): at the
waveform handler's call (`0x4000d01e` audio, `0x40003f5a` MIDI) the handler
is shown the LFO's phase plus PHS × 0x10000 and the engine's own phase is
put back after the call; at the read of the LFO's value before DEP scales
it (`0x4000d054`, `0x40003fa6`) the value is glided:
`y += (v − y) × m / 2^(14 + sh)` each pass, from a 127-entry table for a
time constant of 2^(j/8) passes (`engine.s`). With every value at 0 the
hooks add a load and a test to each LFO's pass. A fifth detour, in the
stock Part Reload past its has-saved check (`0x4004ab6a`), copies the saved
Part's values back (`hooks.s`); STORE's `partsaved` and `partclear` copy
them into the saved Part and clear both. Three more keep the values beside
stock's clipboard at a Part copy (`0x4002932c`) and beside its undo buffer
at the undo snapshot (`0x400292a0`), and put the matching ones into the
Part in the paste's store (`0x40029a84`, after its copy), which a paste and
an undo both end in. STORE's `bankcopy` (after stock's copy of `bankNN.work` to
`bankNN.strd` or back) copies the bank's four Parts and their saved copies
between the tables and `lfophs.strd`; at a reload `lfophs.work` is written
at once, as the bank load that follows reads it.

`page.c` is the page (a PAGES client on the LFO key in audio and MIDI
mode, a window over the six knobs' cells), the display tick that copies
each track's values from the Part it plays (STORE's audio and MIDI engine
contexts) into the engines' tables, and the file. On a MIDI track the tick
takes SMT less 8 × log2 of the two engines' rates at the tempo played (31
at 120 BPM). `generate.py` builds `lps_unit.s` from `page.c`, `engine.s`
and `hooks.s`.

## Gates

- `tools/verify/verify_lfo_phase_smooth_unit.py`: the four hooks under
  Unicorn against the model (phases, PHS, the glide, registers kept), and
  the glide table against its formula.
- `tools/verify/verify_lfo_phase_smooth.py <remix>`: the image under the
  port. Both engines read each waveform PHS on and glide by the model on
  every pass; the page opens, turns and closes in audio and MIDI mode; SAVE
  PROJECT writes `lfophs.work` and `.strd` and a reboot reads them back.

## Screenshots

![LFO pressed again: PHS1-3 over SMT1-3.](../../docs/site/img/lfo-phase-smooth/page.png)
