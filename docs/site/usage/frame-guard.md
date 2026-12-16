FRAME GUARD prevents a stall at START or on a program change in which the
sequencer freezes on step 1 until the unit is power-cycled. The issue occurred
most often when recording USB audio on a computer, and with OCTA-303 or CX OSC
playing at START. It has no controls or panel
indicators.

When FRAME GUARD holds a late frame, the DSP misses one frame of track audio.
In octabam-verbs and octabam-bus, FRAME RECOVERY plays the previous frame
again in its place, so a held frame sounds as a tiny repeat. Without it, as in
octabam, a held frame can play as a short, loud click in MAIN.
