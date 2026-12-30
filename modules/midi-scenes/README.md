# `midi-scenes` — MIDI SCENES

Scene locks for the eight MIDI tracks. `Kind.CF_PATCH`: one linked DRAM
unit (`scenes.s`), 34 detours and two pokes in the OS, nothing on the DSP,
no menu row.

Credit: bkkbrls-del ([midisc](https://github.com/bkkbrls-del/midisc), MIT)
is the original author. This module reimplements the behavior in GNU as
and checks it against the MIDISC 2.1 reference image with
`tools/verify/verify_scenes.py`. It does not copy or link source files from
the upstream repository. The repository was previously a submodule pinned
at `4f9a894` (MIDISC 2.0); the build no longer requires it.

Markers as in `CHIP.md`: ✅ measured, 📖 read from the code.

## What it does

Stock keeps scene locks for the audio tracks only (Part `+0x662`: 16
scenes × 8 tracks × 32 B) and bails out of scene editing when MIDI track
mode (`0x80000012`) is set. This module adds a second table with the same
shape, **MSC**: `scene<<8 | track<<5 | flat`, 4,096 bytes, `0xff` = no
lock. `flat` is the MIDI page × 6 + knob (NOTE, LFO, ARP, CTRL1, CTRL2;
`docs/firmware/MIDI_SCENES.md` section 6).

| # | behaviour (MIDISC2.1 numbering) | here |
|---|---|---|
| B1 | MIDI mode, scene A or B held, knob turned: the value goes to MSC for the displayed track; clamped 0..127, ARP LEG 0..1, MODE 0..6, SPD 0..95, RNGE 0..7; the mix runs at the XF | phase 1 |
| B2 | scene held: the knob readout shows that scene's lock | phase 1 |
| B3 | scene held, encoder pressed: that knob's lock cleared | phase 1 |
| B4 | lock LEDs and grey cells read MSC in MIDI mode | phase 1 |
| B5 | a scene pad lights when MSC holds a lock for it (any mode) | phase 1 |
| B6 | per-track and per-page scene-block offsets point at MSC in MIDI mode | phase 1 |
| B7 | XF moved (panel or CC 48): each track's locked parameters go A↔B, CCs sent when the value changes | phase 1 |
| B8 | scene recall completion: mix at the XF | phase 1 |
| — | FUNC + SCENE A / B (scene mute): the muted scene is no side of the mix, which runs at the toggle | here only (differences below) |
| B9 | scene pad release: the held flags clear, no mix | stock's own sequence, no site |
| B11 | track `t`'s locks affect track `t` only | phase 1 |
| B29 | CLEAR / COPY / PASTE SCENE rows carry MSC | phase 1, in either track mode (differences below) |
| B30 | encoder press in MIDI mode: overlay refresh | phase 1 |
| — | MIDI key with a scene held: the new mode's lock view | here only (differences below) |
| B10, B15–B18, B28 | the mix follows the Part that plays; a panel write re-mixes | `verify_scenes` seq group (`sw`); `swd` measures the same-step re-mix at a DIRECT pattern jump |
| B12–B14 | trig snapshot as the unlocked side, a trig-locked flat left alone, the CC loop before the note-on | `verify_scenes` seq group (`tg`, `tg2`) |
| B33 | his crash fixes need no counterpart | the module writes no stock bytes outside its listed detours and two pokes, and its scratch is its own DRAM unit (📖 from the manifest) |

The mix (`scenes.s`, `mix`) reads scenes A and B from the displayed Part's
assignment bytes (Part `+0x10`, `+0x11`, bank offset `0x8ed90`). For each
track and flat: both sides unlocked, the record takes the Part's value and
(**octabam, not MIDISC 2.1**) the Part's value is sent if the record held
something else, so a CC a lock left behind returns to the Part's value
(2.1 sends nothing there; sambanks/octabam#1096; unmeasured on hardware);
otherwise an unlocked side reads the Part's value and the
result is `A + ((B − A)·w >> 7)` with `w = 127 − (xf & 127)` (weight 0 =
A end, 127 = B end). The result goes to the track record `0x46c76dc0 +
0x44·t + flat` and, when it changed, out through stock's `0x4009eec8`.

### What a fader move sends

DIN carries a CC in 0.64 ms, so eight CCs are 5 ms of cable for each step of
the fader. A fader move (`mix_fader`) therefore writes the records and marks
what changed in `scn_pend`, one byte per track and flat 18..29 (pitch bend,
aftertouch, CC 1..10). `scn_drain` sends the marked records' present values,
in turn, while stock's MIDI OUT ring (count `0x400b967c`) holds under 24
bytes, 7.7 ms of DIN. What is left goes out from a soft timer (`scn_tick`,
every tick, about 8 ms) in the task that handles the fader. A slow move sends
every value; a quick one skips the values DIN has no time for; the last one
always goes out. The ring empties faster at a turbo speed, so more values go.

- A trig sends its track's marked values first (`scn_snap1`), whatever the
  ring holds: the trig's own locks and its note come after them.
- Every other mix (a scene key, a mute, a knob, a Part or pattern change)
  sends at once.
- USB MIDI carries the same messages as DIN.

## Storage

One 4,096-byte table per Part: `scn_lib`, 64 slots (bank × 4 + Part) in
`.bss` (262,144 B), filled with `0xff` at first use. Every site reads the
displayed Part's slot in the current bank (`msc_a0`). The scene clipboard
(256 B) and two mix-state longs are `.data`. The module writes no Part byte
(Part `+0x1712..+0x1832` is the LFO designer records,
`docs/firmware/PARTS.md`), so KITS' `PWSKIP` is 0 beside it.

- **`scenes.work`** in the project directory, beside `kits.work`: 16 bytes
  (`MSCW`, version 1, payload length 262,144, CRC-32 of the payload) then the
  64 slots. Written whole after the bank writer and before the project store
  when a lock changed; `scenes.strd` is its copy at the project store and is
  copied back at a project reload. STORE (`modules/store`) supplies the events
  and the file calls. A file with another version, length or a failing CRC is
  never written over (`scn_nowrite`); the banks it would have filled are empty.
  A missing file is empty. A new project is empty and due for writing.
- **CS1 copy**: `0x100fbdf0..0x100ffe00` (16,400 B): `SCS1` (written last),
  the bank, the sum of the bank and every long of the four tables, a reserved
  long, then the current bank's four tables. Rewritten on every edit and when
  stock copies a bank into CS1; at power-up, after stock's restore, it replaces
  that bank's tables when magic, bank and sum hold, and otherwise that bank is
  read from `scenes.work` at the first masked load. Stock keeps an unsaved
  audio scene lock over a power cycle the same way (`docs/firmware/MIDI_SCENES.md`
  section 8). Taken from the top of PLOCKS P2's range (its `NV_MAX` is 4,768).
- **Part Clear** empties the Part's slot. Part Save and Part Reload leave the
  locks as they are (B31 is not carried).
- An edit marks the Part changed the way a stock editor's store does
  (`bank+0x95048`, `0x100b145e`, `bank+0x9b332`, `0x100f8598`, the refresh at
  `0x40027e00`); without that SAVE PROJECT does nothing for the project.

Not done: a Kit carrying its Part's locks (`kits.work` version 2), the
conversion of 2.x projects, the on-unit prompt for a refused file, and Part
Paste and bank-copy rows.

## Differences from MIDISC2.1 (phase 1)

| 2.1 | here | why |
|---|---|---|
| a lock edit marks the Part unsaved and the project dirty, and writes the Part into its saved copy (B31) | the flags are set; no saved-copy write | the locks are in `scenes.work` and CS1, not in the Part |
| CLEAR / COPY / PASTE SCENE carry MSC only in MIDI mode; from the audio tracks they move the audio locks alone, and `scn_clip` keeps the last MIDI-mode copy | the rows carry MSC in either mode: the whole scene, both halves | a copy from the audio side then a paste from the MIDI side joined two scenes' locks (one scene's audio, an older scene's MIDI); user report. The two lock tables stay separate. `b29acopy`, `b29aclear` check it, against the predicted values only |
| the scene clipboard starts as zeros | starts as `0xff` | a PASTE SCENE after an audio-only COPY SCENE gives his table zeros (a lock at 0 on every flat), here none |
| the mix follows the Part the sequencer plays: `engine_follow` reads the engine latch (bank `0x80001828`, Part `0x80001829`) each playback step and re-mixes in the same step | the same latch, read each playback step while SCHED `0x800065b8` is 1, the mix in the same step | `sw`/`swn` match his MIDI out except the switch burst: ours at the take (79 at frame 51,229), his at the sequencer commit (50,490), 739 frames earlier; `tg`/`tg2` match frame for frame; `swd` measures the same-step re-mix at a DIRECT pattern jump |
| a context key (the sparse blob's contents) decides whether a mix may reuse its state; the XF-changed test runs only once a mix has run | a due flag (set by a target change, a load, a Kit load, Part Clear) and the XF-changed test | the tables are in `scn_lib`, not in a Part blob |
| a scene pressed on the MIDI tracks and held across MIDI: the audio page shows no locks and LEV, as stock does | the audio page shows the held scene's locks and XLV, as a fresh press does | stock sets the audio lock view (`0x460d1694`: 1 A, 2 B) only in the scene press handlers `0x40054c80` / `0x40054c5c`, which return at once in MIDI mode, and the MIDI key's handler (`0x40055548`) does not set it. `scn_mkey` on the handler's tail sets it as a fresh press in the new mode would (the held scene on the audio side, 0 on the MIDI side) and redraws the overlay. ✅ `verify_scenes` `hm`, `ha`, `hb` under the port: LCD plane, LED rows and levels equal to a fresh press, and the UI block `0x460d1680..+0x180` equal; stock differs in `ha` and `hb` and matches in `hm` (the MIDI side does not read the view). User report, 12 Nov 2026 |
| with no lock on either scene, the mix writes the Part's value to the record and sends nothing: a CC a lock moved stays at the lock's value until a knob or a trig sends it | when that write changes the record, the Part's value is sent | the CC returns to the Part's value when no scene locks it any more (#1096, reported by gph123123, who ran a variant of this change on an MKII). The record bytes, the table and the clipboard are 2.1's; only the wire differs. ✅ port, `verify_scenes` `bfree` (ours only): CC 1 on the wire 100, 40, 69, 100, 40, 0, 100, 0; the module before the change sends the same without the last 0, and fails it. The whole gate passes on `midi-scenes` (generated project, no `--oracle`). Not run on a unit in this form |
| a scene muted with FUNC + SCENE still morphs the MIDI tracks | a muted scene counts as unlocked, as stock's audio morph treats it (`0x80000006` / `0x80000007`); with both muted every CC takes the Part's value and the fader sends nothing; the toggle (`0x4004d93c`, `0x4004d91c`) mixes at once | sambanks/octabam#1460. `verify_scenes` `bmute` (ours only) |
| a fader move sends every value of every CC it passes, in order | the newest value of each, at the speed the cable takes them ("What a fader move sends") | the queue put the receiver, and any note, over half a second behind a quick move with eight CCs. `verify_scenes` `lag`, `lagslow`, `lagplay` (ours only) |
| the mix refreshes the MIDI track records' setup bytes (`+0x1e..+0x43`) from the Part | not done | stock's apply already copies them; no scenario differs |

## Open

- His freeze twin and sparse blob (Part `+0x1712..+0x1832`) are the LFO
  designer records of audio and MIDI tracks 2-8 (measured under the port, 10
  Oct 2026; `docs/firmware/PARTS.md` section 9,
  `docs/contributing/FAILURE_MODES.md`). The rewrite writes no Part bytes
  except in one case: reading a 2.x project (no `scenes.work`), the Part copy
  whose blob held up gets its design area set to what stock Part Clear leaves
  (✅ measured under the port: zeros, the last 16 bytes `0xff`). The original
  designs are not recoverable. The wiped Part is not marked changed; the
  next normal Part save writes it.
- Phase 2: B19–B27 beyond Part Clear.
- B33: 📖 his 2.1 moved the scene scratch off the native clipboard addresses and restored the recorder and master playback descriptors that earlier caves overwrote. This module has no cave in ROM and no scratch at a stock address; whether any other 2.1 crash fix has a counterpart is not checked beyond that.
- The oracle image is not in the repository and is not built by `make`: `verify_scenes.py --oracle MAIN21.raw` (or `OT_MSC21_IMAGE`) takes one made from his repository at `52eaab0` (his own build; not re-run here after the submodule left). `make check` runs the scenarios on our image and stock's.
- Hardware: MIDISC 2.0 ran on bkkbrls-del's unit in the `ok-ms` image.
  The MIDISC 2.1 reimplementation has not run on hardware.
