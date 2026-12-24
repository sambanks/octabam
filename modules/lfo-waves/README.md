# `lfo-waves` — LFO WAVES

LFO WAVE gains SIN, SRND (a random that glides) and one-sided up and down versions of TRI, SIN, SAW, SQR and RND on audio and MIDI tracks.

Stock's LFOs have no sine, a random that only jumps, and no way to move a
parameter to one side of its knob only with TRI, SAW, SQR or RND. LFO WAVES
adds twelve WAVE values after T8. They work on every LFO of the audio and
MIDI tracks and are saved in the Part like any WAVE value. The idea is
SkinyMonkey's ([@SkinyMonkey](https://github.com/SkinyMonkey), #1314);
this module is a separate implementation.

## Knobs

| page | knob | values | what it does |
|---|---|---|---|
| LFO SETUP | WAVE | TRI … T8, **SIN, SRND, +TRI, -TRI, +SIN, -SIN, +SAW, -SAW, +SQR, -SQR, +RND, -RND** | stock's 19 waveforms, then the twelve below, each with its own icon |

| WAVE | over one cycle, around the knob's value |
|---|---|
| SIN | a sine: up first, then down |
| SRND | a new random value every sixteenth of the cycle, as RND, but it glides to each one along an S-curve instead of jumping |
| +TRI, -TRI | a straight line from the knob's value to full depth at the middle of the cycle and back; `+` above the knob, `-` below |
| +SIN, -SIN | the same path as a smooth curve |
| +SAW, -SAW | a straight line from the knob's value to full depth over the cycle, then straight back |
| +SQR, -SQR | full depth for the first half of the cycle, the knob's value for the second |
| +RND, -RND | RND's random steps, all on one side of the knob |

DEP sets how far full depth is, as with every waveform. A `-` waveform is
how an LFO pulls a parameter down only, since DEP has no negative half.
Stored as 19 to 30.

## How it works

The audio and MIDI LFO engines pick a waveform
handler from a table of 32 pointers, indexed by WAVE with no bound: audio
`0x400d6210`, MIDI `0x400d6290`. Stock fills 0 to 18 and pads 19 to 31 with
SAW's handler. The manifest points 19 to 30 of both at this module's
handlers, so no engine code changes and an LFO on a stock waveform costs
nothing. A handler is called with a0 the LFO's state record, its phase at
`+0` (one cycle is `0x800000`) and d0 set on a restart, and writes its value
to `+4`, from `-0x800000` to `+0x800000`
([`docs/firmware/LFO.md`](../../docs/firmware/LFO.md) section 4).

- SIN is a fifth-order polynomial per quarter cycle, within 0.05 % of a sine.
  +SIN and -SIN are (1 − cos) / 2 from the same polynomial.
- The random three draw from one generator that every LFO shares, so two
  LFOs on SRND do not follow each other. Each keeps its last two values in
  its state record's `+12`, `+16` and `+20`, where stock RND keeps its own,
  with a tag in `+12` so a record stock RND left behind starts afresh.

Around that, WAVE's other limits are raised from 19 to 31: both LFO pages'
WAVE counts (`0x400d38ac`, `0x400d4218`), the WAVE formatter's bound
(`0x4003be50`), whose label table (`0x400be38e`) is grown to 31 entries, and
the WAVE widget's bound (`0x4004693c`), whose icon table (`0x400bdf36`,
two references) is grown to 31 records with twelve 17 × 9 icons of this
module's. One DRAM unit.

## Limits

- WAVE stops at -RND: the knob's count is 31, and stock's project load
  clamps a stored value to it, so no value reaches the one table entry
  left padded.
- A Part saved with one of the twelve and opened on an image without LFO
  WAVES plays T8, as stock's load clamps WAVE to 19 values.
- Stock copies an LFO designer table into the LFO's live one whenever WAVE
  is past RND, so for these twelve it copies bytes that are not a design.
  Nothing reads them, and picking T1 to T8 again copies the right one.
- At DEP 0, LFO REST leaves a waveform out, so a random one draws no values
  while its depth is 0. When DEP is raised, SRND glides from the value it
  held.

## Compatibility

- The new values come after T8, so stock's stored values keep their
  meaning and every saved project loads the same.
- SLOW LFO and LFO REST patch other sites, and both share a remix with it.
- The build refuses another module on these tables or bounds by name.
