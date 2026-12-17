# `lfo-waves` — LFO WAVES

LFO WAVE gains twelve waveforms on audio and MIDI tracks: SIN, SRND (a smooth random) and one-sided up and down versions of TRI, SIN, SAW, SQR and RND.

Stock has no sine, its random jumps from value to value, and only EXP and
RMP move a parameter to one side of where its knob stands. LFO WAVES adds
twelve values after T8. They work on every LFO of the audio and MIDI
tracks, in every TRIG mode, and are saved in the Part like any WAVE value.

## Knobs

| page | knob | values | what it does |
|---|---|---|---|
| LFO SETUP | WAVE | TRI … T8, **SIN, SRND, +TRI, -TRI, +SIN, -SIN, +SAW, -SAW, +SQR, -SQR, +RND, -RND** | stock's waveform choice with twelve more, each with its icon |

No new knob. Stored as 19 to 30.

| value | shape over one cycle |
|---|---|
| SIN | a sine from the knob's value, up first; both sides |
| SRND | RND's 16 random values a cycle, joined by straight lines instead of jumped between; both sides |
| +TRI | from the knob's value up to full depth at mid cycle and back |
| +SIN | the same path as +TRI, rounded: a sine lifted to sit on the knob's value |
| +SAW | from the knob's value up to full depth in a straight line over the whole cycle |
| +SQR | full depth for the first half of the cycle, the knob's value for the second |
| +RND | RND's steps, each somewhere between the knob's value and full depth |

Each `-` value is its `+` twin turned over: the same shape going down from
the knob's value. DEP has no negative half, so a `-` waveform is how an LFO
pulls a parameter down only.

SRND, +RND and -RND draw on the same generator as stock's RND, so an LFO
moved between the four keeps its sequence.

With TRIG at ONE or HALF an LFO stops at the end of the cycle or at its
middle. There SIN is back on the knob's value. TRI and SIN, + and -, are
back on it after ONE and stay at full depth after HALF. SAW stays at full
depth after ONE and at half of it after HALF. SQR and RND go to the knob's
value, as stock's do. SRND stays on the value it reached.

## How it works

Each LFO engine picks a waveform's handler from a table of 32 pointers
indexed by WAVE, of which stock fills 19 and pads the rest. The module
writes its twelve handlers into entries 19 to 30 of the audio table
(`0x400d6210`) and of the MIDI one (`0x400d6290`). Neither engine's code
changes: a handler is called exactly as stock's are, with the LFO's state
record, and writes its output there. A handler reads the LFO's phase,
which runs 0 to `0x7fffff` over a cycle, and writes a signed value of
`0x800000` full scale.

- **SIN** is a parabola corrected towards its square, within 0.15 % of
  full scale of a true sine, with no table.
- **SRND**, **+RND** and **-RND** use the three longs of the state record
  that are stock RND's: the step it last drew on and its generator's last
  two words. SRND draws the line between those two words.

Around that: both LFO pages' WAVE counts go from 19 to 31 (pokes at
`0x400d38ac` and `0x400d4218`); the WAVE formatter both pages share
(`0x4003be4c`) is detoured for the twelve labels; and the WAVE knob's
widget (`0x400468e4`), which draws nothing for a value past 19 and takes
its icon from a table of 19, has its bound raised (`0x4004693c`) and its
two references to that table pointed at a copy with twelve more 17 × 9
icons. One DRAM unit of 1,776 bytes, 1,056 of them the icons. It costs
nothing for an LFO on a stock waveform. One of the table's 32 entries is
left.

[`docs/firmware/LFO.md`](../../docs/firmware/LFO.md) has the engines, the
state record and the widget.

## Limits

- The guard: WAVE cannot hold a value past -RND. The knob stops there and
  stock's project load clamps a stored value to the page's count, so no
  value reaches a table entry the module did not fill. The formatter hands
  any value that is not one of the twelve back to stock.
- A project load on stock 1.40C, or on an image without the module, turns a
  stored SIN to -RND into T8: stock's load clamps WAVE to the page's value
  count. Saving the project there keeps T8.
- Stock copies an LFO designer table into the LFO's live one whenever WAVE
  is past RND. For these twelve values it copies bytes of the bank that
  are not a design. Nothing reads them, and picking T1 to T8 again copies
  the right table.

## Open

- An MKII, and a unit at all: the module has run under the emulator only.
- The twelve on a MIDI track's CC output as heard through an instrument.

## Compatibility

- The new values sit after T8: stock's stored values keep their meaning,
  so every saved project loads the same.
- SLOW LFO patches other sites and the two can be in one remix.
- CX OSC hands its own copy of the LFO page to its tracks. The copy is made
  from the page this module has already changed, so its WAVE probably has
  the twelve values too.
- The build refuses another module on these sites by name.
