# `void` — VOID

Uses FX2 id **0x0f** (its own row; **COMB FILTER** may stay on the menu when the
remix lists it). Code sits in harvested **PLATE REV** and **SPRING REV** words.
Parts saved with VOID on images that coupled VOID to COMB id `0x13` need VOID
re-selected or stamp defaults after an upgrade.

Grit: this track’s input blended with white noise (shape with COLR/HPF; WID
for stereo), amplitude-modulated by an audio-rate LFO or (SETUP **SRC=TRCK**)
a chosen track’s KEYBUS peak with **ATK** / **REL** smoothing. HPF/COLR/DRV/FDBK/AM
hit the **noise** only; dry is unfiltered. Always wet — no dry/wet MIX.

r7 `$40..$4f` stays reserved for a longer FEED delay later.

## Knobs

| page | slot | name | range | what it does |
|---|---|---|---|---|
| 1 | 0 | BAL | 0–127 | dry↔noise (**0 = exact dry**, 127 = pure noise) |
| 1 | 1 | RATE / REL | 0–127 | LFO rate (SRC=LFO) or release (SRC=TRCK) |
| 1 | 2 | COLR | 0–127 | noise low-pass ~30 Hz..16 kHz; 127 = open |
| 1 | 3 | HPF | 0–127 | noise high-pass before COLR; **0 = bypass** |
| 1 | 4 | DRV | 0–127 | soft-clip on **noise** only; 0 = bypass |
| 1 | 5 | FDBK | 0–127 | one-sample AC feedback on **noise** only |
| 2 | 6 | MODE | 1 / 2 / 3 | LFO wave or envelope curve |
| 2 | 7 | ATK | 0–127 | attack time when SRC=TRCK |
| 2 | 8 | WID | 0–127 | mono → stereo grit (2nd noise, same HPF/COLR/DRV) |
| 2 | 9 | SRC | LFO / TRCK | AM source (switch under WID) |
| 2 | 10 | KEY | SELF, T1..T8 | KEYBUS track when SRC=TRCK (stepped; default **SELF**) |

**SRC=TRCK:** noise opens from KEYBUS at `X:$37f60 + track`. **KEY=SELF**
uses this track's dry level. **T1..T8** pick an absolute track's KEYBUS level.
Quiet source level stops the noise (no LFO free-run). Every remix with VOID
needs **KEYBUS**. With **SIDECHAIN_COMPRESSOR**, add **SC KEYBUS BRIDGE**.

A muted track carrying VOID keeps the stock post-FX output cut in every MUTE
MODE, including OTFX. This cuts VOID's generated noise even when KEY is another
playing track. The playing track's FX ids come from the current frame record.

AM and DRV/FDBK hit **noise only**:
`wet = (1−BAL)·dry + BAL·noise''`. BAL=0 is always exact dry; BAL=127 =
AM’d noise. SETUP **WID**: 0 = mono; >0 = second white → same HPF/COLR/DRV
(no FDBK) → same AM; `L/R = mid ± (w/2)·side` (mono sum keeps mid/LFO).

Noise peaks around −6 dB at BAL=127. High FDBK + DRV screams (AC feedback).

SETUP: MODE · ATK · WID / SRC · KEY · .

On 30 Nov 2026, Ilia ran `VOID 87.RMX` (remix `void`, commit `df97c340`) on an
MKII via REMIX SWITCH: LFO and TRCK SRC, ATK/REL/MODE labels, KEYBUS KEY
lanes, and OTFX mute on a VOID track all behaved as intended.

On 1 Dec 2026, `VOID 90.RMX` (commit `65e23638`, FX2 id `0x0f`, **COMB FILTER**
still on the menu) on MKII: same checks plus COMB and VOID both selectable; all
good.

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
| 9 | SRC (0–1) | (blank) |
| 10 | KEY (0–8) | (blank) |
| 11 | (blank) | MIXF |

Saving on stock with DARK selected writes DARK's names into those slots; the
bytes are the same width. Keep a separate project copy, or re-select effects
and save, before going back to stock.