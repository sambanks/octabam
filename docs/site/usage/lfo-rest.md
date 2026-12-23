This module trims the CPU time of every audio frame. The stock firmware works
out all 24 LFOs every frame, even those with DEPTH at 0, whose output is never
used. The module skips the waveform of an LFO at DEPTH 0, unless its waveform
is RANDOM or a trig is about to restart it. The LFO's phase still runs, so it
is in the right place when you turn DEPTH up. Nothing changes in how the unit
sounds or behaves, and it adds no panel controls.
