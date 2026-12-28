# TIMER FIX

Stock 1.40C redraws pop-ups, setup pages and other moving parts of the
screen from 32 software timers. Tap the tempo and keep FUNC held for about
2.5 seconds after the last tap, and every one of those timers stops until a
power cycle. A CTRL SETUP page then stays as it was while its knobs still
change the values. BRAIN's meters and MORPH's long press use the same timers
and stop with them.

TIMER FIX keeps the timers running. It has no settings.

## How it works

The timers are slots in a list, in order of due time. Stock's tick
(`0x40031970`) runs the first slot's callback, then reads that slot's next
pointer as the new head of the list. Tap tempo's timeout (`0x4004b500`)
cancels its own timer from inside its callback, which clears that pointer,
so the list becomes empty.

`tf_tick` takes the due slot out of the list before running its callback.
Afterwards it puts the slot back at its next due time, unless the callback
cancelled it or started another timer that took the same slot. A callback
can therefore cancel or start any timer, its own included. Timers fire in
the same order and at the same ticks as in stock.

`tf_tap` fixes a second fault in the same window. Closing it by letting go
of FUNC cancels the timer but keeps its slot number, so the next tap cancels
whichever timer has taken the slot since. The module clears the number.

## Gate

`tools/verify/verify_timer_fix.py` runs stock's timers and the module's side
by side: a callback that cancels itself, one that restarts in its own slot,
the tap tempo window's close, and random starts and cancels from outside a
callback, which must match stock exactly.

<!-- no-screen: The fix keeps stock's screens redrawing and adds no controls or LCD elements. -->
