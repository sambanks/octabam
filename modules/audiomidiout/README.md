# `audiomidiout` -- AUDIO MIDI OUT

Audio tracks T1..T8 play MIDI notes on the DIN MIDI OUT and, in a remix with USB, on USB MIDI too. Each audio trig sends a note-on, and a note-off follows a fixed gate later. The channel is set per pattern and per track. A track set to OFF, the default, sends nothing.

## Use

On an MKI, `[FUNC]` + `[BANK]` opens PATTERN SETTINGS. Each tab T1..T8 has a seventh row, `MIDI OUT`, below the five stock rows, so the list scrolls (six rows show at once).

| value | what the track sends |
|---|---|
| `OFF` | nothing (the default) |
| `1`..`16` | its notes on that MIDI channel |

Turn the encoder to step the value, or press the row's key to go to the next one (`16` wraps to `OFF`), as with TRIG QUANT. The value belongs to the pattern shown in the window and to the tab's track. An edit marks the bank as changed. Closing the window writes the table to the card, so it survives a power-off without SAVE PROJECT; SAVE PROJECT also keeps it in the saved project.

Each note is:

- **pitch:** 60 (C4) plus the whole semitones the PTCH display shows. PTCH is the pitch on the PLAYBACK page, including a lock or a chromatic trig. PTCH 0.0 is note 60, -12.0 is 48 and +12.0 is 72. A fraction is dropped as the display drops it: +3.4 plays 63 and -3.4 plays 57. In the parameter's raw value (64 + 5 per step of a semitone, a tenth of 0.2 per raw step) the note is `60 + (raw - 64) / 5`, truncated toward zero. That is the conversion stock's PTCH formatter `0x4003b4b0` prints (`%c%d.%d`: the sign, `|raw - 64| / 5`, then `(|raw - 64| mod 5) * 2`).
- **velocity:** 100.
- **length:** 160 frames, about 58 ms.

A muted track sends no new note-on, whichever way it is muted: stock's mute, a PATTERN MUTE layer, or another track soloed (the track is soloed out). The module reads stock's mute/solo word (`0x80000008`: bits 8-15 mute, bits 0-7 solo), which PATTERN MUTE republishes as GLOBAL or PATTERN, so it needs neither PATTERN MUTE nor MUTE MODES in the remix and follows MUTE MODES' silenced set in every mode (including OTFX and DT, where the sequencer keeps running). A note already sounding when the track is muted still ends at its gate; unmuting sends notes again from the next trig. The check sits in the note-on only, after the fast exit, so a track with MIDI OUT on OFF pays nothing for it.

A repeat (retrig) closes the note and sends it again. A new trig on the track closes the previous note first. A pattern change closes every note at once. So does a track that stops being rendered, after a machine, Part or project change.

The notes go out on DIN. In a remix with USB they also go out on USB MIDI while a host has the interface configured: USB's detour at stock's MIDI OUT entry queues each message for USB MIDI, then sends it on to DIN unchanged. Nothing filters them.

## Limits

- **TRACK PATTERNS.** The channel is read from the pattern the sequencer plays (`0x800065bd` bank, `0x800065be` pattern), not from a track's own pattern. A track playing another pattern under TRACK PATTERNS sends on the channel set for that track in the global pattern.
- **AUDIO NOTE OUT = EXT.** With the stock setting AUDIO NOTE OUT on EXT, a `[TRIG]` key that previews a track also sends the stock note (24 + track, velocity 127) on the track's AUDIO channel. The two notes are separate. Leave AUDIO NOTE OUT on INT to hear only this module's notes.
- **Machines that render themselves.** A track whose machine renders its own audio (CX OSC, OCTA-303, WAVE) sends nothing: the module listens at the stock sample renderer.
- **No velocity or length setting.** Velocity is always 100 and the gate always 160 frames.
- **USB MIDI TRACKS.** The two modules can share a remix. Both hook the renderer's retrig call (`0x4000421e`): it stays this module's `amo_retrig`, which jumps on to USB MIDI TRACKS' `utm_retrig`, which jumps to stock's handler. A START needs no chain: USB MIDI TRACKS' kind table entries run its `utm_render`, which jumps to `0x40004008`, where this module's detour is. Each module sends its own notes, so on a track with a MIDI OUT channel and SEND on, a START and each retrig send both: this module's PTCH note on DIN (and USB through USB's mirror), and USB MIDI TRACKS' CCs and its slot note on USB, on the track's TRIG CHANNEL. A host on USB therefore gets both notes.
- **Power-off with the window open.** The table is written when PATTERN SETTINGS closes. An edit in a window that is still open when the power goes is lost.

## How it works

| site | what | hook |
|---|---|---|
| `0x40004008` | the stock sample renderer's entry (`lea -48(%sp),%sp ; movem.l %d2-%d7/%a2-%a6,(%sp)`) | `amo_render` (a `jmp` detour; it replays the two instructions and resumes at `0x40004010`) |
| `0x4000421e` | the renderer's `jsr 0x4000f450`, the voice restart on a retrig | `amo_retrig` (then `utm_retrig` when USB MIDI TRACKS is in the remix, then stock's handler) |
| `0x400d0f60 + 0x1c * (k-1)` | the row count of PATTERN SETTINGS' tabs T1..T8 | poked from 6 to 7 |
| `0x400d0f78 + 0x1c * (k-1)` | the tabs' row table pointer (stock `0x400d12b8`, shared by T1..T8) | `amo_rows`: stock's six rows, then `MIDI OUT` |
| `0x40082ef8` | PATTERN SETTINGS' close (`tst.l 0x460fab34`); every way out of the window runs it | `amo_close` (a `jmp` detour; it replays the test and resumes at `0x40082efe`) |
| STORE's events | `audiomidi.work` at load, save, store, reload and power-up | `amo_st_*` (client 12) |

**The note.** The packer calls a track's renderer twice a frame. The second call (`end` = 16) runs every frame. On a START frame, bit 4 of the nibble byte `0x46104d0c[t]` is set. On that call `amo_render` reads the channel from `amo_tab[(bank * 16 + pattern) * 8 + t]`. It takes PTCH from the high byte of the frame's parameter record (pointer `0x800062a8`) and queues `9(ch-1) note 100`. It then counts the gate down on each later second call and queues `8(ch-1) note 0` on the channel the note-on used.

**Closing.** The module keeps one note per track (`amo_state`: note + 1, channel, frames left). A START, a retrig, a change of the playing pattern and the sweep (a track missing from a frame's calls) close the note before anything else.

**The wire.** Nothing is sent from the frame interrupt. `amo_put` writes the 3-byte message into `amo_ring` (256 slots). `amo_post` posts `amo_kick` through stock's deferred-call queue (`0x40000c3c`, record type 21). The engine queue forwards that job to the sys task, the task that handles the panel's keys, so `amo_kick` only moves three-byte messages and never waits ([TRAPS](../../docs/contributing/TRAPS.md#trap-job21)). At most one post is outstanding. `amo_kick` sends each message with stock's MIDI OUT entry `0x40010bc8(3, buf)`. With USB in the remix, its detour of that entry mirrors the message to USB MIDI. A full ring drops the message (`amo_dbg + 24` counts drops).

**Frame cost.** `amo_render` runs twice a frame for each of the eight tracks. Before it saves any register it returns to stock's prologue for the frame's first call and for a track past T8. It does the same for a second call when no note is pending, nothing is queued and the playing pattern's eight MIDI OUT bytes are all OFF (two longword tests on `amo_tab`). Only a remix with a channel set, or a note still sounding, pays for the pattern check, the sweep and the register save. `amo_dbg + 0` counts the second calls that did not take the exit.

**The row.** A row is 24 bytes: name, 0, edit, display, 0, 0. The window calls `edit(delta)` with the encoder's delta, or `edit(0)` for a key press. It calls `display()` for the value's text. `amo_edit` and `amo_disp` address the shown pattern (UI bank `0x100b14ce`, pattern `0x100b14d0`) and the tab's track (`0x40081ef8`). They set stock's bank-edited flags (`bank + 0x9b332`, `0x100f8598`) as stock's TRIG QUANT row (`0x40081fe8`) does.

**The file.** `amo_tab` is 2048 bytes: 16 banks × 16 patterns × 8 tracks, one byte each (0 = OFF, 1..16 = channel). It is held in the runtime's DRAM. `audiomidi.work` sits beside the bank files: `AMOW`, version 1, payload length 2048, CRC-32 of the payload, then `amo_tab`. It is written when PATTERN SETTINGS closes after a MIDI OUT edit, at the bank writer's end and before the project store when an edit is due. The store copies it to `audiomidi.strd` and a reload copies it back. Every project load reads it, and a project without one reads all OFF. STORE lists a file that does not match in its refusal prompt (`AUDIO MIDI OUT NOT LOADED`) and never writes over it.

**Power-up.** The firmware does not run a project load at power-up. It restores the current bank from battery SRAM (CS1) and reads the other banks from their files (STORE's `fromcs1`, then a masked load without the current bank). `amo_tab` has no CS1 copy: stock leaves no room there, every free byte is claimed. So `amo_st_fromcs1` notes the bank and `amo_st_loadmask_pre` adds it to that load's mask, and the whole table comes from `audiomidi.work`, as PATTERN MUTE does when its CS1 copy is missing. Before this, the current bank's channels came back OFF after every power cycle, saved or not.

## Gate

`tools/verify/verify_audiomidiout.py` runs the image under the port. It checks the seven rows and the scroll, the edit and display of `OFF`..`16`, the pitch over PTCH raw 0..127 against the formatter's whole semitones, a note-on and note-off on DIN on every channel 1..16, the note closing on a pattern change, the same notes in USB MIDI's queue when USB is in the remix, and the file's save and load. In `audiomidiout-usb` (with USB MIDI TRACKS) it checks that a retrig runs `amo_retrig`, `utm_retrig` and stock's handler in that order and that a START puts both modules' notes in USB's queue. A third boot edits MIDI OUT in the window and closes it without SAVE; then a power cycle (CS1 kept, the firmware's own power-up load) must bring back the saved and the unsaved edits in the current bank, and another bank's.
