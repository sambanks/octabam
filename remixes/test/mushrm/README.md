# `mushrm` — MU-SHRM alone

MU-SHRM (the Mu-Tron III's photocell on two Sherman-style filters) on FX1 and FX2 with an id of its own (`0x0b`
preferred, no `replaces`), beside the stock effects but DJ EQ and LO-FI: its 838 words of code run in their words, and its
130-word table in the stock curve bank that DJ EQ leaves (6 `p:(` reads become `x:(`). KEYBUS publishes every
track's peak for KEY, so a kick on T1 can open a filter on T5.

`make check REMIX=test/mushrm`. Gate: `tools/verify/verify_mushrm.py` (also `--image out/mainos_bus.bin` on this
remix's build).
