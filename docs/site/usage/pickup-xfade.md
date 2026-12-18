## What it does

PICKUP XFADE removes the loop-point click on **Pickup Machine** tracks without
forcing you to add fade-in or fade-out dips that swallow the downbeat. When you
close an initial Pickup loop or punch an overdub in and out with the default
`FIN = 0` and `FOUT = 0`, PICKUP XFADE crossfades a short `5.8 ms` (`256`-sample)
window of live audio across the loop boundary so the end of the loop flows
smoothly back into sample `0`.

It adds no menus or knob settings and leaves `STATIC`, `FLEX`, `THRU`, and
`NEIGHBOR` tracks untouched.

## Using Pickup Machines with it

Operate Pickup Machines with `REC1` and `REC2` as normal:

- **Initial loop to Play (`REC1` then `REC2`):** Leave `FIN` and `FOUT` at `0`
  in **RECORDING SETUP 2**. As soon as the loop closes, the live input
  continuing past the loop end crossfades smoothly into the start of the
  recorded buffer, so sustained chords, bass notes, pads, and room tone wrap
  across the seam without a pop.
- **Initial loop straight to Overdub (`REC1` then `REC1`):** The start of the
  first take fades in underneath your continuing live playing at the wrap point
  instead of snapping in at full level.
- **Overdubbing (`REC1` / `REC2` while looping):** Punching an overdub in and
  out tapers the new layer in and out smoothly while keeping existing loop
  layers at exact unity gain across repeated passes.
- **Custom `FIN` / `FOUT` values:** If you raise `FIN` or `FOUT` above `0` for
  a deliberate swell or gap, your chosen fade times stay in effect and PICKUP
  XFADE only smooths any sharp step remaining right at the loop wrap.
