# CLOCK FIX

When the Octatrack follows an external MIDI clock and the clock stops, stock
pauses playback after about a tenth of a second. On a very busy unit it can
also pause while the clock is still arriving: a heavy project that records
over USB is one case. CLOCK FIX stops those false pauses. If the clock really
stops, playback still pauses at the same point. It has no settings.

## How it works

Each MIDI clock byte sets a count at `0x46104cac` to 7. The system task takes
one off for every 60 Hz tick message it handles (`0x40056caa`), and pauses
playback when the count reaches 0. When the unit is too busy to run that
task, the tick messages wait. The task then handles them in one burst, and
seven of them can use up the count before the next clock byte.

`clk_tick` replaces the store of the new count. It notes the time, on DMA
timer 3, when the count leaves 7. The count can only reach 0 when 92 ms have
passed since then, which is 5.5 ticks; stock takes six ticks or more. Before
that the count stays at 1, and the next tick checks again.

## Gate

`tools/verify/verify_clock_fix.py` runs the system task's count from stock
and from the module side by side. With ticks 1/60 s apart, both pause on the
same tick. With a burst of ticks between two clocks, stock pauses and the
module does not. A clock that stops during a burst still pauses playback.

<!-- no-screen: The fix changes when stock pauses and adds no controls or LCD elements. -->
