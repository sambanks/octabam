# Frame recovery bench

This remix pairs [FRAME RECOVERY](../../../modules/frame-recovery/README.md)
with FRAME GUARD. It leaves PLATE REV, SPRING REV and DARK REV out of the
selection to make room for the probe.

Run `python3 tools/verify/verify_frame_recovery.py` to check both banks.
Build with `make bus REMIX=frame-recovery` and follow the
[late interrupt instructions](../../../tools/emu/README.md). Compare with
`REMIX=frame-guard` using the same sounding project. Check both MAIN and
CUE at the delay and over the next two blocks. Try adjacent interrupts for
opposite banks, then move the delay to a note attack.
