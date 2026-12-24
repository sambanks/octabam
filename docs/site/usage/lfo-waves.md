Stock's LFOs have no sine, a random that only jumps, and no way to move a
parameter to one side of its knob only with TRI, SAW, SQR or RND. This adds
twelve WAVE values after T8. They work on every LFO of the audio and MIDI
tracks and are saved in the Part like any WAVE value.

## Operation

1. On a track, open LFO SETUP and turn WAVE past T8. The new values come in
   this order: SIN, SRND, +TRI, -TRI, +SIN, -SIN, +SAW, -SAW, +SQR, -SQR,
   +RND, -RND. Each has its own icon.

   ![LFO SETUP with WAVE at SIN.](../../img/lfo-waves/sin.png)
   ![LFO SETUP with WAVE at +SIN.](../../img/lfo-waves/usin.png)
2. Set PMTR, MULT, TRIG, SPD and DEP as usual.

| WAVE | over one cycle, around the knob's value |
|---|---|
| SIN | a sine: up first, then down |
| SRND | a new random value every sixteenth of the cycle, as RND, but it glides to each one instead of jumping |
| +TRI, -TRI | a straight line from the knob's value to full depth at the middle of the cycle and back |
| +SIN, -SIN | the same path as a smooth curve |
| +SAW, -SAW | a straight line from the knob's value to full depth over the cycle, then straight back |
| +SQR, -SQR | full depth for the first half of the cycle, the knob's value for the second |
| +RND, -RND | RND's random steps, all on one side of the knob |

A `+` waveform moves the parameter up from where its knob stands and a `-`
one moves it down. DEP sets how far, as with every waveform. A `-` waveform
is how an LFO pulls a parameter down only, since DEP has no negative half.

## Notes

- Stock's 19 waveforms are unchanged, so existing projects load the same.
- A Part saved with one of the twelve and opened on an image without this
  feature plays T8 instead.
