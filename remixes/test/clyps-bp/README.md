# `clyps-bp` -- CLYPS beside BLACKPYRAMIDS_303

CLYPS by Zac Kyoti and the modules it needs (DIRECT_JUMP_KYOTI, STORE and BATCH_BUGFIXES), with
BLACKPYRAMIDS_303 and the stock effects. SPRING REV and PLATE REV are given up: their words hold BLACKPYRAMIDS_303's voice.

## What is in it

- **CLYPS** -- [`modules/clyps/README.md`](../../../modules/clyps/README.md). A load with its sound that
  would put a second BLKPYRAMD on a DSP core is refused whole, with the toast ONE 303 PER CORE!.
- **BLACKPYRAMIDS_303** -- [`modules/blackpyramids-303/README.md`](../../../modules/blackpyramids-303/README.md).
- **MACHINES** -- [`modules/machines/README.md`](../../../modules/machines/README.md): the machine list and SRC SETUP, BLKPYRAMD a client of it.
- the 12 other stock FX2 effects, listed so the chooser is stock's without SPRING REV and PLATE REV.

## Build

```bash
make image REMIX=clyps-bp BUILD=1
```

[BUILDING.md](../../../docs/guide/BUILDING.md) is the walk-through from a fresh machine to a flashed unit. `make check REMIX=clyps-bp` runs every gate first.
