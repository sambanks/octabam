# `lofi2` -- LOFI2

One modulator, ring mod or a stereo frequency shifter, followed by sample-rate and bit reduction on stock LO-FI's curves and a high-shelf cut.

An insert on a free id (`0x1f`; `0x1e` until the October port), so it displaces no stock effect: stock LO-FI stays in the chooser beside it. Signal chain: `dry -> modulator -> MIX -> SRR -> BRR -> LPF -> out`. MIX is the modulator's depth, not a global wet/dry: SRR and BRR run after it and stay live at MIX 0, as they do in stock LO-FI. The defaults are a passthrough (MIX, FREQ, FDBK, SRR, BRR at 0, AMPH at its centre, LPF at 127).

How it differs from CHARACTER, which replaces stock LO-FI and also crushes and ring-modulates: LOFI2 is built around the modulator. It adds a frequency shifter, gives the ring mod an MF-102-style exponential FREQ with a LOW/HIGH range and LO-FI's L/R phase offset, and matches stock LO-FI's SRR rates and BRR curve (our own code, measured against stock) so measurements and note tables made against stock LO-FI still apply. CHARACTER is a channel-strip chain (crush, fold, saturation, compression, width).

## Knobs

| page | slot | name | range | what it does |
|---|---|---|---|---|
| 1 | 0 | FREQ | 0-127 | modulator frequency, exponential over six octaves from RANGE's base; read by whichever MODE is selected; keeps an LFO's fraction between steps and glides, so sweeps are smooth |
| 1 | 1 | MIX | 0-127 | modulator depth: crossfades the ring or shift output against the dry |
| 1 | 2 | FDBK / GAIN | 0-127 | one knob, read per MODE, and the panel renames it. SHIFT: FDBK, the feedback ladder (f, f+d, f+2d), capped at 0.40 (at 0.45 the top of FDBK self-oscillates). RING: GAIN on the ring product, 2^(k/64): 0 dB at 0 (unity), +6 dB at 64, +11.9 dB at 127 |
| 1 | 3 | SRR | 0-127 | sample-rate reduction, a fractional hold at stock LO-FI's measured rates: no reduction through 7, 8,018 Hz at 64, 3,564 Hz at 127; the rate glides, so turns and LFOs sweep smoothly |
| 1 | 4 | BRR | 0-127 | bit-depth reduction, a continuous round-to-nearest quantiser on stock LO-FI's curve: the step grows from 1 LSB through 3 to 2^13.5 at 64 and 2^20.8 at 127, exactly stock's; it glides, so turns and LFOs sweep smoothly |
| 1 | 5 | LPF | 0-127 | high-shelf cut, -12 dB above a corner swept exponentially from 100 Hz at 0 to 16 kHz at 126 (about 17 steps an octave); 127 takes it out of circuit, bit for bit; it glides, so turns and LFOs sweep smoothly |
| 2 | 6 | RANGE | LOW / HIGH | FREQ's base: RING 2 Hz / 60 Hz (MF-102), SHIFT 2 Hz / 31.25 Hz (Bode 1630, six octaves to 2 kHz) |
| 2 | 8 | MODE | RING / DOWN / UP | ring mod, or the shifter moving every partial down or up; mutually exclusive |
| 2 | 10 | AMPH | -64..+63 | ring carrier's L/R phase offset, -90 to +88.6 degrees (1.4 a step), 0 at the centre; + puts R ahead, - puts L ahead; RING only |

## FUNC stops

Holding FUNCTION while turning a knob walks it through musically useful stops, one stop a detent, instead of stock's jump to the ends (or to 0/64/127, which LPF inherited from DARK REV's slot 5). Without FUNCTION a knob turns as stock: one unit a detent, x7 pushed.

| knob | stops (raw) | what they are |
|---|---|---|
| FREQ, RING HIGH | 0 3 24 45 67 88 109 127 | the 60 Hz floor, C2..C7 (+-19 cents at integer raw; C3 and C6 within 1 cent), the top (3,717 Hz) |
| FREQ, RING LOW, DOWN, UP | 0 21 43 64 85 107 127 | octaves above RANGE's base (64 exact; the others +-19 cents) |
| MIX | 0 32 64 96 127 | |
| FDBK / GAIN | 0 32 64 96 127 | GAIN 0, +3, +6, +9, +11.9 dB; FDBK up to its 0.40 cap |
| SRR | 0 22 32 47 64 89 116 127 | off, 22.05k, 16k, 11.025k, 8k, 5.5125k, 4k, 3,564 Hz (each within 0.6 %) |
| BRR | 0 36 56 67 80 96 116 127 | 24, 16, 12, 10, 8, 6, 4 bits below full scale (within 0.05 bit), max (3.16) |
| LPF | 0 23 40 57 74 92 109 127 | corner 100, 250, 500 Hz, 1, 2, 4, 8 kHz, off |
| AMPH | 0 32 64 96 127 | -90, -45, 0, +45, +88.6 degrees |

How: each slot's knob handler is the descriptor word at `P+0x12a + 4*slot`. The stock knob path `0x40055008` (and the FX page-2 editors) call it as `f(slot, detents, value)` and clamp what it returns; the stock handlers test FUNCTION (`0x46c7dd26`) and PERSONALIZE's FUNCTION + ENCODER (`0x800000a0`). `func_stops.s` (a ColdFire unit, `Linked`) gives every continuous knob its own entry and table, so nothing depends on how the caller numbers page-2 slots; the manifest plants the entries through `Param(word_12a=)`. FREQ picks its table on each turn from the current track (`0x80000000`), the open page (`0x460d1684`: 3 FX1, 4 FX2) and that page's page-2 bytes in the track's live lane (`0x80000810 + 72 t`, `+0x32` / `+0x38`: RANGE at +0, MODE at +2). The walk is cxosc's `po_knob` form: the next stop strictly above or below the value, so a value between stops lands on the nearest one in the turn's direction, and past the last stop it stays. `tools/verify/verify_lofi2_knobs.py` (a gate) assembles the unit alone and runs every entry under Unicorn: each table both ways and from every value, multi-detent turns, plain and pushed turns, PERSONALIZE's FUNCTION + ENCODER, and FREQ's table switch on MODE/RANGE across FX1/FX2 and tracks 1 and 8.

## Readouts

The knobs print what they set, not 0-127 (`readouts.s`, a DRAM unit; the `P+0x0ca` formatters, `Param(formatter_word=)`). On a FUNC stop the stop's name shows; between stops, the value to three digits (tenths for BRR and GAIN, whole degrees for AMPH). Five characters at most.

| knob | on the stops | between them |
|---|---|---|
| FREQ, RING HIGH | C2 to C7 (the nearest C: the knob's step is 56 cents); 60.0 and 3.72k at the ends | Hz |
| FREQ, otherwise | Hz | Hz |
| MIX | 0-127 | 0-127 |
| GAIN (RING) | 0dB, +3dB, +6dB, +9dB, +12dB (11.9) | dB |
| FDBK (DOWN, UP) | 0-127 | 0-127 |
| SRR | 44.1k, 22k, 16k, 11k, 8k, 5.5k, 4k, 3.56k | the rate in Hz |
| BRR | 24BIT, 16BIT, 12BIT, 10BIT, 8BIT, 6BIT, 4BIT, 3.2 | bits |
| LPF | 100, 250, 500, 1k, 2k, 4k, 8k, OFF | the corner in Hz |
| AMPH | -90, -45, 0, +45, +89 | degrees |

FREQ and FDBK / GAIN read MODE and RANGE by the FUNC stops' lookup (the current track, the open page). Stored values are unchanged. `verify_lofi2_knobs.py` compares every value with the engine's own numbers.

Note for `docs/firmware/PARAM_PAGES.md`: the "page class handler" at `E+0x176` (section 4) is `P+0x13e` = slot 5's knob handler, not a per-page field; `0x400328e4` is DARK REV's (and the other class-B effects') slot-5 handler, which is where LPF's FUNC stop at 64 came from.

## Design

- **Ring mod** is not stock's: WarpFold's parabolic carrier `4p(1-|p|)` under an exponential six-octave taper (the MF-102's ranges, 2-130 Hz and 60-4,000 Hz, are each exactly six octaves). An exponential taper has no zero: FREQ 0 is the base frequency, not silence. One knob step is 6/128 octave (56 cents), so the knob word's LFO fraction (bits 15-8) is kept, and the carrier step glides to the block's value (about 1.5 ms, see the glides below), for the ring mod and the shifter alike.
- **The shifter is stereo**: two Hilbert allpass pairs (Olli Niemitalo's 90-degree pair: eight sections `y[n] = a^2 (x[n] + y[n-2]) - x[n-2]`, his coefficients squared) sharing one oscillator, rather than BodeShift's analytic pair on the mono sum, which would collapse the image at MIX 127. Direction is the carrier's: DOWN runs the oscillator backwards (sin is odd, cos even, so I·cos + Q·sin(−t) is the lower sideband), so UP/DOWN costs nothing in the loop; the step in use takes the same sign at a MODE change, made only once the wet is fully ducked, so the carrier never glides through 0 Hz. The chains are a ring of 40 words walked by modulo pointers, one channel a pass, so each section's loads and stores ride along with its arithmetic; FDBK needs the previous output, so the feedback stays inside this one stage.
- **SRR** is our own fractional sample-and-hold: a phase advances by `inc` a sample and the held pair is re-latched on each wrap. `inc` comes from the module's own table (`SRR_INC`, 129 words, carried by `DspSection.ptable`), indexed by the knob and interpolated by the fraction an LFO leaves in the knob word, and it glides to its target per sample (about 1.5 ms), so a turn does not step at the block rate. The rates are stock LO-FI's as measured on the unit (a 1 kHz tone through each over USB, the rate read from the images): 8,018 Hz at 64 and 3,564 Hz at 127, a hold of L(k) = (k+128)^2/4096 - 3.5 samples, floored at 1. The September port of stock's code held twice as long at every setting (4,009 Hz at 64, 1,782 Hz at 127).
- **BRR** is our own quantiser: `y = round(x * 2^-E) * 2^E`, E the step above the LSB in bits. E = 23(1 - (1 - 0.78125 k/128)^2) - 1, floored at 0, stock LO-FI's curve (measured against stock from DC plateaus: within 0.01 bit at every setting from 16 to 127; the -1 is the bit stock's own arithmetic carries), from the module's own table (`BRR_E`, 129 words after `SRR_INC` in the same `ptable`), interpolated by the knob word's LFO fraction and gliding per sample (1/64 a sample, about 1.5 ms). E's whole bits are a variable shift; its fraction (to 1/128 bit) indexes one 129-word table, `m = 2^-(j/128)`, read from both ends: `1/(2m) = 2^((j-128)/128)` is the entry at 128 - j, so the step's mantissa and its reciprocal are a pair to 1.4e-7 and the gain below the clip is unity at every setting. At BRR 0 the held sample passes untouched. A rounded sample a step above full scale is caught by the limited move into the shelf.
- **LPF** is our own first-order high shelf: `y = x - kd (x - A x)/2`, A a first-order allpass with coefficient c. With kd = 3/4 that is unity at DC and 1/4 (-12.04 dB) at Nyquist, the depth the ported stock shelf had at every setting. A first-order shelf has no resonance, so its gain is at most 1 at every frequency: safe inside a sound-on-sound feedback loop, which is where it is used. c comes from the module's own table (`LPF_C`, 129 words at +387 in the `ptable`): the allpass break frequency (the shelf's -2.7 dB point; -6 dB is about twice it) runs exponentially from 100 Hz at 0 to 16 kHz at 126, interpolated by the knob word's LFO fraction. The ported shelf used stock EQUALIZER's frequency mapping, which left the corner under 100 Hz for the whole bottom half of the knob (a flat 12 dB cut there) and packed the sweep into the top 40 values. At 127, kd goes to 0 and the output is the input bit for bit; the ported shelf was still -1.8 dB at 15 kHz there, which compounds on every pass of a feedback loop. c and kd glide per sample (1/64 a sample, snapping onto the target). The allpass feeds the bits its store drops back into the next sample (first-order error feedback), so rounding cannot build a dead band when c is near 1: the ported shelf's impulse response summed to 0.32 at LPF 0 where it should be 1. No stock table is read, so payload A and B run the same numbers.
- **Every continuous knob glides.** FREQ, MIX, GAIN/FDBK, SRR, BRR, LPF and AMPH all keep the knob word's LFO fraction (bits 15-8) and glide to the block's values. All but BRR go through `lf_gset`, which works out each one's step once per block, a one-pole at the block rate ((63/64)^16 kept per block, the old per-sample glide's own rate, about 1.5 ms) spread over the block as a linear ramp, and the stage only adds it. When the step rounds to nothing the value snaps onto the target, so 0, unity and the LPF bypass are exact. At block ends the values track the old per-sample glide to within about 90 LSB. BRR's E keeps the per-sample one-pole (1/64 a sample, inline, about 12 cycles): its step is mostly noise, and its turn gate reads a statistic of that noise, so its trajectory is kept exactly. That gate is close to its own noise floor: the 654-cycle source also fails it with a 97.1 Hz tone (-52.9 dBFS), the excess landing at no fixed block position. verify_lofi2 turns each one 20 -> 110 under -70 dBFS.
- **The engine runs stage by stage.** Each stage (the MODE duck and MIX, the modulator with its crossfade, SRR, BRR, LPF) is its own pass over the block of up to 16 samples, in place in the track's buffer, so its values stay in registers instead of being reloaded for every sample. The oscillator is worked out once for both channels, and BRR is skipped at 0. The layout is Jannik Aßfalg's ([Modwerk](https://github.com/repeat98/modwerk), LOFI2 0.1.2, MIT), on the arithmetic of the one-loop engine it replaces, and the output is the same bit for bit: 0 differences in 724 renders of the two under `dsp_host` (every MODE, knob sweeps, LFO fractions, splits, dirty memory; a control with one table word off by one was seen).
- **Cost, and how many fit.** Executed instructions a sample, every knob at its dearest: DOWN 194 (409 before), RING 131 (253); 796 words (821). On a MKII (OCTABAM56, 31 Dec 2026), DOWN, every knob at 127, USB streaming, the LOAD METER: **sixteen copies at once, eight a core**, DSP0 70 %, DSP1 63 %, WORST FRAME 92; about 6 % of a core each. An FX1 effect on the same track takes from the same core.
- **Its instruction forms** that nothing else in octabam uses (87, moves between registers alone not counted; the ring's own also at its wraps) ran one at a time on both cores of that unit through FORM PROBE (OCTABAM58, 31 Dec 2026), eight states each: every register, pointer, condition code and memory word as the manual says.
- **Image rejection.** The unwanted sideband sits about 45-55 dB under the wanted one across the band (analytic, ideal mixer: -49 dB at 100 Hz, -44 at 300 Hz, -55 at 1 kHz, -49 at 3 kHz, -51 at 5 kHz, -50 at 10 kHz, -46 at 15 kHz); verify_lofi2 measures it under `dsp_host` at 1, 3, 5, 10 and 15 kHz. The sections take Niemitalo's coefficients squared; loaded unsquared, the I/Q difference is off 90 degrees and the image rises to about -20 dB.
- `init` zeroes the whole instance block (`$00..$83`), then starts the wet fully ducked, so a fresh instance fades in.
- **GAIN** makes up the ring path's level. The ring product sits 2.73 dB under the dry (the parabolic carrier's RMS is sqrt(8/15)), and a sub-audio tremolo reads lower still (its envelope averages 2/3). GAIN is 2^(k/64), computed per block as `2^n * 2^f` with a quadratic for `2^f` (exact at 0 and 1, within 0.023 dB between), stored as GAIN/4 and applied with `asl #2`, so GAIN 0 is bit-exact unity. Above unity a hot input clips at the store's limiter.
- **AMPH** is bipolar: the knob word less `$400000` runs from -1/4 cycle (knob 0, -90 degrees) to 63/256 cycle (knob 127, +88.6 degrees) in phase units. Every distinct stereo motion of a ring mod lives inside +-90 degrees: offsets of theta and 180-theta give the same envelope with lead and lag swapped, and the sign says which channel leads.
- **The MODE duck.** A MODE change swaps one modulator for an unrelated one, or flips Q's sign, which is a step in the output. The wet is ducked to dry over 5 ms, the running mode switches only once it is fully out (at the next block boundary), and the wet returns over 5 ms. The flags read the running mode, never the knob, and MIX runs at m*(1-e), exactly m when nothing is ducking.

## Open

- Stock LO-FI follows its hold with a fixed linear-phase FIR near Nyquist (seen in its step response: symmetric pre-ringing, 7-10 samples of latency); LOFI2 does not, and at stock's rates it is not what makes stock's SRR sound smoother.
- Under `dsp_host`, stock LO-FI clips its input at +-0.5 FS at every BRR setting, 0 included (a +-0.95 FS ramp). Not checked on the unit, where the input may arrive scaled; LOFI2 does not copy it, and its BRR gate stays inside +-0.45 FS.
- On page 2, MODE names itself (RING / DOWN / UP in the name field) and the turn-flash prints the same word beneath it; RANGE and AMPH show their values only while turned.
- Tuning by ear: whether six exponential octaves suit the knob, and the SHIFT range pair.
- From a model of the structure (not measured): the parabolic sine's carrier-harmonic spurs sit near -63 dBc (a 1024-entry interpolated table would reach about -104 dBc, at a cost in cycles and table space; LOFI2 owns no Y memory), and the Hilbert sections' truncating stores leave a limit cycle near -100 dBFS after the input stops (rounding toward zero removes it, at a few instructions a section).
