# MASTERLESS PICKUP

Allows up to 8 Pickup machines to record, loop, and overdub at completely independent lengths without ever changing Master Tempo or locking tracks into a Master/Slave hierarchy.

## How to use it

- Controlled live at **MAIN MENU > BRAIN > SETTINGS > MASTERLESS PICKUP > ENABLED** (default: **ON**, saved per card, applies live without rebooting).
  - **ON**: Each Pickup track records into its own recorder buffer (slots 128–135) at any length. Master Tempo (`TEMPOx24`) is never modified on record-stop or Pickup resume, no track is crowned Master Pickup, and overdubbing never aborts with `P%d DUB ABORTED`.
  - **OFF**: Restores 100% stock Octatrack Master/Slave Pickup behavior.
- For free-length unquantized looping on a Pickup track, set `REC SETUP 1` `RLEN = MAX` and `TRIG = ONE2` so pressing `[REC]` starts recording and pressing `[REC]` again closes and loops immediately.

## How it works

Stock OS 1.40C links Pickup machines to Master Tempo and a single Master Pickup track at four ColdFire sites; `mp.s` (126 bytes in DRAM, 0% DSP) installs four gated detours that each check `ENABLED` first and fall through to the exact displaced stock instructions when `OFF`:

1. **`0x40095f22` (`mp_rec_finish`, inside `finish_recording_metadata`):** when finishing a Pickup recording (`d7 == 0`), stamps `slot->tempo` (`0x110(%a2)`) with the current `TEMPOx24` (`0x800000a8`) and jumps directly to the epilogue (`0x40095f86`), bypassing both the guessed-BPM calculation and the tail `jmp set_tempo` (`0x40095f80`). Non-Pickup recordings (`d7 != 0`, Flex/Recorder) run stock untouched.
2. **`0x4000527e` (`mp_resume`, inside `pickup_resume`):** skips `jsr set_tempo` (`0x4009c708`) when resuming a Pickup track.
3. **`0x4000f7c4` (`mp_play_start`, Pickup playback start):** clears `MASTER_TRK` (`0x400d7c4c` = `-1`) and `MASTER_LEN` (`0x461054f0` = `0`) and jumps to the non-slave playback path (`0x4000f830`), so no Pickup track is ever crowned Master and no other Pickup track snaps its playhead to another track's length.
4. **`0x400067f2` (`mp_recrown`, Pickup stop/re-crown):** clears `MASTER_TRK` and `MASTER_LEN` when a Pickup stops so another track is never promoted to Master.

## Guards and limits

- **Non-Pickup recordings unaffected:** `mp_rec_finish` explicitly checks `tst.l %d7; bne` before altering metadata, so Flex/Recorder recordings follow stock untouched.
- **Zero per-frame / DSP overhead:** the detours only execute on Pickup record-finish, start, resume, and stop events; no frame-interrupt or DSP code is added.
- **Safe across all 8 tracks and live toggle:** toggling `ENABLED` between `ON` and `OFF` at runtime is safe; when `OFF`, all four detours replay their exact displaced stock instructions.
- **No crash on tempo change:** stamping `slot->tempo = TEMPOx24` guarantees a valid non-zero tempo on every recorded Pickup slot so playback starts at exact 1.000× speed and per-track `TSTR` behaves cleanly if Master Tempo is changed later.
