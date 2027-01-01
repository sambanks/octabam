Play any FLEX sample or live `R1`–`R8` recording buffer as a 24-bit cloud of up to four overlapping Hann-windowed grains.

## Access

There are two ways to use GRANULAR:

1. **As a track machine (`GRANULAR` on the machine list or `SRC SETUP`):** Double-press `[SRC]` (or press `[FUNC] + [SRC]`), choose **GRANULAR**, press `[RIGHT]` to pick any mono or stereo 16- or 24-bit FLEX sample slot (`1..128`) or `R1`–`R8` recording buffer, and press `[YES]`. Choosing the **GRANULAR** machine enables both **GRANULAR** `PLAYBACK` controls and the six **GRANULAR** `SRC SETUP` controls (`LOOP`, `SLCE`, `SHMR`, `REV`, `SREV`, `SPRD`).
2. **By `GRAN` sample name on a standard `FLEX` track:** Name a sample so its file name begins `GRAN` (for example `GRAN-PAD.wav`) and assign or sample-lock it on an ordinary `FLEX` track. Steps resolving to a `GRAN` slot play through GRANULAR, while ordinary FLEX slots on the same track play through stock FLEX.

GRANULAR is included in the `granular`, `granular-octabam` (replacing OCTA-303, WAVE and CX OSC), and `granular-bus` (replacing OCTA-303, WAVE and CX OSC) presets; the standard `octabam` and `octabam-bus` presets are unchanged. It can share an image with DRUMMER, OCTA-303, WAVE, SAWWW, ANALOG BD, CX OSC and USB MIDI TRACKS, but not with SYNTH MACHINE or BLACKPYRAMIDS 303. A track set to another machine stays that machine, even with a `GRAN` sample.

## Operation

![GRANULAR PLAYBACK on a FLEX track assigned GRAN_PAD.WAV: PTCH, SCAN, SIZE, SPEED, DENS, SCAT.](../../img/granular/source.png)

### PLAYBACK (Page 1)

| Knob | Range | What it does |
|---|---|---|
| PTCH | -12 to +12 st (raw 4..124, 64 unity) | Smoothly interpolated FLEX pitch scale (`0.5x` to `2.0x` grain playback rate) |
| SCAN | 0..127 | Initial scan position (`SLCE = ON` with slices selects slice `SCAN / 2`; `127` on a live `R1`–`R8` recording follows the write head) |
| SIZE | 0..127 | Grain length, 64 to 8,192 samples (about 1.45 to 185.76 ms at 44.1 kHz) |
| SPEED | 0..127 | Scan rate across the window; 0 frozen, 64 unity (1.0x), 127 about 1.98x |
| DENS | 0..127 | One to four overlapping grains (`hop = grain length / density`) |
| SCAT | 0..127 | Random start offset around the scan head, up to one eighth of the active window either side |

### SRC SETUP (Page 2 on `GRANULAR` machine tracks)

| Knob | Range | What it does |
|---|---|---|
| LOOP | `OFF`, `AUTO`, `ON`, `PIPO` | `OFF`: one-shot pass; `AUTO`: sustaining carrier with one-pass scan saturation; `ON` (default): continuous circular scan wrap; `PIPO`: continuous ping-pong scan bounce |
| SLCE | `OFF`, `ON` | `OFF`: granulate the full buffer; `ON`: confine scan, loops, and scatter strictly inside slice `SCAN / 2` (or `TRIM` if the slot has no slices) |
| SHMR | 0..127 | Octave shimmer probability: shifts newly spawned grains up `+12` semitones (`0` off, `127` every grain `+12` st) |
| REV | `OFF`, `ON` | Play each grain backward |
| SREV | `OFF`, `ON` | Move the scan head backward from the end of the window toward the start |
| SPRD | 0..127 | Stereo grain spread: pans alternating grains left and right (`0` centered, `127` wide stereo image) |

Selecting **GRANULAR** from the machine list initializes raw defaults `PTCH 64, SCAN 0, SIZE 48, SPEED 64, DENS 80, SCAT 0` and `LOOP ON, SLCE OFF, SHMR 0, REV OFF, SREV OFF, SPRD 0`. On an unsigned `FLEX` track activated by a `GRAN` file name, `SRC SETUP` stays stock `FLEX`: `LOOP` (`OFF`/`AUTO`/`ON`/`PIPO`) still sets the scan loop mode while `SLIC` through `TSNS` retain their stock `FLEX` roles and stock timestretch is bypassed automatically.

### Live `R1`–`R8` recording buffers and slice clouds

- **Live recorder granulation:** Assign a **GRANULAR** machine track to `R1`–`R8` (`RECORDING1`–`RECORDING8`). GRANULAR can granulate a recording buffer while another track or input is actively recording into it. Set `SCAN` to `127` while a recorder is capturing to keep the grain cloud locked right behind the moving recording head for real-time granular effects without retriggering; lower `SCAN` below `127` to freeze or scrub earlier parts of the buffer.
- **Slice-locked grain clouds (`SLCE = ON`):** Enable `SLCE` on a sliced loop to isolate granulation to a single slice (`SCAN 0` = slice 1, `SCAN 2` = slice 2, `SCAN 4` = slice 3, and so on). Parameter-locking `SCAN` across sequencer steps turns each drum hit or vocal syllable into its own looping, scattered, or shimmering grain cloud without bleeding into adjacent slices.
- **Sample locks, parameter locks, scenes, and LFOs:** Every trigger resolves its source slot from that step's sample lock. Scenes and LFOs modulate `PTCH` at full 16-bit fractional resolution for smooth pitch glides without stepping; `SIZE`, `SPEED`, `DENS`, and `SRC SETUP` parameters update continuously at each audio block, while `PTCH`, `SCAT`, `SHMR`, `REV`, and `SPRD` latch onto each newly spawned grain.

### Raised-cosine Hann windowing and 24-bit precision

- **Hann envelope:** Each grain is shaped by a raised-cosine Hann window. At single-grain density (`DENS < 32`) or during a post-stop release tail, the full smooth Hann fade-in and fade-out are preserved; at two to four overlapping grains, dynamic reciprocal normalization maintains constant unity loudness without clipping.
- **Boundary safety:** High-pitch (`+12` st), octave-shimmer (`SHMR`), and reverse (`REV`) grains automatically clamp their start range and scale down duration on short windows so grains never wrap or click at sample or slice boundaries.
- **24-bit fidelity:** Mono and stereo 16- and 24-bit pool samples preserve full 24-bit resolution through linear interpolation and grain mixing across up to `16,777,215` frames (about 6 minutes 20 seconds at 44.1 kHz).

## Limits and track count

- **Knobs:** GRANULAR keeps its own knobs: a track switched from GRANULAR to FLEX and back finds GRANULAR's `PLAYBACK` and `SRC SETUP` values as you left them, and FLEX's too. The track remembers the last added machine it left.
- **Machine limit:** A Part holds two added machines at most, GRANULAR and the synth machines on the list together. A third, chosen or pasted, shows `MACHINE LIMIT` and the track stays FLEX; a project loaded with more plays the extra tracks as FLEX.
- **Simultaneous tracks:** Unlatched ordinary FLEX tracks and idle GRANULAR tracks whose tails have drained add virtually no processor load. Up to **two** simultaneous maximum-density (`DENS 127`, four-grain, short-grain, scattered) stereo GRANULAR tracks run with comfortable headroom alongside front-panel editing and other features, and **four** moderate three-grain clouds (`DENS 80`) run together cleanly. A **third** maximum-density track approaches the processor ceiling on a minimal setup, and **four** simultaneous maximum-density tracks exceed the audio frame budget.
- **Pool scope and state changes:** Clearing or replacing a sample slot, switching Parts, changing a track's machine, or reloading a project during a grain tail silences and resets the track cleanly. CF-streamed `STATIC` slots are not used.
