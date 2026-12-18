Play a FLEX sample as a cloud of up to four overlapping grains.

## Access

Name a stereo or mono 16- or 24-bit sample so its file name begins `GRAN` (for example `GRAN-PAD.wav`), load it into a FLEX slot, and assign or sample-lock that slot on a FLEX track. When the Part's assigned FLEX slot begins `GRAN`, the track's PLAYBACK page displays **GRANULAR** (`PTCH`, `SCAN`, `SIZE`, `SPEED`, `DENS`, `SCAT`). Other FLEX samples keep the stock FLEX playback engine and page.

GRANULAR is available in the `granular`, `granular-octabam` (replacing OCTA-303, WAVE and CX OSC), and `granular-bus` (replacing OCTA-303 and CX OSC) presets; the standard `octabam` and `octabam-bus` presets are unchanged. Because it uses the FLEX source renderer and PLAYBACK page hooks, it does not share a build with SYNTH MACHINE, OCTA-303, WAVE, SAWWW, BLACKPYRAMIDS 303, ANALOG BD, CX OSC or USB MIDI TRACKS.

## Operation

![GRANULAR PLAYBACK on a FLEX track assigned GRAN_PAD.WAV: PTCH, SCAN, SIZE, SPEED, DENS, SCAT.](../../img/granular/source.png)

| Knob | Range | What it does |
|---|---|---|
| PTCH | -12 to +12 st (raw 4..124, 64 unity) | Stock FLEX pitch scale; one octave is half or double the grain playback rate |
| SCAN | 0..127 | Initial scan position across the sample at the next trigger |
| SIZE | 0..127 | Grain length, 64 to 8,192 samples (about 1.45 to 185.76 ms at 44.1 kHz) |
| SPEED | 0..127 | Forward scan rate; 0 frozen, 64 unity (1.0x), 127 about 1.98x |
| DENS | 0..127 | One to four overlapping grains (hop = grain length / density) |
| SCAT | 0..127 | Random start offset around the scan head, up to one eighth of the sample length either side |

Each trigger starts a grain stream from the resolved sample slot. Grains keep spawning while the FLEX voice remains active; grains already in flight finish their triangle envelope after the voice stops (tail bounded by 8,192 samples), and once the last grain fades out the track goes idle until the next trigger.

An existing FLEX Part keeps its stored parameter bytes when a `GRAN` sample is assigned; renaming or loading a sample does not overwrite saved knob values. A balanced starting cloud is raw `PTCH 64, SCAN 0, SIZE 48, SPEED 64, DENS 80, SCAT 0`.

### Sample locks, parameter locks, scenes, and LFOs

- **Sample locks:** Every trigger resolves both engine activation and the grain source from that step's resolved FLEX slot. On a single FLEX track, sample-locking a `GRAN` slot on an ordinary track plays that step through GRANULAR, sample-locking an ordinary slot on a `GRAN` track plays that step through stock FLEX, and locking a different `GRAN` slot switches cleanly to the new grain source on that step before returning to the Part's base slot on unlocked steps. The PLAYBACK page labels follow the Part's base slot.
- **Parameter modulation:** Parameter locks, scenes, and LFOs drive all six controls through the FLEX playback page. `SCAN` is read when a trigger starts; `SIZE`, `SPEED`, and `DENS` update continuously at each audio block; `PTCH` and `SCAT` apply to newly spawned grains without retuning grains already sounding.

### Grain envelope and high-pitch end clamping

- **Triangle window and low-density fades:** Every grain is shaped by a symmetric triangle window. At minimum `DENS` (a single active grain), the full triangle fade-in and fade-out are preserved so grain starts and tails ramp smoothly without boundary clicks, producing a rhythmic pulse on sustained tones. Raising `DENS` overlaps two to four grains and normalizes their combined weight so dense clouds stay smooth without clipping.
- **Pitching up near the end of a sample:** At `+12` semitones (`2.0x` grain rate), each grain reads twice its output duration in source frames. GRANULAR automatically pulls back the maximum start position (including `SCAN 127` and positive `SCAT` offsets) by `ceil(SIZE * pitch_ratio)` so pitched-up grains near the end of a file play their full window and stop cleanly at the final frame without wrap clicks. If an entire file is shorter than a pitched grain's source span, the grain duration scales down to fit the file.

## FLEX setup and sample attributes

- **TSTR and RATE mode:** Stock timestretch is bypassed automatically while GRANULAR renders, so leaving `TSTR` on `AUTO` or `NORM` adds no unused timestretch load. `SPEED` always sets forward scan rate (`0..1.98x`) regardless of whether `RATE` is set to `PTCH` or `TSTR`.
- **LOOP (`SRC SETUP` A):** Governs how long the underlying FLEX carrier voice keeps spawning grains. With `LOOP` set to `OFF`, spawning stops after one carrier pass and the track sleeps after the remaining grain tail drains. With `LOOP` set to `ON` or `PIPO`, the carrier stays open so frozen (`SPEED 0`) or slow clouds sustain indefinitely until `[STOP]` or AMP release; the `SCAN` head itself always moves forward and saturates at the end of the file rather than wrapping.
- **SLIC (`SRC SETUP` B) and LEN (`SRC SETUP` C):** Grains address the full sample in RAM rather than slice markers, while `SCAN` and `SIZE` occupy the stock `STRT` and `LEN` parameter slots. Keep `SLIC` set to `OFF` and `LEN` set to `OFF` (or set `LOOP` to `ON`) so stock slice or length gating does not cut short one-shot (`LOOP OFF`) carrier duration.
- **Audio Editor TRIM:** Grain coordinates span the entire loaded pool buffer from frame `0` to the end of the loaded file, ignoring `TRIM` start and end markers for grain positions. When `LOOP` is `OFF`, `TRIM` still sets the stock carrier's one-shot gate length.
- **Sample attribute GAIN:** Per-slot attribute `GAIN` applies normally in the track's mixer and effect chain, including on sample-locked steps.

## Limits and track count

- **Simultaneous tracks:** Unlatched ordinary FLEX tracks and idle GRANULAR tracks whose tails have finished take virtually no extra processor time. Up to **two** simultaneous maximum-density (`DENS 127`, four-grain, short-grain, scattered) stereo GRANULAR tracks run with comfortable headroom alongside front-panel editing and other active features, and **four** moderate three-grain clouds (`DENS 80`) run comfortably together. A **third** maximum-density track reaches near the processor ceiling on a minimal setup with little margin for heavy concurrent features, and **four** simultaneous maximum-density tracks overload the audio frame budget.
- **Pool scope and precision:** Up to four grains per track read directly from the loaded FLEX RAM pool; live recorder buffers and CF-streamed STATIC slots are not used. Mono and stereo 16- and 24-bit pool formats are supported, with linear interpolation in signed 16-bit precision across the first `16,777,215` frames (about 6 minutes 20 seconds at 44.1 kHz).
- **Slot and Part changes:** Clearing or replacing a sample slot, changing Parts, switching a track away from FLEX (for example `FLEX` to `THRU` and back), or reloading a project during a grain tail silences and resets the track cleanly without reading freed pool memory or resuming an old voice.
