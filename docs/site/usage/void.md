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

- Page 1: **BAL**, **RATE**, **COLR**, **HPF**, **DRV**, **FDBK**
- Page 2 (SETUP): **SHPE**, **WID**, **SRC**, **KEY**

## Operation

- **BAL** crossfades between dry audio and noise (**0** is exact dry; **127**
  is pure noise). AM, **DRV**, and **FDBK** affect only the noise path.
- **COLR** and **HPF** filter the noise path only. **COLR** at 127 leaves the
  low-pass filter open, and **HPF** at 0 bypasses the high-pass filter.
- **SRC** (SETUP): **LFO** (default) uses **RATE** and **SHPE**. **TRCK**
  uses a KEYBUS envelope (level only; no other track’s audio enters VOID).
  **KEY** (SETUP) picks **SELF** (this track’s dry level) or **T1**…**T8**
  (that track’s KEYBUS). When the source is quiet, the noise stops.
  **RATE** and **SHPE** are idle in **TRCK** mode. This needs
  **KEYBUS**.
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
| 1 | RATE | 0..127 | 72 | LFO rate; idle when SRC=TRCK |
| 1 | COLR | 0..127 | 64 | noise low-pass; 127 = open |
| 1 | HPF | 0..127 | 0 | noise high-pass; 0 = bypass |
| 1 | DRV | 0..127 | 0 | soft-clip on noise only |
| 1 | FDBK | 0..127 | 0 | one-sample feedback on noise only |
| 2 | SHPE | SIN / SQR / SAW | SIN | LFO shape; idle when SRC=TRCK |
| 2 | WID | 0..127 | 0 | mono → stereo grit |
| 2 | SRC | LFO / TRCK | LFO | AM source |
| 2 | KEY | SELF / T1..T8 | SELF | dry level or KEYBUS track when SRC=TRCK |
