# `lfo-rest` — LFO REST

Frees ColdFire time every frame. A track LFO whose depth is 0 no longer
runs its waveform or writes its destination. Nothing on the panel
changes, and nothing you hear changes.

`Kind.CF_PATCH`: one detour into the frame builder's LFO loop, no setting.

## What you hear

Nothing different. An LFO at depth 0 moves nothing in stock either. Its
phase keeps running, so when you turn its depth up, or a lock does, it is
where stock's would be.

## How it works

The frame builder runs all 24 track LFOs every frame
([LFO.md](../../docs/firmware/LFO.md)), whatever their depth. For each one
it advances the phase, calls the waveform, stores the result, and writes
`destination + DEP × value` back to the destination. At DEP 0 that write
gives the destination its own value back.

After the phase is stored, `rest.s` (`0x4000d014`) checks four things.
When all four hold, it jumps to the end of that LFO's pass:

- DEP is 0;
- the TRIG mode stores the waveform every frame, with or without a trig;
- the waveform is not RND;
- PMTR is below 30.

So the next frame with a depth above 0 calls the waveform and stores it
before reading it. That is why a HOLD-type mode runs stock's path: its
value is kept from the trig. RND runs stock's path too, because its
generator is shared. PMTR 30 to 34 are CX OSC's own destinations, which
keep words of their own through the depth.

## Limits

- An LFO with depth, a HOLD-type mode, RND or a CX OSC destination costs
  what stock costs.

<!-- no-screen: Skips idle LFO waveforms without adding controls. -->
