VOID is a noise and grit effect for FX2 that replaces **COMB FILTER**. It
blends the clean dry input with shaped noise gated by an audio-rate LFO or by
a track KEYBUS envelope, creating vinyl crackle and rhythmic AM texture.

The noise passes through **HPF**, **COLR**, **DRV**, **FDBK**, and amplitude
modulation while the dry signal stays clean. **BAL** controls the balance
between dry and noise (there is no separate **MIX** knob). SETUP **SRC** and
**KEY** choose what modulates the noise:

![VOID SRC=LFO: RATE/SHPE LFO amplitude-modulates the noise.](../../img/void/path.svg)

## Access

Select a track, press **`[FX2]`**, and choose **VOID**.

- Page 1: **BAL**, **RATE** or **REL**, **COLR**, **HPF**, **DRV**, **FDBK**
- Page 2 (SETUP): **MODE** (**SHPE**), **ATK**, **WID**, **SRC**, **KEY**

## Operation

- **BAL** crossfades between dry audio and noise (**0** is exact dry; **127**
  is pure noise). AM, **DRV**, and **FDBK** affect only the noise path.
- **COLR** and **HPF** filter the noise path only. **COLR** at 127 leaves the
  low-pass filter open, and **HPF** at 0 bypasses the high-pass filter.
- **SRC** (SETUP): **LFO** (default) uses **RATE** and **MODE**. **TRCK**
  uses a KEYBUS envelope with **ATK** and **REL**. **KEY** (SETUP) picks
  **SELF** (this track’s dry level) or **T1**…**T8** (that track’s KEYBUS).
  When the source is quiet, the noise stops. **MODE** is idle in **TRCK**
  mode except as the envelope curve selector. This needs **KEYBUS**.
- Muting a track carrying VOID applies the stock post-FX cut in every MUTE
  MODE. In **OTFX**, this also cuts VOID's generated noise while another track
  drives **KEY**.
- **WID** adds stereo grit using a second noise generator routed through the
  same **HPF**, **COLR**, and **DRV** stages (without **FDBK**). At **0**, the
  noise is mono.
- Combining **FDBK** and **DRV** produces intense resonance. The feedback loop
  is AC-coupled so it continues scraping without latching.

## Parameters

| Page | Knob | Range | Default | What it does |
|---|---|---|---|---|
| 1 | BAL | 0..127 | 0 | dry↔noise (0 = exact dry, 127 = pure noise) |
| 1 | RATE | 0..127 | 72 | LFO rate when SRC=LFO (`REL` when SRC=TRCK) |
| 1 | COLR | 0..127 | 64 | noise low-pass; 127 = open |
| 1 | HPF | 0..127 | 0 | noise high-pass; 0 = bypass |
| 1 | DRV | 0..127 | 0 | soft-clip on noise only |
| 1 | FDBK | 0..127 | 0 | one-sample feedback on noise only |
| 2 | MODE | 1 / 2 / 3 | 1 | LFO wave or envelope curve when SRC=TRCK |
| 2 | ATK | 0..127 | 0 | attack time when SRC=TRCK (0 = follow each sample) |
| 2 | WID | 0..127 | 0 | mono → stereo grit |
| 2 | SRC | LFO / TRCK | LFO | AM source |
| 2 | KEY | SELF / T1..T8 | SELF | dry level or KEYBUS track when SRC=TRCK |