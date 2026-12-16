# CF CALIB FLEX — the kernels while FLEX voices play

Measurement only, never in a user remix. [CF CALIB](../cf-calib/README.md)'s
ten kernels, run at the first FLEX renderer call of each frame instead of at
the frame interrupt's end. A frame with no sounding FLEX voice runs none.
Compare its table with CF CALIB's: a class that costs more here pays for
what the voices put on the bus.

## Use

As CF CALIB's, with `REMIX=cfm-calf RMX="CFM CALF"`, and a project whose FLEX
tracks play (`tools/hw/cf_flex_fixture.py` makes one from a fresh project).
