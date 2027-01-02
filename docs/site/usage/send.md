SEND is an FX2 effect that feeds a track into the shared delay and reverb. It
has two knobs: **DEL** for the delay and **REV** for the reverb. With both at 0
the track passes through unchanged. The delay and reverb play on their own
returns, not on the track.

Every track also has a DEL and a REV send on the TEMPO window's
[sends page](aux-control.md), whatever its FX2 is. On a track with SEND they are
the same two knobs: change one and the other follows. Use SEND's page for
parameter locks, scene locks and LFOs, which the sends page does not show. TAP
on the sends page sets whether SEND feeds the bus before or after the track's
fader and mute.

Changing FX2 from SEND to another effect leaves that track's two sends at 0. Set
them again on the sends page.

## Open SEND

In a new Part, FX2 is SEND on tracks 1 to 7 and the stock DELAY on track 8.
You can change any track's FX2 to DELAY and back in the FX2 chooser.

## Set the sends

- Raise **DEL** to feed the track into the delay, and **REV** to feed it into
  the reverb.
- To feed the delay's repeats into the reverb, raise the reverb's **DLY** in the
  [TEMPO window](tempo-bus.md).
- Track 8 does not send while MASTER TRACK is on.

## Parameters

| Knob | Range | Default | Function |
|---|---|---|---|
| DEL | 0–127 | 0 | this track's level into the delay |
| REV | 0–127 | 0 | this track's level into the reverb |
