# SAMPLE ADVANCE

Advances sample playback positions in one operation when the position ratio
is 1:1. This includes playback with timestretch off. The position still
advances by the number of source frames consumed, so pitch and playback rate
work as usual.

The [voice renderer](../../docs/firmware/REPITCH.md) subtracts the step from a
64-bit remainder once per frame of the chunk. Each underflow advances the
position by one and adds the period back. With equal positive step and
period and a remainder smaller than the period, every subtraction underflows
exactly once and leaves the same remainder after the addition.

The shortcut checks those conditions with zero upper words. It adds the chunk
count in forward playback or subtracts it in reverse playback, then rejoins
the stock counter and remainder stores. Other ratios and wider values keep
the stock loop.

<!-- no-screen: The voice renderer advances sample positions without changing playback controls or the LCD. -->
