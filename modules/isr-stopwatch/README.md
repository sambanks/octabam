# ISR STOPWATCH

Splits the frame interrupt's time over 31 segments on a unit. Measurement only.

1. Add `remixes/_hw-isr.py`: octabam's modules plus `ISR STOPWATCH`.
2. `gen.py asm`, `make bus REMIX=_hw-isr`, `gen.py asm out/mainos_bus.bin`, `make bus` again.
3. `gen.py patch out/mainos_bus.bin out/platform/runtime/runtime.elf`, then `tools/build/make_rmx.py`.
4. `k1.py LABEL BARS <is_n>` plays the pattern by MIDI clock and saves the ring; `nest2.py` prints the table.

A segment's time is the timer between two stubs, less one stub (0.28 us). The DMA chain's last step (0x400031a0,
about 49 us) runs once a frame on top of whichever segment is running; `nest2.py` takes it out.
