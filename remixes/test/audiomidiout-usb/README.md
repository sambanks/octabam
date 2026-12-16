# audiomidiout-usb test — AUDIOMIDIOUT with USB MIDI TRACKS

The stock effects, USB, USB MIDI TRACKS and AUDIOMIDIOUT. The retrig call
operand `0x4000421e` is AUDIOMIDIOUT's `amo_retrig`, which jumps on to USB MIDI
TRACKS' `utm_retrig`, which jumps to stock's handler.
