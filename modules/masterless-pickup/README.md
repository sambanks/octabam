# MASTERLESS PICKUP

Allows up to 8 Pickup machines to record, loop, and overdub at completely independent lengths without ever changing Master Tempo or locking tracks into a Master/Slave hierarchy.

## How to use it

- Controlled live at **MAIN MENU > BRAIN > SETTINGS > MASTERLESS PICKUP > ENABLED** (default: **ON**, saved per card, applies live without rebooting).
  - **ON**: Each Pickup track records into its own recorder buffer (slots 128–135) at any length. Master Tempo (`0x80001814`) is never modified on record-stop or Pickup resume, no track is crowned Master Pickup, and overdubbing never aborts with `P%d DUB ABORTED`.
  - **OFF**: Restores 100% stock Octatrack Master/Slave Pickup behavior.
  - **Live toggle timing:** flipping `ENABLED` while Pickup loops are already playing does not interrupt active loops mid-bar. Flipping **OFF → ON** clears any existing Master Pickup state (`MASTER_TRK = -1`, `MASTER_LEN = 0`) on the next Pickup playback start or stop event, leaving the current Master Tempo untouched. Flipping **ON → OFF** restores stock Master crowning and tempo calculation on the next Pickup record-stop / playback start.
- For free-length unquantized looping on a Pickup track, set `REC SETUP 1` `RLEN = MAX` and `TRIG = ONE2` so pressing `[REC1]` starts recording and pressing `[REC2]` closes and loops immediately.
- **Tempo changes and timestretch:** every recorded Pickup slot is stamped with the current Master Tempo (`slot->tempo` at `+0x114`) and stock's `ATTR TIMESTRETCH = ON`, so changing Master Tempo after recording stretches all running Pickup loops cleanly when `SRC` Page 2 `TSTR` is `AUTO`/`NORM`/`BEAT`. To disable timestretch on a Pickup buffer, set `TSTR = AUTO` and turn **OFF** `TIMESTRETCH` in `AED > ATTR`. Resuming a Pickup track always preserves the current Master Tempo.

## How it works

Stock OS 1.40C links Pickup machines to Master Tempo and a single Master Pickup track at four ColdFire sites; `mp.s` (126 bytes in DRAM, 0% DSP) installs four gated detours that each check `ENABLED` first and fall through to the exact displaced stock instructions when `OFF`:

1. **`0x40095f22` (`mp_rec_finish`, inside `finish_recording_metadata`):** when finishing a Pickup recording (`d3 == 0`), clears `d4` (suppressing the tail `jmp set_tempo` at `0x40095f80`) and jumps into stock's `0x40095f4c` path, which reads current `TEMPOx24` (`0x80001814`) and calls `0x40099090(slot, TEMPOx24, len)` to stamp `slot->tempo` (`+0x114`). Non-Pickup recordings (`d3 != 0`, Flex/Track recorders) run stock untouched.
2. **`0x4000527e` (`mp_resume`, inside `pickup_resume`):** skips `jsr set_tempo` (`0x4009c708`) when resuming a Pickup track, leaving the pushed argument on the stack for the epilogue's `lea %sp@(20),%sp` at `0x400052c4`.
3. **`0x4000f7c4` (`mp_play_start`, Pickup playback start):** clears `MASTER_TRK` (`0x400d7c4c` = `-1`) and `MASTER_LEN` (`0x461054f0` = `0`) and rejoins stock at `0x4000f820` (preserving `%a0`, the track's own start position), so no Pickup track is ever crowned Master and no other Pickup track snaps its playhead to another track's length.
4. **`0x400067f2` (`mp_recrown`, Pickup stop/re-crown):** jumps to stock's clear path (`0x400067d8`) when a Pickup stops so another track is never promoted to Master.

## Guards and limits

- **Non-Pickup recordings unaffected:** `mp_rec_finish` explicitly checks `tst.l %d3; bne` before altering metadata, so Flex/Track recordings follow stock untouched.
- **Zero per-frame / DSP overhead:** the detours only execute on Pickup record-finish, start, resume, and stop events; no frame-interrupt or DSP code is added.
- **Safe across all 8 tracks and live toggle:** toggling `ENABLED` between `ON` and `OFF` at runtime is safe in both directions; when `OFF`, all four detours replay their exact displaced stock instructions.
- **Clean tempo changes:** stamping `slot->tempo` (`+0x114`) with current `TEMPOx24` (`0x80001814`) guarantees a valid non-zero tempo on every recorded Pickup slot so playback starts at exact 1.000× speed and per-track `TSTR` (or `AED > ATTR > TIMESTRETCH = OFF`) behaves cleanly if Master Tempo is changed later.
