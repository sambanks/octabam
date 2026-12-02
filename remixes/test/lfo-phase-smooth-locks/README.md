# `lfo-phase-smooth-locks` -- LFO PHASE SMOOTH LOCKS

Six ColdFire modules and the stock effects: the remix
`verify_lfo_phase_smooth_locks` runs on.

## What is in it

- **LFO PHASE SMOOTH LOCKS** -- [`modules/lfo-phase-smooth-locks/README.md`](../../../modules/lfo-phase-smooth-locks/README.md).
- **LFO PHASE SMOOTH** -- [`modules/lfo-phase-smooth/README.md`](../../../modules/lfo-phase-smooth/README.md): the page and the values the locks are of.
- **LFO WAVES** -- [`modules/lfo-waves/README.md`](../../../modules/lfo-waves/README.md).
- **PAGES** -- [`modules/pages/README.md`](../../../modules/pages/README.md): the page key, and the locks.
- **EVENTS** -- [`modules/events/README.md`](../../../modules/events/README.md): the held trig's and the held scene's turns.
- **STORE** -- [`modules/store/README.md`](../../../modules/store/README.md): `lfophs.work` and `pglocks.work`.
- the 14 stock FX2 effects, listed so the chooser is stock's.

## Build

```bash
make image REMIX=lfo-phase-smooth-locks BUILD=1
```

[BUILDING.md](../../../docs/guide/BUILDING.md) is the walk-through from a fresh machine to a flashed unit. `OT_PROJECT=<dir> make check REMIX=lfo-phase-smooth-locks` runs every gate first.
