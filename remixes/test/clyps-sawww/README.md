# `clyps-sawww` -- CLYPS beside SAWWW

CLYPS by Zac Kyoti and the modules it needs (DIRECT_JUMP_KYOTI, STORE and BATCH_BUGFIXES), with SAWWW and the
stock effects but DJ EQ and LO-FI (SAWWW's).

## What is in it

- **CLYPS** -- [`modules/clyps/README.md`](../../../modules/clyps/README.md). A load with its sound keeps SAWWW's
  limit: CLYPS asks HOOKS' `mc_admit_track`, and a load that would break it is refused whole with SAWWW's own message (MAX 2 MACHINES).
- **SAWWW** -- [`modules/sawww/README.md`](../../../modules/sawww/README.md).
- the stock FX2 effects but DJ EQ and LO-FI.

## Build

```bash
make image REMIX=clyps-sawww BUILD=1
```

[BUILDING.md](../../../docs/guide/BUILDING.md) is the walk-through from a fresh machine to a flashed unit. `make check REMIX=clyps-sawww` runs every gate first.
