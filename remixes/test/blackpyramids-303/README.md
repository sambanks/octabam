# `blackpyramids-303` -- BLACKPYRAMIDS_303

One machine module by Zac Kyoti, MACHINES, and the stock effects, SPRING REV and PLATE REV given up.

## What is in it

- **BLACKPYRAMIDS_303** -- [`modules/blackpyramids-303/README.md`](../../../modules/blackpyramids-303/README.md).
- **MACHINES** -- [`modules/machines/README.md`](../../../modules/machines/README.md): the machine list and SRC SETUP, BLKPYRAMD a client of it.
- the stock FX2 effects except SPRING REV and PLATE REV, whose DSP words hold the voice.

## Build

```bash
make image REMIX=blackpyramids-303 BUILD=1
```

[BUILDING.md](../../../docs/guide/BUILDING.md) is the walk-through from a fresh machine to a flashed unit. `make check REMIX=blackpyramids-303` runs every gate first.
