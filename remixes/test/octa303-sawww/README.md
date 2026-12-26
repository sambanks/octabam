# `octa303-sawww` — OCTA303 SEAM beside SAWWW

[OCTA303 SEAM](../../../modules/octa303-seam/README.md) and [SAWWW](../../../modules/sawww/README.md) sharing the
per-track DSP source seam, with [dEVILish](../../../modules/devilish/README.md) for the Devil Fish knobs.

## What is in it

- **OCTA303**, **OCTA303 SEAM**, **DEVILISH**, **SAWWW** — both synth voices run on the DSP at the track's source
  (`SAWWW` at `X:$7b00..$7bff`, `OCTA303 SEAM` at `X:$7c00..$7cff`; their tables share DJ EQ's 4,096-word curve bank,
  3,226 words in all).
- the stock effects but DJ EQ (the curve bank holds both voices' tables), COMPRESSOR, LO-FI and PLATE REV (their P
  words hold the two DSP sections) and PHASER (dEVILish takes its id).

A Part holds at most two synth machines in total across OCTA-303 and SAWWW. Put at most one DSP source voice on
T1–T4 and one on T5–T8 so each DSP core renders one voice alongside its track effects.

## Build

```bash
make image REMIX=test/octa303-sawww BUILD=1
```

`make check REMIX=test/octa303-sawww` runs every gate first.
