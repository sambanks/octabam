# `hooks-clyps` -- CLYPS beside MORPH

CLYPS (with DIRECT_JUMP_KYOTI, BATCH_BUGFIXES and STORE) and MORPH, both in the `[TRACK]`-held key layer: HOOKS
points the layer at one table with CLYPS' YES / NO and MORPH's UP / DOWN. The stock effects.

## What is in it

- **CLYPS** -- [`modules/clyps/README.md`](../../../modules/clyps/README.md).
- **MORPH** -- [`modules/morph/README.md`](../../../modules/morph/README.md).
- **HOOKS** (appended by the registry) -- [`modules/hooks/README.md`](../../../modules/hooks/README.md).
- the 14 stock FX2 effects, listed so the chooser is stock's.

## Build

```bash
make image REMIX=hooks-clyps BUILD=1
```

[BUILDING.md](../../../docs/guide/BUILDING.md) is the walk-through from a fresh machine to a flashed unit. `make check REMIX=hooks-clyps` runs every gate first.
