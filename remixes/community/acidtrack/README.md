# `acidtrack`

**aCiDtRacK** is MaMarko's live acid rig: up to two
[OCTA-303](../../../docs/site/usage/octa303.md) tracks with the Devil Fish mods, a pedal
and a compressor chain for the mix, and MORPH and KITS for long sets.

## What is in it

| | |
|---|---|
| Machine | OCTA-303 with **OCTA303 SEAM**: the voice's filter, FM, VCA, Muffler, distortion and output stage run on the DSP, the sequencing and the oscillator on the ColdFire. Two playing voices leave the ColdFire room for the rest of the image. |
| On the 303 | **DEVILISH**: the Devil Fish's twelve knobs (overdrive, filter FM, Muffler, filter tracking, slide time, accent sweep). |
| Effects (FX1 and FX2) | **DISTORX** (BOSS SD-1, Pro Co RAT, Turbo RAT), **VCA160** (the dbx 160, side-chain KEY from any track through KEYBUS), **MODULATION**, **DEVILISH**. |
| Effects (FX2) | **FET76** (the UREI 1176LN limiter, for the master after VCA160), **VERBERATION** (ROOM, PLATE, HALL and 80S, with a desk-style gate), stock **DELAY**. |
| Live | **MORPH** (track + UP/DOWN morphs the scene by itself), **KITS**, **TRACK PATTERNS**. |
| Other | **LOAD METER**, USB audio out of the MASTER pair, **BRAIN** (FX presets from the card, REMIX SWITCH). |
| Lighter frames | **DELAY REST** (a track whose stock DELAY is silent skips the delay's ring transfers), **PART SRAM** (the recorder calls read the Part from SRAM, not CS1), **FRAME GUARD** (a late frame interrupt waits out the window where the DSP's exchange stalls at START). Less ColdFire time every frame, nothing on the panel changes. |

VERBERATION takes the place of the three stock reverbs: a Part saved with PLATE REV, SPRING REV or DARK REV opens on
VERBERATION in PLATE, ROOM or HALL mode (VERB PARTS). The other stock effects are left out to make room for the DSP code.

## Use

- Put OCTA-303 on at most two tracks; a third becomes FLEX.
- dEVILish goes on the OCTA-303 track's FX1 or FX2.
- For the master: VCA160 then FET76, with VCA160's KEY on the kick's track for pumping.

```bash
make image REMIX=acidtrack BUILD=1
```
