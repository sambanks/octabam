TREMOLO pulses the track's level, and turns into an auto-pan as WID goes up.
The SHP parameter on the setup page chooses the waveform: SINE, TRI, SQR (a
chop), or RND (a new random level every half cycle). SYNC chooses whether it
runs free, restarts on the track's trigs, or follows the sequencer.

## Access

Select a track, press FX1 or FX2, and choose TREMOLO. It keeps no buffer, so
it runs in either slot, on any track.

![FX1 SETUP with TREMOLO: SHP and SYNC.](../../img/tremolo/setup.png)

*FX1 SETUP with TREMOLO: SHP and SYNC.*

## Operation

- DEP sets how far the level dips at the bottom of each cycle: about 3 dB at
  64, 8.5 dB at the default 96, and silence at 127. DEP 0 passes the track
  through untouched.
- WID shifts the right channel's cycle ahead by up to half a cycle: 0 is a
  mono tremolo, 64 a stereo swirl, and 127 a full auto-pan, where one side is
  loud while the other is quiet. The gain law keeps the total power constant,
  so a centred sound pans without its level dipping in the middle. A stereo
  track stays stereo: each side pulses in turn, and nothing crosses from one
  side to the other.
- SKEW tilts the cycle. At 0 the fall and rise are even; toward -64 the level
  drops fast and swells back slowly, and toward +63 it decays slowly and
  snaps back up. On TRI the two ends are rising and falling sawtooths, and on
  SQR SKEW sets the duty.
- SLEW rounds the shape's corners. Every jump in level, including SQR's edges
  and the knob moves, is spread over at least 2 ms, so the effect does not
  click.
- SPH sets where a cycle starts. 0 is the top of the wave (full level), and
  the bottom sits at SPH equal to SKEW's raw value: 64 when SKEW is at 0.
- SYNC (setup page) decides how the cycle relates to the sequencer:
    - FREE runs at SPD in Hz.
    - TRIG runs at SPD in Hz and restarts at SPH on each of the track's trigs,
      trigless trigs included.
    - CLK locks the cycle to the sequencer's position from PLAY, with SPD
      choosing a division from 4 bars to 1/32. SPH shifts it against the beat:
      at 64 the trough lands on the beat.
    - CTRG runs at a division, as CLK does, and restarts at SPH on each trig,
      as TRIG does, so every note gets the same rhythmic shape from its own
      start, however it falls against the beat.
- On RND, each trig in TRIG or CTRG also draws a fresh level, so each note
  starts on its own.
- Holding FUNCTION while turning a knob jumps between useful settings, one
  per click, instead of sweeping to the ends: SPD steps through octaves from
  0.125 to 16 Hz, or through each division in CLK and CTRG; DEP through dips
  of 1, 3, 6, 12, and 24 dB and silence; WID in 45-degree steps; SKEW and SPH
  in eighths; and SLEW in quarters. Each list also includes both ends of the
  knob.

## Parameters

![TREMOLO main page: SPD, DEP, SLEW, WID, SKEW, SPH.](../../img/tremolo/main.png)

*TREMOLO main page: SPD, DEP, SLEW, WID, SKEW, SPH.*

| Knob | Range | Default | What it does |
|---|---|---|---|
| SPD | 0–127 | 80 (2.7 Hz) | Rate, 0.125 Hz to 16 Hz (FREE, TRIG); 14 divisions, 4 bars to 1/32 (CLK, CTRG) |
| DEP | 0–127 | 96 (8.5 dB) | How far the level dips, from none to silence |
| SLEW | 0–127 | 0 | Rounds the shape, up to a quarter-cycle smoothing |
| WID | 0–127 | 0 | Right channel's lead, up to half a cycle: tremolo, swirl, auto-pan |
| SKEW | -64–+63 | 0 | The fall's share of the cycle; SQR's duty |
| SPH | 0–127 | 0 | Start phase, in 128ths of a cycle |
| SHP (setup) | SINE / TRI / SQR / RND | SINE | The shape |
| SYNC (setup) | FREE / TRIG / CLK / CTRG | FREE | How the cycle follows the sequencer |
