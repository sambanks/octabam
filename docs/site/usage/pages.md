PAGES allows multiple modules to share a single page key. Pressing a page key
while already on that page cycles through the added module pages and then
returns to the stock page. A double-press still opens the stock setup page.

Currently, PAGES serves **SRC** on audio tracks: on a DRUMMER track it opens
DRUMMER's KIT BALANCE page to mix zones, and on a WAVE, CX OSC or OCTA-303
track the track's own [NOTE SETUP](machine-arp.md). On other audio tracks, and on MIDI tracks, pressing SRC again does
nothing, as on stock firmware. A MIDI track's chords are edited in
[NOTE SETUP](chords.md#editing-chords-in-note-setup).

Module pages can also support step and scene **parameter locks** for any
parameters the module declares lockable. Hold a trig in GRID RECORDING (or
hold a scene key) and turn a knob, just as on a stock page. Step locks hold
from their step until the track's next trig, and scene locks respond to the
crossfader. Locks follow their trigs through copy, paste, and clear
operations, and are saved with the project. Currently, DRUMMER's KIT BALANCE
page supports these locks.
