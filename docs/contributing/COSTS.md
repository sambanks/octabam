# Slot costs: what each effect costs on a unit

`tools/remix/slot_costs.json` holds the DSP cost of one effect slot as a share
of a frame, read from the LOAD METER on a unit. `tools/remix/costs.py` merges
new measurements into it and bounds a remix against it. Measured figures are
marked as such; the bound is arithmetic over them.

```bash
python3 tools/remix/costs.py table                                  # every effect: worst slot cost, settings read
python3 tools/remix/costs.py check stock-meter-a                    # worst-case core load of a remix
python3 tools/remix/costs.py check stock-meter-a --without FILTER   # the same with effects left out
python3 tools/remix/costs.py import out/hw/matrix/<label>/report.json ...   # merge new reports
```

## How a figure is made

A matrix layout (the hardware matrix, `tools/hw/ot_matrix.py run` on the
hardware branch) puts one effect on all 8 tracks of one
slot, FX1 or FX2, so a core carries 4 instances of it. Slot cost =
(core busy - BASE core busy) / 4, both from the LOAD METER's DSP record.

- Resolution: the busy readings are to 0.1 point, so a slot figure is good to
  about 0.03.
- Core 0 and core 1 agree to 0.1 point and FX1 and FX2 agree to 0.1 point for
  every effect read so far, so the catalog keeps both cores and takes the
  dearer.
- Pair and split layouts, layouts flagged CRASH, FREEZE, OVERLOAD or DROPS, and
  the bus remix's reports (its FX2 slots hold the rig) are not read.
- A new report replaces the entries for the same (effect, slot): a later run
  is a later build of the effect. The base of a remix is the dearest one seen
  across its reports.
- Settings: `def` is the module's default settings (MIX at 0 skips MODULATION's
  processing; each other effect has MIX or a wet path on). `dear` is every knob
  at its dearest. The stock effects were read at `def` only, so a stock effect
  whose cost moves with a knob or a select is not covered.

## How a remix is bounded

A core has 4 FX1 slots and 4 FX2 slots. The worst layout fills the FX1 slots
with the dearest FX1-capable effect of the remix and the FX2 slots with the
dearest effect of the remix, each at its dearest measured setting:

    worst core = base + 4 * max(FX1 effects) + 4 * max(FX2 effects)

A remix whose worst core is at or under the limit (95 % of a frame) cannot
overload the DSP in any configuration. `check` exits 0 on PASS, 1 on OVER or
UNKNOWN. UNKNOWN means an effect has no measured cost or the remix has no
measured base (a remix without LOAD METER, such as `cxosc-core`, has none).

What the bound does not cover:

- The ColdFire's share. EUCLID adds 6.8 points to the frame-interrupt share
  and its pair with LOFI2 dropped frames at 95.8 % DSP busy
  (`HARDWARE_MATRIX.md` on the hardware branch); the `table` marks it `*`.
- The limit. 98.2 % ran clean three times, 95.8 % with EUCLID dropped frames,
  105.3 % and 112 % overloaded the unit until a power-cycle; 95 % is the limit
  chosen, not a measured edge.
- Servers (BusVerb, BusDelay, SEND): the bus remixes are not bounded.

## What it holds

Slot costs from `octabam-inserts` (base 22.4 / 14.9 %: image I1, and a hardware-branch build carrying the MODULATION pass, I4),
`stock-meter-a` and `stock-meter-b` (base 22.4 / 14.9 %). Free everywhere =
at or under (limit - base) / 8 on both cores, 9.07 % on core 0 and 10.0 % on
core 1.

| effect | worst slot cost | at | settings read | ColdFire over base | free everywhere |
|---|---|---|---|---|---|
| LOFI2 | 13.64 % | FX2 mode1+dear | 6 | +0.3 points | no |
| MINIVERB | 12.29 % | FX2 def | 1 | +0.0 points | no |
| BBD | 11.34 % | FX2 dear | 2 | +0.1 points | no |
| VOID | 10.46 % | FX2 dear | 2 | +0.0 points | no |
| DISTORX | 9.45 % | FX2 dear | 2 | -0.0 points | no |
| MODULATION | 8.96 % | FX2 mode2 | 22 | +0.1 points | yes |
| CHARACTER | 8.90 % | FX2 mode1+dear | 12 | +0.1 points | yes |
| SPECTRUM | 7.90 % | FX2 mode2 | 16 | +0.1 points | yes |
| GATE VERB | 7.76 % | FX2 def | 2 | +0.0 points | yes |
| SHATTER | 7.46 % | FX2 mode1+dear | 6 | +0.1 points | yes |
| DJ EQ | 7.30 % | FX2 def | 2 | +0.0 points | yes |
| LO-FI | 6.66 % | FX2 def | 2 | -0.0 points | yes |
| SPRING REV | 6.38 % | FX2 def | 1 | +0.0 points | yes |
| CHORUS | 6.29 % | FX2 def | 2 | +0.1 points | yes |
| DARK REV | 5.49 % | FX2 def | 1 | -0.0 points | yes |
| TRANSIENT | 5.32 % | FX2 dear | 4 | +0.0 points | yes |
| PLATE REV | 5.27 % | FX2 def | 1 | -0.1 points | yes |
| PHASER | 5.19 % | FX1 def | 2 | +0.0 points | yes |
| FILTER | 5.11 % | FX2 def | 2 | +0.0 points | yes |
| EUCLID | 4.87 % | FX1 def | 6 | +6.8 points | yes* |
| STUTTR | 4.60 % | FX2 dear | 8 | +0.1 points | yes |
| EQUALIZER | 4.10 % | FX2 def | 2 | +0.1 points | yes |
| FLANGER | 3.15 % | FX2 def | 2 | -0.0 points | yes |
| COMB FILTER | 2.74 % | FX2 def | 2 | -0.0 points | yes |
| COMPRESSOR | 2.18 % | FX2 def | 2 | -0.0 points | yes |
| SPATIALIZER | 1.28 % | FX2 def | 2 | +0.0 points | yes |
| DELAY | 0.00 % | FX2 def | 1 | -0.0 points | yes |

`check` on `octabam-inserts`: worst core 112.9 % / 105.3 % (LOFI2 on the FX2
slots, MODULATION on the FX1 slots), OVER. Without LOFI2: 94.1 % / 86.6 %,
PASS. `stock-meter-a` and `-b`: 80.8 % / 73.3 %, PASS. The three overloading
layouts found on the unit ( `HARDWARE_MATRIX.md`) all have LOFI2
on FX2.

GATE VERB, SHATTER and DISTORX were read on a unit (images `COST-A` and `COST-B`, built from
`remixes/test/cost-a` and `cost-b`; base 22.4 / 14.9 %, the same as above). GATE VERB's dearest layout (every knob at
127, a `dear` the manifest gained for this) costs the same as its default, 7.75 %. SHATTER is 3.4 % at its defaults and
7.46 % at mode1+dear. DISTORX is bypassed at its defaults (about 0 %) and 9.45 % at its dearest, over the 9.07 % that
core 0 allows, so a remix carrying it fails `check`. That is v9's code: v10 (`modules/distorx/README.md` "v10") cuts the RAT's static cost from 291 to 223 settled and 240 calm
cycles a sample, which at the same 1.48 would put it near 7.2 % and 7.8 %, but nothing in this file has been read from it, and its
`dear` is now MIX 126 (the calm blend) so the next read lands on the dearer state. The 9.45 % above stays until that read replaces it. At every effect's dearest settings these three layouts were
flagged by the matrix for audio (GATE VERB: CLICKS STATIC LEVEL CLIP; SHATTER: ROUGH STATIC LEVEL RINGS; DISTORX:
STATIC LEVEL): RMS rose from about -35 dB to -8 to -14 dB. The static counts of `make cycles` ran 26 to 38 % under the
measured slot costs of the five effects read this way (measured over static, 1.36 to 1.60, mean about 1.5), so estimates from them
carry that spread.

STUTTR, BBD, MINIVERB and VOID were read the same way (images `COST-C`, `COST-G`, `COST-H`). The
catalog takes the mean busy of the play window; STUTTR's dearest layout varies with time (core 0 mean 40.8 %, maximum
45.1 %), so its slot cost is 4.60 % on the mean and 5.65 % on the maximum, and both are under the limit. BBD is 10.07 %
at its defaults and 11.34 % dear, MINIVERB 12.29 % (no `dear` is defined), VOID 7.05 % and 10.46 % dear; the three are
over the 9.07 % that core 0 allows. Measured over the `make cycles` static count: BBD 1.37, MINIVERB 1.55, VOID 1.40,
and STUTTR 0.49 on the mean, 0.60 on the maximum (its static count of 426 is above the measured cost).

Not read, and why:

- WAVE (the DSP effect, removed for the ColdFire machine; `git show 755a02ac:modules/wave/README.md`): with audio triggering it on all 8 tracks the frame interrupt fell from 2,756 to 1,378 a second (the matrix's
  `OVERLOAD`): the DSP needed two frame periods per frame, and the unit stayed degraded until a power cycle. Idle, with the
  transport stopped, it reads about 8 % a slot. It is a synth, so its cost depends on its voices. LOAD METER returned no
  per-slot rows under the overload, so there is no catalog entry.
- VOCODER: not run (static count 779, 17 % of a frame before any stall factor); a run risked another overload.
- RESONATOR: `fx1_only`, so the matrix put it on FX2 where it renders dry (about 0 %, invalid). To read it, a remix needs
  `fx1=("RESONATOR",)` so the plan places it on FX1. Parked, to revisit.
- EUCLID and TAPE ECHO: the round that carried them (`COST-D`, with MINIVERB, VOID, EVENTS) gave readings that did not line up
  with the layouts (the stock FX1 rows read two layouts late, and EUCLID's FX2 layout flagged FREEZE); not used. Each needs
  its own remix.
- SIDECHAIN_COMPRESSOR: its `moncommit` hook and LOAD METER's `otop_e2` patch the same dispatcher site (`P:0x50e` on
  payload A, `P:0x303` on B), so the image cannot carry both and the matrix cannot read it.

## Not in the catalog yet

No cost read on a unit: TAPE ECHO (now on the ColdFire; its DSP entry is a stub), DEVILISH,
SIDECHAIN_COMPRESSOR, MULTIBCOMP.

Modeled, not read (`tools/build/interlock_scan.py`, [CYCLE_SCAN.md](CYCLE_SCAN.md), the core manual's
cycle table and pipeline stalls on the executed path; where a unit figure exists, the model is a mean 3 % above it and
never more than 0.2 % below): VOCODER 27.5 %, CHARACTER TXTR 15.4 %, RESONATOR 6.7 %, VERBERATION 5.0 %, VIBRATO
3.7 %, MULTIBCOMP about 0.1 % (a stub path in the stock image). The servers, one instance: REVERB SERVER 17.6 %,
DELAY SERVER 18.3 % (CLEAN) to 26.4 % (GRAIN), of which 11.3 % is the exit pad it carries only on a track's own FX2 slot (not under AUX FRAME), SEND 1.3 %. The model has no term for the shared window's fetch wait
state: a window effect costs about one more cycle for every word it fetches (`CYCLE_SCAN.md` section 1). The catalog takes only readings, so none of these is in
`slot_costs.json`. They replace the `make cycles` estimates (static price x about 1.4, inferred): VOCODER about 24 %,
RESONATOR about 14 %, CHARACTER TXTR about 12 %; WAVE (the DSP effect, removed) was about 33 %.
P words per effect are not in the catalog.
