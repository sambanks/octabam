# `delay-rest` — DELAY REST

Frees ColdFire time every frame on tracks whose DELAY is silent. That
covers tracks with another FX2, and DELAY tracks whose SEND is at 0 and
whose echoes have died away. The freed time is time the frame interrupt
no longer spends, so there is more room for FLEX voices and the ColdFire
machines before the unit stalls. Nothing on the panel changes.

`Kind.CF_PATCH`: four detours into stock's delay routine, no setting.

## What you hear

Nothing different. A resting track's dry signal goes through stock's own
mix, at stock's levels and ramps. The one difference is below hearing.
After a DELAY has been fed, stock's filter never settles back to exact
zero and leaves a residue a few 24-bit steps away from it. A resting track
leaves that residue out. It is within −120 dBFS. A DELAY that was never fed
and any other FX2 rest bit for bit as stock plays them.

A track starts to rest 4 s after its SEND is at 0 and its echoes are
below −120 dBFS. It stops resting in the frame its SEND opens.

## How it works

Stock's delay routine (`0x400031a0`, [COLDFIRE_DELAY.md](../../docs/firmware/COLDFIRE_DELAY.md))
runs all eight tracks every frame, whatever their FX2. For each track it
does the following:

1. Starts an eDMA read of the ring's two taps into a scratch buffer. The
   read starts while the previous track is being worked on.
2. Waits for that read to finish.
3. Filters the taps.
4. Mixes the dry input, the wet taps and the feedback.
5. Starts an eDMA write of 16 stereo words back into the ring.

The transfers and the waits on them take most of the routine's time,
about 45 µs of a 363 µs frame on a MKII.

A track can rest when nothing it does changes anything. Its SEND gain is
0 at both ends of the frame, so nothing enters the ring. Its taps and its
filter state are silent, so nothing comes out. "Silent" means every word
lies within 2,048 counts of zero. Such a frame writes silence into the
ring. After 11,025 such frames in a row, which is one lap of the ring,
every word of the ring has been written silent. The track then rests.

The silence check reads four words at a time. If all four are zero,
it skips the individual comparisons. Otherwise it checks each remaining
word against the same silence threshold, starting with that group.

A resting track's frame does these things:

- It skips the tap read. The read is started one track early, so the
  decision is made when the previous track is worked on.
- It skips the filter, and the filter's state stays as it was.
- It runs only the dry half of stock's mix loop: the same multiply of
  each dry word by the ramped dry gain, into the same accumulator, at
  the same EMAC mode. With the wet words zero and no ring write, that is
  all stock's loop would output, so the dry output is stock's bit for bit.
  The wet buffer and the other three gains are left alone; the gains for
  the next frame are stored by stock before the mix.
- It skips the ring write.

A skipped transfer leaves its eDMA channel's DONE bit as the last
finished transfer left it. Stock's waits on the read (`0x400035a8`) and
on the ring write (`0x40003780`) therefore pass at once.

The frame SEND opens, the rest ends. That frame's taps were not read, so
the buffer is zeroed in their place, which is what a silent ring would
have given. Stock's path runs from there, and the count starts again.

`rest.s` has the four detours: the prologue's read of track 0
(`0x4000332a`), the read of the next track (`0x400035b2`), the seam
before the filter (`0x4000362a`) and the ring write (`0x4000377a`).

## Limits

- TAPE ECHO cannot share an image with DELAY REST. It takes the routine
  at `0x4000361a` and writes the ring itself, so a ring this module counts
  as silent could be written behind its back. The build refuses the pair.
- A DELAY whose filter settles further than 2,048 counts from zero after
  it has been fed never rests. It keeps stock's path and costs what stock
  costs.
