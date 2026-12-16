# `delay-pingpong` — DELAY PINGPONG alone

arkaneshiro's stock DELAY with X as a knob, in DELAY's own slot.

## What is in it

- **DELAY PINGPONG** — the stock DELAY with page-2 X turned from an OFF/ON switch into a 0–127 knob: 0 straight feedback, 1–63 each side's repeats blended into the other, 64 stock ping-pong, 65–127 the input moved to one side so a mono source bounces. The stock delay routine and its rings run on the ColdFire; the DSP side is a passthrough. `modules/delay-pingpong/README.md`; the delay routine it patches is `docs/firmware/COLDFIRE_DELAY.md`.

## Build

```bash
make image REMIX=delay-pingpong BUILD=1   # -> out/OCTATRACK_OCTABAM1.bin
```

[BUILDING.md](../../../docs/guide/BUILDING.md) is the walk-through from a fresh machine to a flashed unit. `make check REMIX=delay-pingpong` runs every gate first.
