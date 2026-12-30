# `bp-machines` -- BLACKPYRAMIDS_303 beside OCTA303 and WAVE CF

Three added machines on one machine list, and the stock effects, SPRING REV and PLATE REV given up.

## What is in it

- **BLACKPYRAMIDS_303** -- [`modules/blackpyramids-303/README.md`](../../../modules/blackpyramids-303/README.md).
- **OCTA303** -- [`modules/octa303/README.md`](../../../modules/octa303/README.md).
- **WAVE CF** -- [`modules/wavecf/README.md`](../../../modules/wavecf/README.md).
- **MACHINES** -- [`modules/machines/README.md`](../../../modules/machines/README.md): the machine list and SRC SETUP, the three machines its clients.
- **STORE**, **PAGES** and **EVENTS**, which the machines build on.
- HOOKS, added by the build: the FLEX renderer chain (OCTA303, then WAVE CF, then BLKPYRAMD, then stock FLEX) and each machine's tab letter and [TRACK] double-tap.
- the stock FX2 effects except SPRING REV and PLATE REV, whose DSP words hold BLKPYRAMD's voice.

## Build

```bash
make image REMIX=bp-machines BUILD=1
```

[BUILDING.md](../../../docs/guide/BUILDING.md) is the walk-through from a fresh machine to a flashed unit. `make check REMIX=bp-machines` runs every gate first.
