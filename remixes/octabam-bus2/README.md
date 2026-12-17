# octabam-bus2

[octabam-bus](../octabam-bus/README.md) with the delay and reverb on their own stereo returns.

- All of T1–T7 play normally and send to the buses with SEND on FX2 (`DEL`, `REV`).
- Any track's FX2 can be changed to the stock DELAY and back.
- The delay and reverb return into MAIN, or into T8's input with MASTER TRACK on.
- The delay and reverb controls are in the TEMPO window, stored per bank and Part in `auxbus.work`.
- Hold a scene and turn a control in TEMPO to lock it to that scene. Push the knob with the scene held to clear it. Scene copy, paste, clear and undo include these locks.

## Limits

- Sends are pre-fader. Turn `DEL` and `REV` down to stop feeding the effects.
- A Kit includes the Part's bus settings and scene locks. `kits.work` is version 3; an `octabam-bus` image refuses it and leaves it untouched.
- Bus settings from an `octabam-bus` project are not imported; the buses start at their defaults.
