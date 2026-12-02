VOID is a noise and grit effect for FX2. It has its own menu row, so **COMB FILTER** remains available. VOID mixes clean audio with shaped noise. An LFO or the level of the track or physical inputs opens the noise gate.

Select a track, press **[FX2]**, and choose **VOID**. The first page has **BAL**, **RATE** or **REL**, **COLR**, **HPF**, **DRV**, and **FDBK**. The SETUP page has **MODE**, **ATK**, **WID**, **SRC**, and **EXT**.

![VOID main page.](../../img/void/main.png)

![VOID SETUP page.](../../img/void/setup.png)

## Source and balance

**SRC** selects the signal that controls the noise gate:

| SRC | Gate follows | Audio at BAL 0 |
|---|---|---|
| LFO | Internal LFO | Track |
| TRCK | This track's audio level | Track |
| AB | Physical inputs A and B | Track and AB, set by EXT |
| CD | Physical inputs C and D | Track and CD, set by EXT |

**EXT** works with **SRC=AB** or **SRC=CD**. At **0**, BAL's clean side is the track. At **127**, it is the selected input pair. Values between blend the two. This lets VOID use an input pair without a THRU machine on another track. With LFO or TRCK, EXT has no effect.

**BAL** then blends that clean side with VOID's noise. At **0**, the output is clean audio selected by EXT. At **127**, it is only gated noise. **HPF**, **COLR**, **DRV**, **FDBK**, and amplitude modulation affect the noise only.

![VOID with SRC=TRCK: this track's level controls the noise.](../../img/void/path-trck.svg)

## Gate controls

With **SRC=LFO**, **RATE** sets the speed and **MODE** selects the contour:

| MODE | LFO contour |
|---|---|
| 1 | Rounded pump |
| 2 | Hard on/off chatter |
| 3 | Rising ramp, then drop |

![VOID with SRC=LFO.](../../img/void/path.svg)

With **SRC=TRCK**, **AB**, or **CD**, the first-page control reads **REL**. **ATK** smooths the envelope's rise; **REL** smooths its fall. **ATK=0** follows attacks immediately. **MODE** sets the envelope curve: **1** linear, **2** softer, **3** harder. When the source is quiet, the noise gate closes.

**WID** adds stereo grit with a second noise generator. At **0**, the noise is mono. **FDBK** adds one-sample feedback to the noise; **DRV** shapes it.

## Muting

Muting or soloing out the track carrying VOID cuts its output after FX, including generated noise. This also applies when **MUTE MODES** is set to **OTFX** or **OTFX-T**.

## Parameters

| Page | Knob | Range | Default | Action |
|---|---|---|---|---|
| 1 | BAL | 0..127 | 0 | Clean audio to gated noise |
| 1 | RATE / REL | 0..127 | 72 | LFO speed or envelope release |
| 1 | COLR | 0..127 | 64 | Noise low-pass; 127 is open |
| 1 | HPF | 0..127 | 0 | Noise high-pass; 0 bypasses |
| 1 | DRV | 0..127 | 0 | Noise drive |
| 1 | FDBK | 0..127 | 0 | Noise feedback |
| 2 | MODE | 1 / 2 / 3 | 1 | LFO contour or envelope curve |
| 2 | ATK | 0..127 | 0 | Envelope attack |
| 2 | WID | 0..127 | 0 | Noise stereo width |
| 2 | SRC | LFO / TRCK / AB / CD | LFO | Noise gate source and optional clean input pair |
| 2 | EXT | 0..127 | 0 | Track to selected input pair, before BAL |
