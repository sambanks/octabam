# `wavecf-chords` — WAVE with CHORDS FACTORY

The WAVE machine with CHORDS FACTORY, for `tools/verify/verify_chords_wave.py`.

## What is in it

- **WAVE CF** — the WAVE machine; beside CHORDS FACTORY its CHRD also plays the bank's chord slots
  (SL1..SL16). `modules/wavecf/README.md`.
- **CHORDS FACTORY**, with **STORE** and **PAGES** — the chord bank, the CHORDS trig mode on a WAVE track
  and the CHORDS page on SRC. `modules/chords/README.md`.
- **SCALE QUANTIZER** — the WAVE keys' octave -4..+4, which reaches octave 3, where a chord plays as built.
- the 14 stock FX2 effects, listed so the chooser is stock's.

## Build

```bash
make image REMIX=test/wavecf-chords BUILD=1
```
