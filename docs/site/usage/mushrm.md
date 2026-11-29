MU-SHRM is an envelope filter: the Mu-Tron III's photocell moves two
state-variable filters set up like the Sherman Filterbank 2's, with the
Sherman's dirt. Play into it and the filter opens on every note and closes
behind it, an auto-wah; turn KEY to another track and that track moves the
filter instead, as the Mutronics Mutator's external input does. It is mono:
left and right are summed, filtered once, and sent to both sides.

## Controls

| Page | Knob | What it does |
|---|---|---|
| 1 | BASE | F1 at rest, 30 Hz to 10 kHz |
| 1 | SENS | how much the photocell hears, −18 to +18 dB |
| 1 | DPTH | how far the photocell moves F1: centre none, up opens, down closes |
| 1 | RES1 | F1's resonance |
| 1 | RES2 | F2's resonance |
| 1 | HARM | F2 against F1, −24 to +24 semitones; P = in parallel, S = in series |
| 2 | MORF | low-pass (0) through band-pass (64) to high-pass (127) |
| 2 | KEY | OFF (this track) or T1–T8 (that track's level moves the filter) |
| 2 | SPD | the photocell's speed; 127 is GATE |
| 2 | DRIV | input drive, 0 to +30 dB (two thirds of it come back off at the output) |
| 2 | ASYM | asymmetric saturation, before and after the filters |
| 2 | DIRT | 0 clean; 1–63 noise and the switched-capacitor clock; from 64 a slower, dirtier clock |

At SPD 127 (GATE) the photocell is either shut or open, and it also opens
and closes the output: with KEY on a kick, the track plays only on the kick.
The dirt is heard most with F1 low, as on the Sherman: once the clock passes
half the sample rate it stops leaking.

MU-SHRM runs on every FX1 and on the FX2 of tracks 2, 4, 6 and 8. On the FX2
of tracks 1, 3, 5 and 7 it passes the sound through untouched: eight on one DSP
core would ask more than the core has, six fit.

MU-SHRM uses its own effect ID rather than replacing a stock effect ID, though
the remix still needs to free code space for it (for example, by removing DJ EQ
and LO-FI). Any remix with MU-SHRM also includes KEYBUS, which publishes the
track levels KEY reads.

## A first patch: a bass that talks

1. Put a bass line on T5 and select MU-SHRM in FX1.
2. Set BASE low (about 30), DPTH up (about 100) and RES1 to about 90.
3. Play: the filter opens on each note. SENS sets how hard it opens; SPD how
   fast it follows.
4. Turn HARM to S+12 for a second, higher resonance in series, or MORF towards
   64 for a band-pass voice.

## Keyed: the kick opens the filter

1. Put a kick on T1, a pad or a loop on T5, MU-SHRM on T5's FX1.
2. On page 2, set KEY to T1. The kick now moves T5's filter.
3. Turn SPD to 127 (GATE): T5 is heard only while the kick is.
