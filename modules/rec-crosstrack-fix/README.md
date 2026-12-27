# `rec-crosstrack-fix` — REC CROSS-TRACK FIX

<!-- no-screen: REC CROSS-TRACK FIX corrects an active-recorder lookup bug in OS 1.40C and adds no menus, pages, or popups. -->

Fixes a bug in stock OS 1.40C where reading, viewing, or saving an actively
recording track buffer (`RECORDING1`–`RECORDING8`) while another track is
selected on the front panel returns `0` frames and reads the silent dummy page.

`Kind.CF_PATCH`: one 6-byte in-place instruction fix in `0x40005f54`, zero ROM
cave bytes, zero DRAM bytes, zero DSP words, and no panel changes.

## What changes for a musician

In stock OS 1.40C, while Track 1 is recording a fresh first-pass take into
`RECORDING1`, selecting any track other than Track 1 on the front panel makes
`0x40005f54(rec)` read the newly selected track's idle recorder state instead of
`RECORDING1`'s:

- Viewing `RECORDING1` in the Audio Editor while another track is selected shows
  an empty `0`-frame buffer instead of the growing live waveform;
- Saving an active `RECORDING1`–`RECORDING8` take (`SAVE THIS RECORDING`) from a
  cross-track slot writes `0` frames;
- Pool-reader engines such as **GRANULAR** resampling a live `RECORDING1`–`RECORDING8`
  take from another track drop to silence whenever you switch tracks on the panel
  to adjust filters, effects, or scenes.

With **REC CROSS-TRACK FIX**, the page-aware pool reader, `SAVE THIS RECORDING`,
the Audio Editor, and cross-track live-buffer engines keep reading the right
active `RECORDING1`–`RECORDING8` take regardless of which track is selected on
the front panel.

## How it works

Whenever `0x40004268(rec)` reports that recorder `rec` (`0..7`, for pool slots
`128..135`) is actively recording, five stock sites call `0x40005f54(rec)` to
read the buffer's live available frame count:

- `0x4009499c` (`0x400949d8`): the page-aware `FLEX` pool reader (called by
  `SAVE THIS RECORDING` `0x40021070`, Audio Editor waveform/preview readers, and
  **GRANULAR**);
- `0x40095984` (`0x400959c6`): the Audio Editor's sample preview chunk reader;
- `0x4006e3e6` (`0x4006e3f2`): the Audio Editor's live bar/length readout;
- `0x4008e420` (`0x4008e434`) and `0x4008e508` (`0x4008e51e`): the Audio Editor's
  live waveform peak bounds helpers.

Unlike its sibling `0x40004268(rec)` (which indexes `0x80004f18` and
`0x80004f1c` by its stack argument `rec`), `0x40005f54` loads `rec` (`16(%sp)`)
into `%a1` at `0x40005f5c` and uses `%a1` at `0x40005fb6` and `0x40005fca`, but
at `0x40005f66` executes `mvz.b 0x100b14cc,%d1` (`73b9 100b 14cc`), loading
`UI_TRACK` instead of `%a1`.

This module replaces those six bytes at `0x40005f66` with:

```asm
move.l  %a1,%d1         | 2209: use the caller's recorder index
moveq   #7,%d0          | 7007: %d0 is overwritten at 0x40005f6c
and.l   %d0,%d1         | c280: clamp to recorder 0..7
```

## Gate

`tools/verify/verify_rec_crosstrack_fix.py` checks:

1. Under Unicorn against `0x40005f54`, all `64` `(rec, UI_TRACK)` pairs across
   both recorder ping-pong banks, fresh takes (`prev_len == 0`), and overdubs
   (`prev_len > 0`), confirming stock fails all `56` cross-track pairs while the
   patched routine passes all `64`.
2. Under `ot_emu` with both DSP cores and live audio input, an active first-pass
   `RECORDING1` take while switching the front panel across `T1`–`T8`, verifying
   that stock `0x40005f54(0)` returns `0` and `0x4009499c(128, frame, 1)`
   returns the silent dummy page `0x40a955e0` on `T2`–`T8`, whereas the patched
   image returns the live recorded stereo audio pages across all eight panel
   track selections.
