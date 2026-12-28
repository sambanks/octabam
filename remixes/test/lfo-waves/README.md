# `lfo-waves` -- LFO WAVES

One ColdFire module and the stock effects: the remix `verify_lfo_waves`
runs on.

## What is in it

- **LFO WAVES** -- [`modules/lfo-waves/README.md`](../../../modules/lfo-waves/README.md).
- the 14 stock FX2 effects, listed so the chooser is stock's.

## Build

```bash
make image REMIX=lfo-waves BUILD=1
```

[BUILDING.md](../../../docs/guide/BUILDING.md) is the walk-through from a fresh machine to a flashed unit. `OT_PROJECT=<dir> make check REMIX=lfo-waves` runs every gate first.
