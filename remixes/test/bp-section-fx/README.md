# `bp-section-fx` -- BLACKPYRAMIDS_303 beside DSP modules

BLACKPYRAMIDS_303 by Zac Kyoti beside MODULATION, DISTORX, DELAY and VERBERATION, with FILTER and EQUALIZER
kept. The build places the voice like any effect's code, and the ledger checks the voice's X and Y against
the other modules'.

## What is in it

- **BLACKPYRAMIDS_303** -- [`modules/blackpyramids-303/README.md`](../../../modules/blackpyramids-303/README.md).
- **MACHINES** -- [`modules/machines/README.md`](../../../modules/machines/README.md): the machine list and SRC SETUP, BLKPYRAMD a client of it.
- **MODULATION** and **DISTORX** on FX1, beside FILTER and EQUALIZER.
- **DELAY** and **VERBERATION** on FX2, the VERB rows in place of the three stock reverbs.
- The other stock effects give up their DSP words.

## Build

```bash
make image REMIX=test/bp-section-fx BUILD=1
```

[BUILDING.md](../../../docs/guide/BUILDING.md) is the walk-through from a fresh machine to a flashed unit. `make check REMIX=test/bp-section-fx` runs every gate first.
