# octabam-bus2

[octabam-bus](../octabam-bus/README.md) with the delay and reverb on their own stereo returns.

- All of T1–T7 play normally and send to the buses with SEND on FX2 (`DEL`, `REV`).
- Any track's FX2 can be changed to the stock DELAY and back.
- The delay and reverb return into MAIN, or into T8's input with MASTER TRACK on.
- The delay and reverb controls are in the TEMPO window, stored per bank and Part in `auxbus.work`.

## Limits

- Sends are pre-fader. Turn `DEL` and `REV` down to stop feeding the effects.
- The bus controls have no scene locks, crossfader, copy/paste or return levels yet.
- Bus settings from an `octabam-bus` project are not imported; the buses start at their defaults.
