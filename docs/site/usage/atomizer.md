AtoMizer is a granular delay for FX2, after the Red Panda Particle. It cuts
what the track plays into grains and plays them back delayed, reversed,
pitched, scattered or stretched, with a freeze and four kinds of feedback.

## Controls

| Page | Knob | What it does |
|---|---|---|
| main | CHOP | the grain's length, 1.5 to 184 ms; with SYNC, 1/64 to 1/4 of the tempo |
| main | TIME | in the delay modes the delay; in the pitch modes the pitch, −12 to +12 semitones |
| main | PARA | the mode's own control: density, LFO rate, reverse, octave jumps, randomness or detune |
| main | FDBK | feedback; in the repeat modes the number of repeats (0 to 8) or their chance |
| main | FREZ | 0 off; 1–126 freezes while the track is quiet; 127 frozen |
| main | MIX | 0 dry (AtoMizer rests and costs almost nothing); up to 64 the grains come in; from 64 the dry fades out |
| SETUP | MODE | DDEN, DLFO, DREV, DPCH, DRND (delay with density, LFO, reverse, pitch jumps, random start); PDTN, PLFO, PDEN (pitch with detune, LFO, density) |
| SETUP | TONE | a low-pass in the feedback: 0 dark, 127 open |
| SETUP | FBMD | AUTO, RCYC (back through the grains), POST (a delay after them), PING (ping-pong), REP (repeat a slot), R1/2 and R1/4 (repeat at random), RPCT (FDBK is the chance of a repeat) |
| SETUP | SPRD | random stereo spread of the grains |
| SETUP | SYNC | FREE, or SYNC: CHOP and TIME follow the tempo and a new attack restarts the grain |
| SETUP | RSPD | the repeat's speed in the repeat modes: 1X, 1/2 and 1/4 (half and quarter time, same pitch), REV (backwards) |

Changing MODE moves no knob. Moving FBMD between RCYC and the others clears
the buffer, about 22 ms of dry.

**STOP** lets a frozen sound die away like a delay's tail; FREZ comes back at
PLAY. **STOP STOP** sets it dry at once, as it silences the stock reverbs; MIX
comes back at the track's next trig.

Use one AtoMizer on tracks 1–4 and one on tracks 5–8 at most: each DSP core
has room for one beside the other effects. AtoMizer is FX2 only, and a remix cannot carry both AtoMizer and MODULATION.

## A first patch: a stuttering half-time repeat

1. On a drum track's FX2, choose ATOMIZER.
2. SETUP: FBMD on REP, RSPD on 1/2, SYNC on SYNC.
3. Main page: CHOP near 100 (a long grain), FDBK at 2 or 3 repeats, MIX at 64.
4. Every captured slot now repeats at half speed and the same pitch. Turn RSPD
   to REV for backwards repeats, or FBMD to RPCT and FDBK up for random ones.
