Stock's LFOs have no sine, a random that jumps from value to value, and only
two waveforms (EXP and RMP) that move a parameter to one side of where its knob
stands. This adds twelve waveforms after T8: SIN, SRND, and TRI, SIN, SAW, SQR
and RND each as a `+` and a `-` value. They work on every LFO of the audio and
MIDI tracks and are saved in the Part like any WAVE value.

![One cycle of each of the twelve waveforms, drawn against the knob's value.](../../img/lfo-waves/waves.svg)

## Operation

1. On a track, open LFO SETUP and turn WAVE past T8. The values come in this
   order: SIN, SRND, +TRI, -TRI, +SIN, -SIN, +SAW, -SAW, +SQR, -SQR, +RND,
   -RND. Each has its own icon.
2. Set PMTR, MULT, TRIG, SPD and DEP as usual.

| WAVE | what the parameter does over one cycle |
|---|---|
| SIN | swings smoothly above and below the knob's value, up first |
| SRND | wanders above and below it: a random that glides to each new value instead of jumping |
| +TRI | rises in a straight line to full depth at the middle of the cycle and comes back |
| +SIN | the same rise and return, rounded at both ends |
| +SAW | rises in a straight line over the whole cycle, then drops back |
| +SQR | sits at full depth for the first half of the cycle and at the knob's value for the second |
| +RND | jumps between random values, all between the knob's value and full depth |

A `+` waveform never takes the parameter below the knob's value: set the knob
to the lowest value you want and DEP to how far above it the LFO should reach.
A `-` waveform is the same shape turned over and never takes the parameter
above the knob's value: set the knob to the highest value you want. -SQR on a
track's VOL, for example, cuts the level for the first half of each cycle.

## Notes

- SRND changes direction 16 times a cycle, at the same moments RND jumps.
- With TRIG at ONE, TRI and SIN make one rise and return per trig, and SAW
  rises once and stays. With TRIG at HALF, TRI and SIN rise to full depth and
  stay there until the next trig.
- A project using these waveforms and loaded on an image without this feature
  has those LFOs set to T8. Saving the project there keeps T8.
