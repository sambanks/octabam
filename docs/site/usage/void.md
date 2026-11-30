VOID is a noise and grit effect for FX2 on Ilia's builds (its own menu row;
**COMB FILTER** stays available when the remix lists it). It blends the clean
dry input with shaped noise gated by an audio-rate LFO or by
a track KEYBUS envelope, creating vinyl crackle and rhythmic AM texture.

The noise passes through **HPF**, **COLR**, **DRV**, **FDBK**, and amplitude
modulation while the dry signal stays clean. **BAL** crossfades dry audio and
noise. SETUP **SRC** and **KEY** choose what opens the gate.

![VOID SRC=LFO: RATE and MODE drive the LFO into the noise path.](../../img/void/path.svg)

![VOID SRC=TRCK: KEYBUS envelope with ATK, REL, and MODE.](../../img/void/path-trck.svg)

## Access

Select a track, press **`[FX2]`**, and choose **VOID**.

- Page 1: **BAL**, **RATE** or **REL**, **COLR**, **HPF**, **DRV**, **FDBK**
- Page 2 (SETUP): **MODE**, **ATK**, **WID**, **SRC**, **KEY**

## Operation

- **BAL** runs from exact dry at **0** to pure noise at **127**. **DRV**,
  **FDBK**, and AM hit the noise path only.
- **COLR** and **HPF** filter the noise path only. **COLR** at **127** leaves
  the low-pass filter open. **HPF** at **0** bypasses the high-pass filter.
- **SRC** = **LFO** (default): **RATE** sets the scrape speed. **MODE** picks the
  LFO contour (below).
- **SRC** = **TRCK**: **KEY** picks **SELF** (this track's dry level) or
  **T1**…**T8** (that track's KEYBUS peak). **ATK** and **REL** smooth the
  envelope. **MODE** reshapes how that envelope opens the noise (below). The
  remix must include **KEYBUS**.
- **WID** adds stereo grit using a second noise generator through the same
  **HPF**, **COLR**, and **DRV** stages (without **FDBK**). At **0**, the
  noise is mono.
- **FDBK** with **DRV** gives a resonant scrape. The feedback loop is
  AC-coupled so it keeps moving without latching.

## MODE

SETUP **MODE** steps **1**, **2**, and **3**. It always affects how strongly
the noise opens; meaning depends on **SRC**.

| **MODE** | **SRC** = **LFO** (you hear…) | **SRC** = **TRCK** (you hear…) |
|---|---|---|
| **1** | Smooth pump: rounded AM, vinyl-like breathe | Linear follow: noise tracks the **KEY** level directly |
| **2** | Hard chatter: noise on or off each half cycle | Soft curve: gentler rise and fall than linear |
| **3** | Rising scrape: ramps through the cycle, then drops | Hard curve: quiet at low **KEY** level, opens quickly as level rises |

## TRCK envelope

With **SRC** = **TRCK**, the amplitude target is the rectified level of the
chosen **KEY** source. **ATK** **0** snaps the envelope to each new peak;
higher **ATK** smooths attacks. **REL** sets how fast the envelope falls when
the source goes quiet. While the key stays at zero, the noise gate stays down.

## Muting and MUTE MODES

**PERSONALIZE** > **MUTE MODE** (module **MUTE MODES**) sets what happens when
you mute or solo out a track. **OT** matches stock: the sound cuts right after
the FX. **OTFX** and **OTFX-T** keep delay and reverb tails on muted tracks while
the dry path stays off. **DT-T** lets the current note finish on its amp
envelope.

With **SRC** = **TRCK** and **KEY** on another track, stock **OTFX** can leave
the VOID track scraping from that **KEY** level even when this track is muted.
VOID restores the post-FX cut on the **VOID track itself** in every **MUTE MODE**,
including **OTFX** and **OTFX-T**, so muting **T5** silences **T5**'s VOID
output. The track named in **KEY** can keep playing.

Example: **T5** has VOID, **KEY** = **T1**, **BAL** high. You mute **T5** in
**OTFX**: **T1** keeps playing; **T5** stays silent, including VOID noise.

Solo and pattern mutes behave like the rest of the Part: if the VOID track is
muted or soloed out, the cut above applies while that mute is active.

![VOID on T5 with KEY T1: muting T5 cuts T5 output; T1 keeps playing.](../../img/void/path-mute.svg)

## Parameters

| Page | Knob | Range | Default | What it does |
|---|---|---|---|---|
| 1 | BAL | 0..127 | 0 | dry↔noise (0 = exact dry, 127 = pure noise) |
| 1 | RATE | 0..127 | 72 | LFO rate when SRC=LFO (`REL` when SRC=TRCK) |
| 1 | COLR | 0..127 | 64 | noise low-pass; 127 = open |
| 1 | HPF | 0..127 | 0 | noise high-pass; 0 = bypass |
| 1 | DRV | 0..127 | 0 | soft-clip on noise only |
| 1 | FDBK | 0..127 | 0 | one-sample feedback on noise only |
| 2 | MODE | 1 / 2 / 3 | 1 | AM contour: see **MODE** (LFO wave or TRCK curve) |
| 2 | ATK | 0..127 | 0 | attack time when SRC=TRCK (0 = follow each sample) |
| 2 | WID | 0..127 | 0 | mono → stereo grit |
| 2 | SRC | LFO / TRCK | LFO | AM source |
| 2 | KEY | SELF / T1..T8 | SELF | dry level or KEYBUS track when SRC=TRCK |