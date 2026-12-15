# `sawww` — the SAWWW machine

One hybrid module and the stock effects it leaves room for.

## What is in it

- **SAWWW** — a row of the track's machine list, **SAWWW**: a super saw voice on the DSP at the track's source
  (PLAYBACK: TUNE DETN MIX CHRD FILT SPRD; SRC SETUP: GLID OCT VIB VSPD PENV FTYP).
  `modules/sawww/README.md`.
- 12 of the 14 stock effects. DJ EQ is out: the curve bank it reads holds the voice's tables. LO-FI is out: its
  P words hold the voice.

## Build

```bash
make image REMIX=sawww BUILD=1    # -> out/OCTATRACK_OCTABAM1.bin
```

[BUILDING.md](../../../docs/guide/BUILDING.md) is the walk-through from a fresh machine to a flashed unit.
