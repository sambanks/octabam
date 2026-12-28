# CLOCK FIX

When the Octatrack follows an external MIDI clock and the clock stops, stock
pauses playback after about a tenth of a second. On a very busy unit it can
also pause while the clock is still arriving: a heavy project that records
over USB is one case. CLOCK FIX stops those false pauses. If the clock really
stops, playback still pauses at the same point. It has no settings.

## How it works

The MIDI task sets a count at `0x46104cac` to 7 for each clock byte it
handles. The system task takes one off for every 60 Hz tick message
(`0x40056caa`), and pauses playback when the count reaches 0. When the unit
is too busy to run these tasks, their messages wait. The system task then
handles several ticks in one burst, and seven of them use up the count
although the clock is still arriving.

`clk_tick` replaces the store of the new count. The count can only reach 0
when no clock byte has arrived for 92 ms, which is 5.5 ticks; stock's count
takes six ticks or more. Before that it stays at 1, and the next tick checks
again. The time comes from the stamp that the DIN and USB MIDI interrupts
write for each clock byte (`0x46c8345a`, on DMA timer 0), so it doesn't
depend on when a task runs.

## Gate

`tools/verify/verify_clock_fix.py` runs the system task's count from stock
and from the module side by side. With ticks 1/60 s apart, both pause on the
same tick. With a burst of ticks, or with clock bytes that have arrived but
still wait for the MIDI task, stock pauses and the module does not. A clock
that stops during a burst still pauses playback.

<!-- no-screen: The fix changes when stock pauses and adds no controls or LCD elements. -->
