# `wavecf-machines` — WAVE beside DRUMMER

The WAVE machine and DRUMMER on one machine list, for `tools/verify/verify_wavecf_ui.py` and the other WAVE
gates.

## What is in it

- **WAVE CF** — the WAVE machine, here a MACHINES client: MACHINES holds its row, SRC SETUP, the Part
  validator and the page. A Part holds at most two WAVE tracks. `modules/wavecf/README.md`.
- **DRUMMER**, with **STORE**, **PAGES** and **EVENTS** — the sliced-drum machine, on the row before WAVE's.
  `modules/drummer/README.md`.
- **MACHINES** — the machine list held once for both. `modules/machines/README.md`.
- the 14 stock FX2 effects, listed so the chooser is stock's.

## Build

```bash
make image REMIX=test/wavecf-machines BUILD=1
```
