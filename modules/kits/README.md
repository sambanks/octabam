# `kits` — KITS

255 Kits per project. A Kit is a saved Part; each pattern plays the Kit
assigned to it, through the stock Part slots. `Kind.CF_PATCH`: one DRAM
unit (`kits.s`), 18 detours and STORE's events, nothing on the DSP. The firmware facts it
stands on are [`docs/firmware/PARTS.md`](../../docs/firmware/PARTS.md).

Credit: Em ([emuyia](https://github.com/emuyia)) designed Kits on the
Octatrack in [Octakit](https://github.com/emuyia/ems-octakit) (MIT,
Copyright (c) 2026 June Kiff). KITS follows its design: Kits per
project, LOAD KIT and SAVE KIT on PART and FUNC+PART with its key map, the
list copy, paste, clear and undo, the pattern clipboard carrying the Kit, and the
`NNN name` status line, and the pool that keeps a slot's edits when its
slot is taken. It reads Octakit's `kits3a/b.work` files.
BUKKAKEBOREALIS ([bkkbrls-del](https://github.com/bkkbrls-del)) found and
fixed in his OK-MS4.0 build the slot cases the edit pool and the
unassigned-pattern rule below cover.
Markers as in `CHIP.md`: ✅ measured, 📖 read from the code.

## What a Kit is

A Kit is the 6,322 bytes of one Octatrack Part, plus an eight-byte name.
Loading a Kit loads those bytes into a Part slot.

The Octatrack manual's Part (OS 1.40A, section 10.2 PARTS: page 52 of the
[MKII manual](https://www.elektron.se/wp-content/uploads/2024/09/Octatrack-MKII-User-Manual_ENG_OS1.40A_210414.pdf),
page 53 of the [MKI manual](https://www.elektron.se/wp-content/uploads/2024/09/Octatrack-User-Manual_ENG-OS1.40A_220204.pdf);
summary in section 4.7): "machine, sample and effect assignments along
with track parameter settings and up to 16 scenes". Per track, from the
Part's layout (`docs/firmware/PARAM_PAGES.md` section 5 and the offsets
after section 7; `docs/firmware/PARTS.md` section 9; `docs/firmware/MIDI.md`
Appendix A section 3):

| in a Kit | Part offset |
|---|---|
| FX1 and FX2 effect selections, eight tracks each | `+0x00`, `+0x08` |
| track levels and cue levels | `+0x12 + 2t`, `+0x13 + 2t` |
| the machine type (Flex, Static, Thru, Neighbor, Pickup) | `+0x22 + t` |
| PLAYBACK page settings, one set per machine type | `+0x2a + 30t + 6·machine` |
| the sample slot each machine plays: five bytes a track, Static at index 0, Flex at 1, Pickup at 4 (a value from `0x80` is a recorder buffer, 1-8: `0x86` is buffer 7) | `+0x2ca + 5t` |
| LFO, AMP, FX1, FX2 page 1 | `+0x11a + 24t` |
| LFO page 2 (destination, wave, multiplier, trig mode), AMP, FX1, FX2 page 2 | `+0x2f2 + 30t` |
| the eight MIDI tracks' parameters | `+0x3e2 + 32(t−8)` |
| the 16 scenes' locks | `+0x662 + 32(8·scene + t)` |
| the LFO designer shapes, audio and MIDI tracks | `+0x1702`, `+0x1792` |

Not in a Kit, as with a Part:

- The samples. A Kit holds a sample slot number; the slot's file and its
  settings are in the project's Flex and Static slot lists (manual section
  4.3). Kits are per project (`kits.work` in the project directory), so a
  slot number always refers to the same project's list.
- Everything the pattern holds: trigs, parameter locks, track lengths and
  the pattern's SCALE settings (manual section 4.6).
- Tempo: the project's, or the pattern's when tempo is per pattern
  (manual section 8.9.1).
- Arrangements, track recorders and project settings (manual section 4.3).

### Against the Machinedrum and Monomachine

Octakit's README: "I prefer the silver boxes' (MnM & MD's) Kit approach
over Parts". What KITS takes from them is the link: each pattern names a
Kit and plays it, Kits are saved and loaded by name from one list, and
LOAD KIT keeps an UNDO KIT. A Kit's contents are the Octatrack's Part,
which is not what an MD or MnM Kit holds.

| | Machinedrum ([manual](https://www.elektron.se/wp-content/uploads/2024/09/machinedrum_manual_OS1.63_1.pdf), OS 1.63, p. 14 "MACHINEDRUM KITS", p. 35 "CLASSIC VS EXTENDED") | Monomachine ([manual](https://www.elektron.se/wp-content/uploads/2024/09/monomachine_manual_OS1.32.pdf), OS 1.32, p. 1-18 "MONOMACHINE KITS") | KITS |
|---|---|---|---|
| how many | 64 (8,192 on +Drive) | 128 (16,384 on +Drive) | 255 per project |
| a pattern plays its Kit | in EXTENDED mode | yes | yes |
| machine per track, its parameters | 16 tracks | 6 tracks | 8 audio tracks (and 8 MIDI tracks) |
| track effects | yes | yes | FX1, FX2 and their settings |
| LFOs | yes (p. 33: "the LFO settings are stored in the kit") | 6×3 | 3 per track, and the LFO designer shapes |
| master effects and their routing | yes | — | no master effects on the Octatrack |
| MIDI sequencer track settings | — | yes | the MIDI tracks' parameters |
| scenes | — | — | 16 |
| sample assignments | — | — | the slot number per machine |
| tempo | not in a Kit | not in a Kit | not in a Kit |
| UNDO KIT | yes | yes | yes |

## Use

| keys | MKII | MKI |
|---|---|---|
| LOAD KIT | PART | FUNC+MIDI |
| SAVE KIT (EDIT KIT with MACHINE ARP) | FUNC+PART | FUNC+MIDI, then FUNC+BANK |
| quick save (the Kit under the cursor, its name kept) | FUNC+PART, DOWN to the Kit, FUNC+YES | FUNC+MIDI, FUNC+BANK, DOWN to the Kit, FUNC+YES |
| SAVE ALL KITS (the current bank's four slots into their Kits) | FUNC+PART, YES (the list opens on row 0) | FUNC+MIDI, FUNC+BANK, YES |
| reload the current Kit from the library (KIT RELOADED) | FUNC+CUE | FUNC+CUE |
| the pasted pattern plays a copy of its Kit in the next empty Kit | FUNC+PASTE+PART (PART while STOP is held after the paste) | FUNC+PASTE+MIDI |
| save the Kit, copy it and the pattern to the next empty ones, play the copy | PTN+FUNC+RIGHT | PTN+FUNC+RIGHT |
| copy / paste / clear an inactive pattern of the current bank (paste or clear again: done again) | hold PTN, FUNC and the pattern's TRIG; REC / STOP / PLAY | the same |

- **PTN+FUNC+RIGHT** skips a pattern that holds only parameter locks:
  BATCH_BUGFIXES' content test counts them, and KITS requires it.
  The copy of a Kit whose name ends in a number gets the next number no
  other Kit's name has (`name_next`: `KICK1` -> `KICK2`, `KICK09` ->
  `KICK10`); a name without one, or a seven-character name whose digits are all 9
  (`KICKS99`), is kept.
- **LOAD KIT** lists UNDO KIT (the Kit the current pattern had before
  the last load), the 255 Kits (`NNN name`, `*` on a Kit no pattern
  plays, `NNN ---` on an empty one). YES on a Kit: the current pattern
  plays it, now.
- **MKI FUNC+BANK** is SAVE KIT only while the LOAD KIT list is open
  (Octakit's key map); with SAVE KIT open it closes it, over the Kit name
  editor it cancels it, and anywhere else it is stock's (PATTERN SETTINGS
  on the main screen). RECORDING SETUP has its own key map
  (`0x400b9e36`): FUNC+BANK there never reaches the hook. The open
  list is KITS' when the stock list's callbacks pointer (`0x460e5e28`) is
  KITS' table; the editor when its done callback (`0x460e761a`) is
  KITS'.
- **SAVE KIT** lists SAVE ALL KITS, then the 255 Kits, the cursor on
  SAVE ALL KITS.
  YES on a Kit opens the name editor (seven characters, `NEW KIT` for an
  empty Kit); the current Part is saved into the Kit and the current
  pattern plays it.
- **SAVE ALL KITS** (row 0; YES or FUNC+YES) runs the stock Part Save on
  each of the current bank's four slots, as stock's SAVE ALL: each slot's
  Kit gets its working Part, a slot with no Kit a plain Part Save. Then
  every edit pool entry goes into its Kit (the Part, with MIDI SCENES its
  lock table), and other slots holding the Kit unedited get it, as a SAVE
  KIT does. `ALL KITS SAVED`.
- Each list has a title bar, `LOAD KIT` or `SAVE KIT`, above its rows.
  The stock list (`0x4006d94c`) has none, so KITS opens the same list in a
  titled window (`k_open`: window style 1 and its title, `0x4005829c`,
  `0x400570b8`, as the stock sample pool's) 10 pixels taller, and draws
  its rows below the title (`kits_ldraw` at the list's draw `0x4006d784`;
  any other list is stock's). UP, DOWN, YES and NO are the stock list's.
  ANALOG BD draws its engine list at the same site and cannot share a
  remix with KITS. FUNC+YES
  is the quick save in SAVE KIT only; in LOAD KIT it shows `LOAD KIT: NO
  SAVE` and nothing else.
- In either list, LEVEL moves the cursor a row per detent (Octakit's
  LEVEL scroll; the encoder dispatch call `0x40061e00`), seven with FUNC
  held or LEVEL pushed (key `0x3e`; stock's sample slot list turns 7 a
  detent with its encoder pushed, `0x4003ab1c`). UP and DOWN as stock; the
  stock list's FUNC sub-map pages them (FUNC+UP `0x4006d8e0`, FUNC+DOWN
  `0x4006d8cc`, four rows).
- In either list, FUNC+REC copies the Kit under the cursor, FUNC+STOP
  pastes onto it, FUNC+PLAY clears it; the same paste or clear again on
  the same Kit undoes it. A copy is a snapshot of the Part: for the
  current pattern's Kit (or the current slot's) it is the live Part, edits
  included; EMPTY KIT when there is nothing to copy, and the earlier copy
  stays. A paste may land on the Kit it was copied from. A clear empties
  the Kit and its name; its Part stays in the record, out of the list, so
  a slot that still holds it unedited stays free (below). A paste, clear
  or undo on the current pattern's Kit
  applies at once: the Kit is loaded, or the Part cleared as the stock
  Part Clear does.
- With a KITS list open, a pattern change moves its cursor to that
  pattern's Kit, below UNDO KIT or SAVE ALL KITS (SAVE KIT: the first
  empty Kit when the pattern has none). Copy, paste and clear on row 0 do
  nothing.
- The status line's Part field shows the current pattern's Kit as `NNN
  name` (Octakit's form; measured on the port's LCD: `009 ONE`), `NNN ---`
  when that Kit is cleared, and `NNN ---` with the slot's own number (bank
  * 4 + Part + 1) when none is assigned, as in a NEW PROJECT (`001 ---`
  read from the plane; stock draws `Pt:1 ONE`). The stock Part name is the
  Kit's first six characters (its field is seven bytes).
- After an EMPTY RESET the unit comes up KITS-ready: PART opens LOAD
  KIT (the blank project's stock Parts migrated in as Kits 0–63, as a
  project's first load does), the status line `001 ---`.
- PTN+FUNC+RIGHT saves into the pattern's own Kit, the slot's only when
  it has none, and PTN's release then opens no SELECT PATTERN
  (`0x460d173e`, the flag stock sets in the PATTERN+TRIG handler).

## How it works

- **Staging.** Before a pattern is scheduled (`0x400a0570`: the panel,
  program changes, the project load) or appended to a chain
  (`0x4009c634`), its Kit is copied into a Part slot of its bank that
  nothing is playing, and the pattern's Part byte names that slot; the
  switch reads the Part byte then (PARTS.md section 3). A slot is free when
  no engine track names it while the transport runs, no queued or
  chained pattern's Part byte names it, and its working Part is byte for
  byte the Kit KITS recorded there (and, with MIDI SCENES, the slot's
  lock table the Kit's). A slot with no Kit recorded is free when no
  pattern of the bank names it, or when it holds the stock default Part
  (`0x40005638`, what Part Clear writes; every slot of a NEW PROJECT) with no scene lock.
- **Kits are clamped as Parts are.** Stock's Part validator (`0x40002318`)
  pulls every page byte of a loaded Part inside its parameter's range, but
  it never sees the library. KITS runs every Kit through it after the
  project load, and each Kit or pool entry again just before it is copied
  into a slot. A Kit saved under other parameter ranges (an older image,
  another remix) therefore reaches the engine with its bytes clamped, and
  its resident slot still equals it, so the slot stays free.
- **Unknown slots get a Kit.** RESID can lose a slot: a bank reloaded
  from its file, or a slot edited after another copy of its Kit was saved.
  An unknown slot that a pattern names and that is not the default Part is
  never overwritten, so a bank whose slots were all like that loaded no Kit
  again. When a switch finds no free slot and none can spill, `st_adopt`
  first looks for a Kit each unknown slot (not playing, not queued) holds
  byte for byte, and records it. Failing that it saves one (the pattern's
  own slot, else the one used longest ago) as a new Kit named `RESCUED` in
  the first empty number: its saved copy when it has one, so its unsaved
  edits then spill to the pool, else its working Part. Then the switch looks
  again, starting with the pattern's own slot. With every Kit number taken
  the request is counted as before (CNT_NOSLOT). CNT_ADOPT and CNT_RESCUE
  count the two (`verify_kits` adopt, rescue, clearfree).
- **The edit pool.** With no free slot, a slot nothing names whose Kit
  is known (the pattern's own first, else the one used longest ago) has
  its working Part, edits included, copied into a pool under that Kit
  (64 entries in RAM; with MIDI SCENES the lock table too), and the Kit
  is staged there. When the pooled Kit is staged again, the pool's Part
  becomes the slot's working Part, unsaved; the library Kit changes only
  on SAVE KIT or SAVE ALL KITS (Octakit's spill, `runtime/manager.S`). The pool is
  dropped for a Kit that is written, cleared or loaded with LOAD KIT. It
  is kept on the card in `kitsedit.work` (below), so its edits survive a
  project load, a power cycle and SAVE PROJECT / RELOAD as the slots'
  unsaved edits do (`verify_kits` editfull, editback,
  poolsave, poolboot, poolpower).
- **Unassigned patterns keep their Kit.** A pattern with no Kit plays
  whatever its slot holds; before a Kit is copied over a slot, every such
  pattern naming the slot is assigned the Kit the slot held (`verify_kits`
  noasg).
- With a full pool, or a request with an interrupt level set (the
  arranger and repeat publish from the tick), the pattern plays what is
  resident and the request is counted.
- **LOAD KIT** writes the Kit into the current Part's saved copy and runs
  the stock Part Reload `0x4004aab4` (working copy, CS1 copy, engine
  apply, machine transitions). **SAVE KIT** runs the stock Part Save
  `0x4004a908`; its tail copies the saved Part into the slot's Kit, so a
  plain Part Save and SAVE ALL update the resident Kits too. Other slots
  holding an unedited copy of a saved Kit get the new content.
- **The pattern clipboard carries the Kit**: the stock pattern copy
  (`0x40026eb0`), the paste's undo snapshot (`0x40026ef0`) and the paste
  or undo restore (`0x4002b9b0`).
- **Files.** `kits.work` and `kits.strd` in the project directory:
  64 bytes of header (`KITS`, version 1, length, CRC-32 of the rest,
  an unused word), ASSIGN (256), the valid bits (32), RESID (64), then 256
  records of an 8-byte name, 8 reserved bytes and the 6,322-byte Part:
  1,622,944 bytes (version 1). With MIDI SCENES in the remix, version 2: each
  record carries the Part's 4,096-byte lock table after the Part (10,434 B a
  record, 2,671,520 B). Version 3: the Part's bus controls and locks follow
  the lock table (32 B of values, 384 B of scene locks; 10,850 B a record,
  2,778,016 B). Every image with MIDI SCENES reads all three and keeps the bus
  record of every Kit, with AUX CONTROL (which edits it) or without. It writes
  version 3 when a Kit has a bus setting off its default, else version 2. With
  MACHINE ARP, version 4: its 324 bytes (`ArPart`, `modules/machine-arp/arp.h`)
  follow, 11,174 B a record, written when a Kit's are not all zeros, as they
  are in a project from before them.
  Record 256 is never a Kit: ASSIGN and RESID use 0xff
  for "no Kit". A Part found there at a load (Em's Kit 256, or a save
  into Kit 256 by a build before 255) moves to the next empty Kit; on
  Em's import the patterns her manifest gives Kit 256 move with it.
  Written after the bank writer (`0x400917c8`) when a
  Kit or an assignment changed, copied to `.strd` by the project store
  (`0x4008ee74`) and back by the project reload (`0x4008f180`). A
  `kits.work` that fails its CRC is never overwritten; the project then
  plays its Parts as stock.
- **The edit pool's file.** `kitsedit.work` and `kitsedit.strd` beside
  them: 16 bytes of header (`KTED`, version 1, the record size, CRC-32 of
  the rest), the pool's 64 entry bytes (Kit + 1, 0 free), then the record
  of each entry in use, in entry order (6,338 B; with MIDI SCENES 10,434 B,
  or 10,850 B when an entry has bus settings; all three are read). Written after the bank writer when the pool changed, and by the
  project store whether or not it did, then copied to `.strd`. Read after
  a `kits.work` that was accepted, at the project load and the power-up;
  the project reload copies `kitsedit.strd` back and reads it (none: the
  pool empty, written). A missing file leaves the pool empty; a file whose
  header, record size or CRC does not hold leaves it empty and counts
  CNT_BADFILE.
- **First load of a project.** With no `kits.work`: Em's `kits3a.work`
  and `kits3b.work`, when present, are imported (per Kit the newest
  record whose CRC-32 holds, ASSIGN from the newest manifest); each slot
  is matched to the Kit equal to its working Part, and a slot equal to
  none is saved into the next empty Kit. Without them the stock Parts
  migrate: Kit `bank·4 + part` is the working Part with its name, each
  pattern with content plays its Part's Kit. Her files are left on the
  card.
- **The blank boot.** With no CS1 — an EMPTY RESET's next power-up, or
  demo mode — stock boots a blank project and never runs the new-project
  store event, so KITS would stay off and PART would open the stock Part
  window. `kits_bootblank` (a detour at the boot's blank path
  `0x4001fb80`) runs the new-project init: the empty library, READY from
  the first screen, CS1 saved. The power-up's bank load then finds no
  `kits.work` and migrates the blank project's stock Parts as Kits
  (bank·4 + part), as a project's first load does.
- **Bus settings from another image.** An image without AUX CONTROL has no
  `auxbus.work`, so a slot it gives a Kit is marked in the header's unused
  words (`BUSMARK`, 64 bits). The first image with AUX CONTROL to load the
  project puts those Kits' bus settings into their slots and clears the marks.
- **Power-off.** RESID (with a magic and a sum) at `0x100f85a0` and ASSIGN
  at `0x100ffe00` in CS1 (stock references nothing there; PLOCKS P2 holds
  `0x100f8600..0x100fbdf0`). The power-up's bank load (the masked load
  returning to `0x40084d66` when no project has been loaded since boot)
  takes them from CS1. The sum includes the project's set and name, so
  another project's copy is ignored; a copy that names no Kit of the library
  is ignored when the file assigns one. SAVE AS writes it again under the new
  name. A copy written by an earlier release (`KCS1`) carries no name and is
  accepted.
- The masked bank load `0x400905d4` is told apart by its return address
  (PARTS.md section 8): LOAD PROJECT (`0x400853de`), the power-up
  (`0x40084d66`), anything else (the masked banks' slots are forgotten
  and restaged).
- No `illegal`. The counters (`KSTATE` in the unit, read by the gate):
  READY, CNT_ISR, CNT_NOSLOT, CNT_INVALID (an assignment naming an empty
  Kit), CNT_IOERR, CNT_BADFILE, CNT_STAGED, CNT_REPOINT.

## Open

- The arranger: its schedule runs in the tick, so its patterns play what
  is resident (counted as CNT_ISR). Not exercised.
- PER TRACK scale and plays-free tracks: how many Parts the engine names
  at once is measured only for the normal case (one).
- PTN+FUNC+TRIG covers the current bank; Octakit's BANK+TRIG > BANK+FUNC+
  TRIG for other banks is not carried. Its clear clears the eight audio
  tracks' steps and locks (`0x40039df4`), not the MIDI tracks.
- `kits.work` is written whole (1.6 MB) when anything changed; Octakit's
  per-record writes are not carried.
- MIDI SCENES (the rewrite) writes no Part byte: its lock tables are in
  `scenes.work` and CS1 (`modules/midi-scenes/README.md`). With it in the
  remix a Kit record carries the Part's 4,096-byte lock table (`kits.work`
  version 2; a version 1 file is read and its Kits get empty tables) and the
  Part's bus controls and locks (version 3; a version 1 or 2 file's Kits get
  the bus defaults and no locks), and with MACHINE ARP the Part's chords and
  arps (version 4; an older file's Kits get none). A file of a later version than the image
  reads is refused (`NOWRITE`, never overwritten), so flashing back
  loses no data; the Kits are absent for the session.
- Whether the CS1 range holds over a power-off on the unit is read from
  stock's use of CS1 (as PLOCKS P2), not measured.

## Calls another module can take

With SCALES in the remix (`SCKIT`), a Kit record's reserved bytes +12..+15
carry the Part scale: `sc_kit_put` after the Part is copied into a Kit
(`kits_st_partsaved`, `ed_spill`), `sc_kit_get` after a Kit is copied into a
slot (`load_into`, LOAD KIT's included, `ed_restore`). MACHINE ARP's block goes
with the lock table (`kmsc_s2k`, `kmsc_k2s`: `nt_kit_put`, `nt_kit_get`).
With CHORDS FACTORY and MACHINE ARP (`HAVE_NOTES`) SAVE KIT is titled EDIT KIT and its first row SAVE ALL; its window is 0x73 x
0x40 and CHORDS FACTORY draws the scale and the chords beside the list
(`ch_km_open`, `ch_km_opened`, `ch_km_draw`). A module that follows Kit changes (BRAIN's
per-Kit knob names, for one) would take these routines in `kits.s`:

| event | routine | covers |
|---|---|---|
| Kit to slot, every load | `load_into` (d0 Kit, d1 bank, d2 slot) | called from `stage_req` (lines 1290, 1340), `others_refresh` (1425) and `kits_load_current` (1745, LOAD KIT; d0 Kit, then the Part reload) |
| slot to Kit, every save | `kits_saved` (hooked on Part Save's tail `0x4004a9c4`; d4 part, slot `bank*4 + part`, Kit `RESID[slot]`) | SAVE KIT, Part Save, SAVE ALL |
| slot to Kit, explicit | `kits_save_current` (d0 Kit, a0 name; exported) | callers outside the Part Save path |
| file written | `write_if_dirty` at the bank write `0x400917c8`; `kits_pstore` (`0x4008ee74`, SAVE PROJECT) | `kits.work` |
| file read | `read_kits` (project load, power-up); `kits_preload` (`0x4008f180`, `.strd` to `.work`) | `kits.work` |

Exports: `kits_load_current`, `kits_save_current`, `kits_stage`, `KIMG`,
`KSTATE`. A hook for another module means a call at the end of `load_into`,
`kits_saved` and `kits_save_current`. A Kit is a whole Part, so the MIDI
setup record (`docs/firmware/MIDI_TRACKS.md`) travels with it. A Kit record
(6338 bytes) has 4 reserved bytes; 480 bytes of knob names need a store keyed
by Kit number.
