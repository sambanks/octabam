# `lfo-phase-smooth` -- LFO PHASE SMOOTH

Five ColdFire modules and the stock effects: the remix `verify_lfo_phase_smooth`
runs on.

## What is in it

- **LFO PHASE SMOOTH** -- [`modules/lfo-phase-smooth/README.md`](../../../modules/lfo-phase-smooth/README.md).
- **LFO WAVES** -- [`modules/lfo-waves/README.md`](../../../modules/lfo-waves/README.md), for a sine to read a phase from.
- **PAGES** -- [`modules/pages/README.md`](../../../modules/pages/README.md): the LFO key's second press.
- **STORE** -- [`modules/store/README.md`](../../../modules/store/README.md): `lfophs.work`.
- **EVENTS** -- [`modules/events/README.md`](../../../modules/events/README.md): a Part's copy, paste and undo.
- the 14 stock FX2 effects, listed so the chooser is stock's.

## Build

```bash
make image REMIX=lfo-phase-smooth BUILD=1
```

[BUILDING.md](../../../docs/guide/BUILDING.md) is the walk-through from a fresh machine to a flashed unit. `OT_PROJECT=<dir> make check REMIX=lfo-phase-smooth` runs every gate first.
