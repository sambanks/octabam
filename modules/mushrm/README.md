# `mushrm` — MU-SHRM

A per-track filter insert, FX1 or FX2, **mono** (L and R are summed, filtered once, and the result goes to
both sides, as the Mu-Tron III and the Sherman are mono): the Mu-Tron III's photocell (an envelope follower with a fast attack and
a slow release) moves two state-variable filters in the manner of the Sherman Filterbank 2, with the Sherman's
dirt: noise, the switched-capacitor clock that holds the output and leaks into it, and an asymmetric
saturation. KEY lets another track move the filter (the Mutronics Mutator's external input), through KEYBUS.

Author: MaMarko (Marko Brajković, [braikomarko-hub](https://github.com/braikomarko-hub)): the idea, the choices, the listening and the tests on the unit.
**The code was written by Claude (Anthropic)**: model, generator, assembly and gate.

Mu-Tron is a trademark of its owners, and the Sherman Filterbank and the Mutronics Mutator are products of
their makers. This module is not affiliated with or endorsed by any of them; the names only say what it is
modelled on. It takes laws and behaviour (an envelope follower with a fast attack and a slow release, a
photocell, two state-variable filters, a switched-capacitor clock), not text, artwork or code.

## Knobs

| page | slot | name | range | what it does |
|---|---|---|---|---|
| 1 | 0 | BASE | 0–127 | F1 at rest: 30 Hz .. 10 kHz, exponential |
| 1 | 1 | SENS | −64..+63 | how much the photocell hears: −18 .. +18 dB |
| 1 | 2 | DPTH | −64..+63 | how far the photocell moves F1: 0 none, up opens, down closes, up to 5 octaves |
| 1 | 3 | RES1 | 0–127 | F1's resonance |
| 1 | 4 | RES2 | 0–127 | F2's resonance |
| 1 | 5 | HARM | P-24 .. P+24, S-24 .. S+24 | F2 against F1 (−24 −19 −12 −7 −5 0 +5 +7 +12 +19 +24 semitones); P parallel, S series |
| 2 | 6 | MORF | 0–127 | low-pass (0) → band-pass (64) → high-pass (127), continuous |
| 2 | 7 | KEY | OFF, T1..T8 | who moves the photocell: this track, or that track's block peak on KEYBUS |
| 2 | 8 | SPD | 0–127 | the photocell's speed: 64 = 4 ms attack, 45 ms release; 0 four times slower, 126 about four times faster; **127 = GATE** |
| 2 | 9 | DRIV | 0–127 | 0 .. +30 dB in; two thirds of the dB come back off at the output |
| 2 | 10 | ASYM | 0–127 | the asymmetric saturation, at the input and (half of it) at the output |
| 2 | 11 | DIRT | 0–127 | 0 clean; 1..63 noise + the clock at 100 × F1; 64..127 noise + the clock at 50 × F1 |

GATE (SPD 127): the photocell is either closed or open (at the LED law's middle) and also opens and closes the
output, so a track keyed to a kick plays only on the kick.

## How it works

- **The photocell**, once a block: the peak of |L+R|/2 of the block (or, with KEY, the word KEYBUS publishes for
  that track), through SENS, a LED law (−24 dB .. −6 dB onto 0 .. 1, from log2 by the LOG table), then a one-pole
  whose coefficient depends on the direction (attack or release) and on SPD. The coefficients assume the unit's
  16-frame block.
- **The filters**: Zavalishin's TPT state-variable filter, two, on the mono sum. Each block takes g = tan(πf/fs) from a
  69-word table (an eighth of an octave a point, linear interpolation), k = 1 − 0.98 RES, and 1/(1 + g(g + 2k)) by
  four Newton steps. The band-pass state goes through n − n³/6 every sample, so the resonance cannot run away.
  F2 is HARM's step from F1; in series it filters F1's output.
- **The dirt**: a 24-bit Galois noise register (x²⁴ + x⁷ + x² + x + 1, two steps a sample) at −60 .. −30 dB
  before the filters; the clock's phase advances 100 or 50 × F1 a second; at each tick the output is held, and a
  square at the clock's rate, its depth proportional to the held sample, is added (the clock that leaks). Once the
  clock passes half the sample rate (F1 above about 220 Hz at 100:1, 440 Hz at 50:1) it holds every sample and
  leaks nothing: the dirt is audible with F1 low, as on the Sherman.
- **The saturations**: v + a v², then s − s³/3, at the input (ASYM/2) and at the output (ASYM/4); a DC blocker
  after them.
- **Mono**: (L + R)/2 in, the one result out on both sides, as the Mu-Tron III and the Sherman are mono.
- **DIRT 0 and GATE off skip their code** (a branch a sample each): the clock and the noise stand still.
- **State**: about 60 words of the instance's r7 block (`$00..$3d`, below the `$84` limit). No delay line: it
  runs in FX1 and FX2.
- **Tables**: 130 words (LOG 33, EXP2 17, G 69, HARM 11), the module's ptable, parked in the stock curve bank in
  a remix without DJ EQ.

## Guards

- **At most six on a DSP core, built in.** Eight on a core (FX1 and FX2 of its four tracks) would ask 8 × 393..488
  cycles a sample of the 3,120 usable (`interlock_scan`, below); six ask at most 2,928. MU-SHRM runs on every FX1
  and on the FX2 of T2, T4, T6 and T8 (r7 `0x6500`, `0x6b00`), and is an exact dry pass on the FX2 of T1, T3, T5 and
  T7 (r7 `0x6200`, `0x6800`), where it writes nothing. Six beside the other effects of a core can still exceed it.
- **Knob bytes out of range** (a stored byte past a slot's count): HARM above 21 is taken as 21, KEY above 8 as
  OFF; every knob is masked to its 7 bits, so an LFO's low bits are ignored.
- **The resonances cannot run away**: each band-pass state goes through n − n³/6 every sample; an impulse at full
  resonance with every knob at its maximum decays (the gate checks the tail).
- **No write outside its r7 block and the frames** (`dsp_host -guard`, in the gate).

## Sources

- V. Zavalishin, *The Art of VA Filter Design* (the topology-preserving state-variable filter, the TPT SVF).
- Musitronics Mu-Tron III and Mu-Tron III+ owner's material and schematic: the photocell envelope follower (a LED and
  an LDR in a loop), its fast attack and slow release, its two modes (up and down), the filter's three outputs.
- Sherman Filterbank 2 owner's material and published descriptions: two filters in series or parallel, the
  switched-capacitor clock (LTC1060) and its leak into the audio, the input drive.
- Mutronics Mutator: the external input moving the filter.
Behaviour and laws only; the photocell's law, the clock's leak and the noise's level were set by ear on the model,
not measured from the units.

## The model and the gate

`tools/mushrm/mushrm_ref.py` is the integer model: every word 24 bits, every multiply kept whole in the
accumulator until the move that floors and limits it. `tools/mushrm/gen_mushrm.py` writes `mushrm.asm` from the
model's constants, using only instruction forms with a stock site or a CHIP.md register row.
`tools/verify/verify_mushrm.py` (an image-stage gate: the remix's own build) runs the assembly in `dsp_host` on both payloads, FX1 and FX2 instances, and
compares every sample of both sides with the model: the knobs' corners, GATE, KEY T1..T8 each reading its own
track's KEYBUS word, series and parallel, the dirt, out-of-range bytes, junk in the knob words' low bits, silence
and 60 random knob sets, the eight r7 blocks of a core (where it runs and where it is dry); it also runs `-guard` and
an impulse at full resonance. It reads the remix's image (the table parked in the curve bank when DJ EQ is out) and
the id the remix gives MU-SHRM. It needs a `dsp_host` with `-xword`.

## Cost

`interlock_scan` (sambanks/main's model from the DSP56300 manual, not a measurement): 393 cycles a sample at the
defaults (230 instructions), 488 with every feature on (DIRT, GATE, series). About 840 words of P, 130 of table.

## Not covered

- The unit's cycles: the figures above are `interlock_scan`'s; LOAD METER has not been read with MU-SHRM.
- The photocell's law, the clock's leak and the noise's level are choices, made by ear on the model, not
  measured from a Mu-Tron III or a Sherman Filterbank.
