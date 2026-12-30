# `bp-varispeed` -- BLACKPYRAMIDS_303 and VARISPEED

Two modules by Zac Kyoti, MACHINES, and the stock effects but SPRING REV and PLATE REV.

## What is in it

- **BLACKPYRAMIDS_303** -- [`modules/blackpyramids-303/README.md`](../../../modules/blackpyramids-303/README.md).
- **MACHINES** -- [`modules/machines/README.md`](../../../modules/machines/README.md): the machine list and SRC SETUP, BLKPYRAMD a client of it.
- **VARISPEED** -- [`modules/varispeed/README.md`](../../../modules/varispeed/README.md), with the two routines
  BLKPYRAMD calls when it takes a track and gives it back.
- STORE, which VARISPEED needs.
- The stock FX2 effects but SPRING REV and PLATE REV (their words hold the voice).

## Build

```bash
make image REMIX=test/bp-varispeed BUILD=1
```
