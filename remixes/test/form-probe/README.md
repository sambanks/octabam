# `form-probe` -- FORM PROBE

FORM PROBE on FX1 with USB audio out (TRACKS PRE), beside the stock effects: EQUALIZER's id is the probe's and PLATE REV and SPRING REV give up their words. One measurement run on a unit: does the chip run each of a list of DSP instruction forms as the manual says.

## What is in it

- **FORM PROBE** -- [`modules/formprobe/README.md`](../../../modules/formprobe/README.md): the forms, the procedure, the verdicts.
- **USB** -- TRACKS PRE, no MAIN, CUE or MASTER, IN off: the 16 track channels are what the capture reads.
- the stock effects but EQUALIZER, PLATE REV and SPRING REV.

## Build

```bash
make check REMIX=form-probe
```
