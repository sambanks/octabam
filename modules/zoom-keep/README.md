# ZOOM KEEP

The audio editor keeps its zoom when a slice is auditioned, and every page (TRIM, SLICE, EDIT) keeps its own zoom and place in time across tracks. In SLICES trig mode a trig picks and plays a slice in the editor, and stock zooms the SLICE page out to fit the whole slice every time, so an edit zoomed in on a marker is thrown away at each audition. With ZOOM KEEP the zoom stays and only the slice start is scrolled into view.

Author: [8thmyth](https://github.com/8thmyth). ColdFire only, one linked DRAM unit (`zoomkeep.s`, a dozen instructions), no settings.

## How

Stock's slice select 0x40071668 calls the view fit 0x40077138(view, start, end, 0) at 0x40071712. A jsr detour there calls `zk_fitkeep` instead, which scrolls the slice start into view with the editor's own 0x40077004(view, &&frame) and returns 1 ("handled"), so the caller skips its own two scrolls. Nothing else changes: the selection, the marker and the voice are stock's.

## Every page keeps its zoom across tracks

Loading a sample into the editor (opening it, or a track key inside it) runs one routine per page that re-fits that page's view with the same fit `0x40077138(view, start, end, force)`:

- **TRIM** (`0x400ce724`): `jsr` at `0x4006f87c` in `0x4006f7a6`.
- **SLICE** (`0x400ceb14`): two branches in `0x40071a02` — `jsr` at `0x40071b10` when the sample has slices (`rec+1092 > 0`, fitting the selected slice's `start..end`), and `jsr` at `0x40071b38` when the sample has no slices (fitting `trim_start..trim_end`). An earlier version hooked only `0x40071b38`, which is why sliced tracks still re-fitted on SLICE in hardware T9 while TRIM and EDIT kept zoom.
- **EDIT** (`0x400cef60`): `jsr` at `0x40074110` in `0x4007409c`, and `jsr` at `0x40074216` in `0x400741c0`.

None of the five callers reads the fit's return value. `zk_loadkeep` stands in for all five calls. A view that has been fitted once since power-on keeps its zoom (`+0x10`) and clamps its first frame (`+0x18`) into the caller's `(start, end)` range with stock's 10-pixel margins (so unsliced tracks keep their place in time across tracks, and sliced tracks on SLICE keep their zoom while bringing the selected slice into view). The first load after power-on runs stock's fit: the views hold a default zoom of 3 at boot (measured), so a bit per view in `zk_seen` tracks whether each view has been fitted. LOCK EDIT positions the SLICE view itself after its open, as before.

### What stock `0x40077138` writes (disassembly of `1.40C`)

The entire view-fit routine `0x40077138..0x400771b2` (122 bytes) checks `0x4006da78()` (returning `-1` if no sample record), reads only `view+0x08` (width in pixels) and `view+0x10` (current frames/pixel, compared when `force == 0`), computes `((end - start) / (width - 24)) + 20` clamped to `1..20000`, and writes **only two fields** on the view struct:

- `view+0x10`: frames per pixel
- `view+0x18`: first frame (`start - 10 * frames_per_pixel`)

It does not write sample length, scroll limits, or any other view-struct field, so skipping stock's fit in `zk_loadkeep` leaves no other view field stale.

## Who calls what ZOOM KEEP changes (trap-stock-callee; asked in sambanks/octabam#1099 and #1154)

All 10 `jsr 0x40077138` call sites in `1.40C` were audited:

- **The slice select `0x40071668`** (`0x40071712` -> `zk_fitkeep`): one stock call, `jsr` at `0x4004f9d4` in `0x4004f8dc`, reached from `0x4005028e` (and statically `0x40050156`). Under the port: reached only on a SLICES-mode trig press (audition) or LOCK EDIT's own call.
- **The five sample-load page fits** (`0x4006f87c`, `0x40071b10`, `0x40071b38`, `0x40074110`, `0x40074216` -> `zk_loadkeep`): reached only through the editor's page sample-load routines (opening the editor or pressing a track key inside it); those routines have no direct callers and are reached only through the page records.
- **Four calls left stock:** three live-recording-growth fits (`0x4006f99e` TRIM, `0x40071652` SLICE, `0x4007433e` EDIT, which run only while a buffer is actively recording) and `0x40071d84` (SLICE menu slice creation/selection).

## Proof

- **Hardware (`UNIT`, 8thmyth's MKI):**
  - Slice audition zoom-keep verified on `OCTABAMHC` (14 Nov 2026).
  - TRIM and EDIT zoom-keep across ~40 track switches verified on T9 (before `0x40071b10` was added, SLICE re-fitted on sliced tracks).
  - Sliced SLICE track-switch fix (`0x40071b10`) verified on `METALFNGRZ 02` (7 Dec 2026): SLICE, TRIM and EDIT all keep zoom across sliced tracks, and SLICES-mode auditions keep zoom.
- **Emulator (`EMULATOR`, `tools/verify/verify_zoom_keep.py`):** `aedview` (slice auditions) and `aedtracks` (TRIM, EDIT, and both unsliced and sliced SLICE track switches across T1 and T2) pass under the ColdFire port.
