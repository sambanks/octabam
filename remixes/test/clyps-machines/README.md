# `clyps-machines` -- CLYPS beside OCTA303, WAVE CF and CX OSC

CLYPS by Zac Kyoti and the modules it needs (DIRECT_JUMP_KYOTI, STORE and BATCH_BUGFIXES), with the three
ColdFire machines and the stock effects.

## What is in it

- **CLYPS** -- [`modules/clyps/README.md`](../../../modules/clyps/README.md). A load with its sound keeps the
  machine lists' limits: one that would take a Part past two machines is refused whole with MAX 2 MACHINES, one
  past CX OSC's own limit with CX OSC: 6 MAX.
- **OCTA303** -- [`modules/octa303/README.md`](../../../modules/octa303/README.md).
- **WAVE CF** -- [`modules/wavecf/README.md`](../../../modules/wavecf/README.md).
- **CX OSC** -- [`modules/cxosc/README.md`](../../../modules/cxosc/README.md).
- the stock FX2 effects.

## Build

```bash
make image REMIX=clyps-machines BUILD=1
```

[BUILDING.md](../../../docs/guide/BUILDING.md) is the walk-through from a fresh machine to a flashed unit. `make check REMIX=clyps-machines` runs every gate first.
