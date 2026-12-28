# SLIDE REST

Saves ColdFire time on each audio track whose parameter slide deltas are all
zero. No controls change. A track with any nonzero delta follows the stock
interpolation loop.

The [step record](../../docs/firmware/STEP_LOCKS.md) carries 32 bytes of
slide deltas per track at `0x80001658`. Stock interpolates six pairs in the
playback record and nine in the DSP record. A zero delta leaves the input
halfword unchanged. The ramp update after each track still runs.

The detour at `0x4000cbfc` checks all eight longwords. For an empty record it
advances both cursors to the last pair and lets stock process that pair.
This leaves the same registers at the ramp update. The loop starts with
MACSR `0xb0` and clears both interpolation accumulators after each pair.

<!-- no-screen: The frame interrupt skips empty slide records without changing the slide editor or its display. -->
