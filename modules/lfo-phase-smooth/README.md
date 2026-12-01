# `lfo-phase-smooth` — LFO PHASE SMOOTH

A phase offset and a smoothing for each LFO of the audio and the MIDI
tracks, on a page after the LFO page, kept for each Part.

## What it does

- **PHS**, 0 to 127: the LFO's waveform is read PHS / 128 of a cycle ahead.
  A trig restarts an LFO from that point, and two LFOs at one rate stay
  that far apart. The LFO's rate and TRIG mode are unchanged.
- **SMT**, OFF then 1 to 127: the LFO's value glides to where its waveform
  is instead of jumping there. The glide doubles in length every 8 steps,
  from 0.4 ms at 1 to 21 s at 127; at 56 a jump takes about 46 ms to cover
  two thirds of its way, at 64 about 93 ms. The time does not follow the
  tempo, and is the same on an audio and on a MIDI track.

## How to use it

On a track press LFO, then LFO again: the six knobs of the LFO page give way
to PHS1, PHS2, PHS3 over SMT1, SMT2, SMT3, one column an LFO. Encoders A to
C turn PHS, D to F turn SMT. LFO once more is the LFO page again; a double
press is LFO SETUP as before. In MIDI mode the same press gives the MIDI
track's page.

The values belong to the Part, as the LFO page's do: each Part of each bank
has its own for every audio and MIDI track. PART SAVE keeps them with the
rest of the Part, and RELOAD (FUNC + CUE, or the Part menu) brings them
back. A Part copied and pasted takes them along, and the paste's undo puts
them back. They are saved with the project in `lfophs.work`, and `lfophs.strd`
at SAVE PROJECT. SAVE CUR BANK and RELOAD CUR BANK (PROJECT > BANKS) store
and bring back the current bank's with the bank. A value turned and not yet
saved is kept over a power cut, as stock keeps an unsaved edit.

## How it works

**The engines.** Two detours in each LFO engine: at the waveform handler's
call, and where the engine reads the LFO's value before DEP scales it. They
are `0x4000d01e` and `0x4000d054` in the audio engine, which is inline in
the frame builder, and `0x40003f5a` and `0x40003fa6` in the MIDI engine.
Each reads one byte per LFO from the unit's tables, indexed by the engine's
LFO number. A byte of 0 runs stock's displaced instructions. The audio
hooks together add 288 instructions a frame with every value at 0.

For PHS the handler is shown the moved phase and the engine's own phase is
put back after the call. The handler's restart flag is made as stock makes
it, but for the moved phase, so RND still draws 16 values a cycle and EXP
restarts where the moved phase comes round.

For SMT the engine is given a held value that moves towards the LFO's by
2^-(n / 8) of what is left each pass. With SMT at OFF the held value is
kept at the LFO's, so a smoothing turned on starts from where the LFO is.

The audio engine passes 2,756 times a second and its n is SMT. The MIDI
engine passes 96 times a quarter note, 192 times a second at 120 BPM, so
its n is SMT less 8 × log2 of the two rates at the tempo played (31 at 120
BPM): the same SMT takes the same time, within a tenth. A glide shorter
than one pass of the MIDI engine cannot be made: on a MIDI track at 120 BPM
SMT up to 31 does nothing, up to 39 at 60 BPM and up to 20 at 300.

**The page** is a [PAGES](../pages/README.md) client on the LFO key, in
audio and in MIDI mode. Its window covers the LFO page's six cells and
nothing else: tempo, track, pattern and the bar under them stay stock's.
It closes when the screen leaves the LFO page, when the mode changes, and
under a dialog or a SETUP window.

**The values** live in one table, 96 bytes a Part (24 PHS then 24 SMT for
the audio tracks, the same again for the MIDI tracks; 3 × track + LFO) and
768 bytes a bank: its four Parts, then a saved copy of each. The display
loop's tick copies each track's six bytes from the Part the track plays
into its engine's tables, so a Part change is heard within a screen
refresh. `lfophs.work` is the table behind a header (`LFPS`, version 1,
length, CRC-32), written through [STORE](../store/README.md) when a value
has moved. A file that does not read is listed by STORE's prompt and never
written over.

**PART SAVE and RELOAD.** Stock keeps a saved copy of every Part beside the
one played. STORE calls the unit at the tail of stock's Part Save and of
its Part Reload: the first copies the Part's 96 bytes to their saved copy,
the second copies them back. A turn marks its Part as edited since its
save, as a stock edit does; FUNC + CUE reloads only a Part with that mark.
Part Clear puts the Part and its saved copy at 0.

**A bank saved and reloaded.** SAVE CUR BANK copies the bank's file to its
`.strd`, and RELOAD CUR BANK copies it back and loads the bank. STORE calls
the unit after each copy (`bankcopy`). At a save the bank's 768 bytes go
into `lfophs.strd`, whose other banks stay as they were stored; with no
`lfophs.strd` yet the others are written at 0. At a reload they come back
from it, at 0 with nothing stored, and `lfophs.work` is written at once,
because the load that follows reads it. A bank that was never saved is
left alone: stock reloads nothing there. The project's own store and reload
copy every bank's file the same way and then the whole of `lfophs.work`.

**A Part copied.** Stock copies a Part to its clipboard at COPY and to its
undo buffer before a paste or a clear, and copies either one back over a
Part at PASTE and at UNDO. The unit is an [EVENTS](../events/README.md)
client of `edit.copy_pre`, which is called before each of those copies with
stock's destination, source and length. It keeps the Part's 96 bytes beside
each of the two buffers and puts them in the Part the buffer is copied
over. EVENTS holds one more site for this, in stock's Part paste
(`0x40029a7c`).

**Over a power cut.** Stock keeps the current bank in battery-backed memory
(CS1) and writes a bank to the card when it is left. The values go the same
way. The current bank's 768 bytes are copied to 784 bytes of CS1
(`0x100fbab0`: `LPCS`, the bank, a sum, then the copy) at every turn, PART
SAVE, RELOAD and paste, and whenever stock copies a bank there. A turn also marks
the bank edited as a stock edit does, so a bank change writes `lfophs.work`
with the bank left. At power-up the current bank is taken from CS1 and the
others from the file; with no copy in CS1 the file gives all of them. The
784 bytes come from the top of [PLOCKS P2](../plocks-p2/README.md)'s range:
its own copy holds 262 locks fewer.

`unit.s` is the engines' side, `page.c` the page and the file, `hooks.s`
the page's input layer and STORE's and EVENTS' calls; `generate.py` builds
`lfo_phase_smooth_unit.s` from the three.

The unit takes 36,444 bytes of DRAM: 29,408 are the table, the copy the
file is written from, the two Parts kept for a paste and its undo, two
paths and STORE's file context.

## Limits

- **Locks.** PHS and SMT of the audio tracks take step locks and scene
  locks in a remix with
  [LFO PHASE SMOOTH LOCKS](../lfo-phase-smooth-locks/README.md). Without
  it, and on the MIDI tracks' page, they take none: while a scene is held,
  or a trig in GRID RECORDING, the page closes and the turn is the LFO
  page's own lock.
- **A bank's file copied on a computer.** Every bank's PHS and SMT are in
  the one `lfophs.work`: a `bankNN.work` copied to another project or
  another bank's name does not bring them.
- **KITS.** A Kit does not carry PHS and SMT: they belong to the Part slot
  the Kit is played from.
- **Without the module.** A project opened on an image without it plays
  with no offset and no smoothing; `lfophs.work` stays on the card
  untouched.
- **Guard.** No setting of the two values stops an LFO engine or reaches
  outside the LFO's own value: PHS only moves where a waveform is read,
  and SMT's output always lies between its last output and the LFO's value.
