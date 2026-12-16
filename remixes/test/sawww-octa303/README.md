# `sawww-octa303` — SAWWW and OCTA-303 in one image

Two machines on the track's machine list, and the stock effects SAWWW leaves room for.

## What is in it

- **OCTA303** — the OCTA-303 machine, the voice on the ColdFire. `modules/octa303/README.md`.
- **SAWWW** — the super saw machine, the voice on the DSP. `modules/sawww/README.md`.
- HOOKS gives the list seven rows, OCTA-303 on row 5 and SAWWW on row 6, and one limit: a Part holds two machines
  of either kind.
- 12 of the 14 stock effects, without DJ EQ and LO-FI (as [`sawww`](../sawww/README.md)).

## Build

```bash
make image REMIX=sawww-octa303 BUILD=1    # -> out/OCTATRACK_OCTABAM1.bin
```

[BUILDING.md](../../../docs/guide/BUILDING.md) is the walk-through from a fresh machine to a flashed unit.
