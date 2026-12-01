# `void` — VOID

Uses FX2 id **0x0f** (its own row; **COMB FILTER** may stay on the menu when the
remix lists it). Code sits in harvested **PLATE REV** and **SPRING REV** words.
Parts saved with VOID on images that coupled VOID to COMB id `0x13` need VOID
re-selected or stamp defaults after an upgrade.

Grit: this track or a physical input pair blended with white noise (shape with
COLR/HPF; WID for stereo). An audio-rate LFO, this track's level, or the AB/CD
input level gates the noise. **ATK** and **REL** smooth input envelopes.
HPF/COLR/DRV/FDBK/AM hit the **noise** only; dry is unfiltered.

r7 `$40..$4f` stays reserved for a longer FEED delay later.

## Knobs

| page | slot | name | range | what it does |
|---|---|---|---|---|
| 1 | 0 | BAL | 0–127 | clean audio↔noise (**0 = clean**, 127 = pure noise) |
| 1 | 1 | RATE / REL | 0–127 | LFO rate or input-envelope release |
| 1 | 2 | COLR | 0–127 | noise low-pass ~30 Hz..16 kHz; 127 = open |
| 1 | 3 | HPF | 0–127 | noise high-pass before COLR; **0 = bypass** |
| 1 | 4 | DRV | 0–127 | soft-clip on **noise** only; 0 = bypass |
| 1 | 5 | FDBK | 0–127 | one-sample AC feedback on **noise** only |
| 2 | 6 | MODE | 1 / 2 / 3 | LFO wave or envelope curve |
| 2 | 7 | ATK | 0–127 | attack time when SRC=TRCK, AB or CD |
| 2 | 8 | WID | 0–127 | mono → stereo grit (2nd noise, same HPF/COLR/DRV) |
| 2 | 9 | SRC | LFO / TRCK / AB / CD | AM source (switch under WID) |
| 2 | 10 | EXT | 0–127 | track to selected input pair before BAL; 0 = track, 127 = AB/CD |

**SRC=TRCK:** noise follows this track's audio level. **SRC=AB/CD:** noise
follows the selected physical input pair. **EXT** mixes that pair into BAL's
clean side, without a THRU track. Quiet source level stops the noise.

A muted track carrying VOID keeps the stock post-FX output cut in every MUTE
MODE, including OTFX. This cuts VOID's generated noise. The playing track's FX
ids come from the current frame record.

AM and DRV/FDBK hit **noise only**:
`wet = (1−BAL)·(track + EXT·(pair−track)) + BAL·noise''` for AB/CD.
BAL=0 is the selected clean source; BAL=127 is AM’d noise. SETUP **WID**:
0 = mono; >0 = second white → same HPF/COLR/DRV
(no FDBK) → same AM; `L/R = mid ± (w/2)·side` (mono sum keeps mid/LFO).

Noise peaks around −6 dB at BAL=127. High FDBK + DRV screams (AC feedback).

SETUP: MODE · ATK · WID / SRC · EXT · .

On 30 Nov 2026, Ilia ran `VOID 87.RMX` (remix `void`, commit `df97c340`) on an
MKII via REMIX SWITCH: LFO and TRCK SRC, ATK/REL/MODE labels, and OTFX
mute on a VOID track all behaved as intended. This image predates the AB/CD
input sources and EXT knob.

On 1 Dec 2026, `VOID 90.RMX` (commit `65e23638`, FX2 id `0x0f`, **COMB FILTER**
still on the menu) on MKII: same checks plus COMB and VOID both selectable; all
good.

On 1 Dec 2026, Ilia tested `OCTATRACK_OCTABAM85.bin` on an MKII and confirmed
that TRCK, AB/CD input, and EXT worked. This image was built from PR #1324's
`311edb97` tip plus the changes in this PR.

On 1 Dec 2026, Ilia tested `OCTATRACK_OCTABAM87.bin` (BUILD 87) on an MKII:
SRC LFO/TRCK/AB/CD, EXT, and the MODE setup label all worked.

On 1 Dec 2026, Ilia tested `OCTATRACK_OCTABAM12.bin` (BUILD 12, commit
`1ffa36dd`: isolate-EXT, BAL=0 noise bypass, octabam CORE carrier) on an MKII
and confirmed the loud AB/EXT BAL crossfade and dry BAL=0 path. Later tip
commits only change the test carrier and docs; they do not change VOID DSP.

## Storage and stock firmware

The page descriptor is cloned from **DARK REV** (`donor_desc=0x400d58b8`).
VOID uses FX2 id **0x0f**, not COMB's `0x13`. The page descriptor is still
cloned from **DARK REV**; Part bytes saved under the old VOID/COMB coupling
need VOID re-selected after upgrade.

If the same page bytes are loaded under DARK REV, they read as DARK's knobs:

| our slot | our name | stock DARK |
|---|---|---|
| 0 | BAL | TIME |
| 1 | RATE / REL | SHVG |
| 2 | COLR | SHVF |
| 3 | HPF | HP |
| 4 | DRV | LP |
| 5 | FDBK | MIX |
| 6 | MODE | PRE |
| 7 | ATK | BAL |
| 8 | WID | MONO |
| 9 | SRC (0–3) | (blank) |
| 10 | EXT (0–127) | (blank) |
| 11 | (blank) | MIXF |

Saving on stock with DARK selected writes DARK's names into those slots; the
bytes are the same width. Keep a separate project copy, or re-select effects
and save, before going back to stock.
