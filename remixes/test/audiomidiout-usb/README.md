# audiomidiout-usb test — AUDIOMIDIOUT with USB MIDI TRACKS

The stock effects, USB, USB MIDI TRACKS and AUDIOMIDIOUT. The retrig call
operand `0x4000421e` is AUDIOMIDIOUT's `amo_retrig`, which jumps on to USB MIDI
TRACKS' `utm_retrig`, which jumps to stock's handler.

AUDIOMIDIOUT's `MIDI DEST` sends through USB's detour of the MIDI OUT entry (`BOTH`), past it
(`DIN`) or to USB MIDI's queue alone (`USB`): `verify_audiomidiout.py` reads both outputs for each,
and with `DIN` USB MIDI carries USB MIDI TRACKS' note alone.
