# GRANULAR

A ColdFire source renderer for FLEX samples. Assigning or sample-locking a FLEX
pool sample whose filename basename begins `GRAN` (case-insensitive) activates a
four-grain cloud renderer while keeping the stock FLEX voice lifecycle, AMP/FX
chain, parameter locks, scenes, and LFOs. When the active Part's base FLEX slot
on a track begins `GRAN`, the PLAYBACK page is relabeled `PTCH`, `SCAN`, `SIZE`,
`SPEED`, `DENS`, and `SCAT`. Ordinary FLEX samples use the stock renderer and
page.

## Architecture and fast path

- **Renderer fast path (`modules/granular/hooks.s`):** `gr_render` (`SymbolRef`
  at `0x400d6438`) inspects `gr_state[track].active` before building a C stack
  frame. Unlatched non-`START` calls jump directly to stock `0x40004008` in 15
  instructions (Call 1, `end < 16`) or 19 instructions (Call 2, `end == 16`
  without `NIBBLE[track] & 0x10`), with zero path scanning.
- **Per-trig sample-lock resolution (`voice + 8`):** In the stock frame packer
  (`0x4000d3fc..0x4000d55e`), Call 1 (`end < 16`) renders the pre-trig portion
  of the frame before `0x4000f450` runs at `0x4000d49c`. `0x4000f450` resolves
  any step sample lock (`STEP_LOCKS.md`), populates `voice + 8`
  (`0x800049d8 + 0xa8 * track + 8` -> `0x100b14f0 + 0x448 * slot`), `voice + 20`
  (`machine = 1`), and `voice + 21` (`slot`), and leaves `NIBBLE[track] & 0x10`
  set through Call 2 (`end == 16`). `gr_render_track` classifies and binds
  grains from `voice + 8` on `START`, handling `ordinary -> GRAN`,
  `GRAN -> ordinary` (clearing `gr_state[track]` so stock FLEX renders the
  locked step cleanly), `GRAN A -> GRAN B`, and unlocked steps returning to the
  Part's base slot.
- **Generation-keyed basename cache (`gr_slot_cache[128]`):** `START` caches
  `GRAN*` classification per FLEX slot `0..127` keyed by `pool_record[5]` when
  `gen == pub_gen != 0`. Cold classification locates the NUL terminator with a
  32-bit word scan, walks backward to `'/'` or `'\\'`, and tests the 4-byte
  `GRAN` prefix case-insensitively (`1,031` instructions cold, `135` cached in
  Unicorn).
- **UI PLAYBACK page (`gr_page`):** `gr_resolve_page` reads the Part's base
  FLEX slot with `part` bounded to the four Parts per bank (`0..3`, rejecting
  `part >= 4`).
- **Idle sleep after tail:** While `state->active` is latched, grains spawn
  only while `voice[0] != 0`. Once `voice[0] == 0` and all four grains reach
  `remaining == 0`, `gr_mix` clears `state->active = 0` so subsequent frames
  return to the 15-instruction unlatched fast path until the next `START`.
- **Pool lifetime and invalidation:** Raw pool data pointers are never cached
  across `gr_render` calls; `gr_mix` keeps a stack-local 4-slot page window
  only for the current 16-sample block via `0x4009499c`. Before rendering any
  latched track, `gr_state_valid` verifies `KILL_MASK`, `POOL_READY_FLAG`
  (`0x46105408`), `BANK_POINTER`, `PART_INDEX` (`< 4`), `ENG_BANK_PART`
  (`0x80001828`), Part machine and base slot, live frame machine byte
  (`0x80000eb4`), pool control record (`busy == 0`, `frames`, `flags`, `gen`,
  `pub_gen`), non-empty settings path, `voice + 20`, `voice + 8`, and external
  `voice + 0x90` stop increments (`state->voice_gen` is resynced immediately
  after `stock()` so internal carrier loop wraps remain valid while external
  `0x40006820` voice stops invalidate stale tails). Any mismatch zeroes the
  256-byte `GrTrack` before pool reads can occur—covering sample replacement,
  `CLEAR SLOT`, project reload, Part switches, and `FLEX -> THRU -> FLEX`
  transitions mid-tail.

## Controls, windowing, and precision

| Control | Mapping |
|---|---|
| PTCH | Stock FLEX pitch: five raw units per semitone, raw 64 neutral, raw 4/124 one octave down/up (`0.5x` to `2.0x`, Q16 rate table) |
| SCAN | Initial scan position at the next trigger (`0` to `sample_frames - grain_source_span`) |
| SIZE | `64` to `8,192` output frames (`64 + ((size * size * 8128) >> 14)`), ~`1.45` to `185.76 ms` at `44.1 kHz` |
| SPEED | Forward scan increment in Q8 (`raw * 4`), `0` frozen, `64` unity (`1.0x`), `127` ~`1.98x` |
| DENS | `1 + ((raw * 3) >> 7)` overlapping grains (`1..4`); `hop = max(16, grain_frames / density)` |
| SCAT | Bipolar LCG offset around `scan_position`, up to `+- (sample_frames * raw) / 1024` (one eighth of sample length) |

- **Single-grain triangle fade floor (`GRAIN_WEIGHT_ONE = 128`):** Each grain
  computes a symmetric triangle weight `w` in `1..128`. Accumulated output
  divides by `denom = max(total_weight, 128)` rather than `total_weight`, so a
  lone active grain (`DENS < 43` or a draining tail) preserves its full smooth
  triangle fade-in and fade-out instead of dividing out its own window into a
  rectangular gate, while 2–4 overlapping grains (`total_weight > 128`) still
  normalize smoothly without clipping.
- **High-pitch `END` clamping (`gr_grain_span`):** At `pitch > 65536` (up to
  `2.0x` at `+12` st), a grain consumes `ceil(grain_frames * pitch / 65536)`
  source frames. Both `SCAN` initialization and `gr_spawn_grain` clamp grain
  starts against `sample_frames - max(grain_frames, source_need)` so `+12` st
  grains near `END` play their full envelope cleanly without wrap clicks or
  out-of-bounds reads, and `gr_read_channel` only interpolates `frame + 1` when
  `frame + 1 < sample_frames`. If the entire loaded sample is shorter than
  `source_need`, the spawned grain scales `effective_frames = (sample_frames << 16) / pitch`
  (down to `>= 1` frame) so it still terminates before `END`.
- **Formats and bounds:** Mono and stereo 16-bit and 24-bit pool records are
  supported across pool-page boundaries; 24-bit pool samples shift to signed
  16-bit prior to Q8 linear interpolation. Samples longer than `16,777,215`
  frames (`0xffffff`, ~6 min 20 s at 44.1 kHz) are clamped to that window so Q8
  positions never overflow 32 bits. Recorder buffers (`slot >= 128`) and STATIC
  slots are excluded.

## FLEX setup and sample attribute interactions

- **`TSTR` and `RATE` mode:** Stock `0x40007960` checks `parameters[28]`
  (`TSTR`) on every call. `gr_render_track` temporarily zeroes `parameters[28]`
  around `stock()` and restores it afterward, eliminating unused stock
  timestretch CPU work when a slot or Part leaves `TSTR` on `AUTO`/`NORM`/`BEAT`.
  `SPEED` reads raw playback byte 6 directly regardless of `RATE` (`PTCH`/`TSTR`).
- **`SPEED < 64` with `LOOP = OFF`:** Because `SPEED` shares byte 6 (`RATE`),
  `0x4000f450` initializes `voice + 36 = -1` and parks the carrier at
  `trim_end` whenever raw byte 6 `< 64`. `gr_begin` re-seats `voice + 64/68/72`
  to `trim_start` (`*(voice + 40)`) and `voice + 36 = 0x4000` so frozen or slow
  scans play their full carrier pass when `LOOP = OFF`.
- **`LOOP` (`SRC SETUP` A):** Controls the stock carrier voice's lifetime. With
  `LOOP = OFF`, carrier completion stops new grain spawns and lets active grains
  drain to idle sleep; with `LOOP = ON`/`PIPO`, the carrier loops so clouds
  sustain while `scan_position` itself saturates monotonically at
  `sample_frames << 8`.
- **`SLIC` (`SRC SETUP` B), `LEN` (`SRC SETUP` C), and `TRIM`:** `0x4000f450`
  computes the stock carrier's `trim_start`/`trim_end` before `gr_render` runs,
  whereas grains address the full untrimmed pool buffer (`0..pool_record[4]`).
  Keep `SLIC = OFF` and `LEN = OFF` (or `LOOP = ON`) so `SCAN`/`SIZE` bytes do
  not shorten one-shot carrier gating.
- **Sample attribute `GAIN`:** Applied in the DSP mixer path from
  `settings + 0x10e` (`0x4000c6be`) for the trig's resolved FLEX slot, including
  sample-locked trigs.

## Frame-profile envelope

Measured under `ot_emu --frame-profile` against the `63,840`-instruction
16-sample ColdFire frame budget (emulator instruction counts, not hardware bus
cycles):

| Fixture | Settled ISR insns/frame | Peak ISR insns | Budget % (mean / peak) | Late frames | Clipped MAIN L/R |
|---|---:|---:|---|---:|---|
| 8 ordinary FLEX tracks, long nested paths (stock `1.40C`) | 26,191 | 45,500 (step 1) | 41.0% / 71.3% | 0 | 0 / 0 |
| 8 ordinary FLEX tracks, long nested paths (`granular`) | 26,447 (`+32`/track) | 51,892 (step 1) | 41.4% / 81.3% | 0 | 0 / 0 |
| 1 `GRANULAR` track active -> sleeping after tail (`stop`) | 27,431 -> 19,680 | 28,237 | 43.0% -> 30.8% | 0 | 0 / 0 |
| 2 `GRANULAR` tracks, `TSTR = OFF` vs `TSTR = NORM` (`96` BPM) | 35,181 vs 35,181 | 35,610 vs 35,610 | 55.1% / 55.8% | 0 | 0 / 0 |
| 1 sustained 4-grain dense track (`one-dense`, 4 s stereo) | 33,833 | 34,210 | 53.0% / 53.6% | 0 | 0 / 0 |
| 2 sustained 4-grain dense tracks (`two-dense`, 4 s stereo) | 48,121 | 48,742 | 75.4% / 76.4% | 0 | 0 / 0 |
| 3 sustained 4-grain dense tracks (`three-dense`, 4 s stereo) | 62,410 | 63,385 | 97.7% / 99.3% | 0 | 0 / 0 |
| 4 sustained 4-grain dense tracks (`four-dense`, overload probe) | 76,696 | 77,916 | 120.1% / 122.1% | 3,998 | overruns budget |
| 4 3-grain reference clouds (`four-tracks`, `DENS 80`) | 50,664 | 52,917 | 79.0% / 82.9% | 0 | 0 / 0 |

Each sustained maximum-density stereo track (`PTCH 69, SCAN 0, SIZE 0, SPEED 127, DENS 127, SCAT 127`
over a 176,400-frame source that stays active throughout the 4,000-frame run)
adds `~14,288` ISR instructions/frame (`22.4%` of budget): two simultaneous
maximum-density tracks (`75.4%` mean) or four moderate 3-grain clouds (`79.0%`
mean) leave comfortable headroom for concurrent ColdFire modules and UI tasks,
three maximum-density tracks (`97.7%` mean, `99.3%` peak) sit right at the
standalone ceiling, and four maximum-density tracks (`120.1%`) exceed the frame
budget.

## Verification

```bash
python3 modules/granular/generate.py --check
make bus REMIX=granular
python3 tools/verify/verify_granular.py granular
python3 tools/verify/verify_granular_port.py granular
python3 tools/verify/verify_cf_forms.py granular
REMIX=granular python3 tools/verify/verify_dram_boot.py
```

- `tools/verify/verify_granular.py` tests the linked ColdFire assembly under
  Unicorn: page cloning, `part < 4` bounds, assembly fast-path instruction
  counts (`15`/`19` unlatched, `135` cached `START`), per-trig sample-lock
  transitions (`ordinary -> GRAN -> ordinary -> GRAN A -> GRAN B`), idle sleep
  and wake, mid-tail invalidation (in-place sample replacement, project reload
  teardown, Part switch, `FLEX -> THRU -> FLEX`), `+12` st clamping near `END`
  (including short samples), single-grain triangle fade vs 4-grain normalization,
  `TSTR` neutralization, mono/stereo 16/24-bit pool boundaries, and the
  `16,777,215`-frame overflow guard.
- `tools/verify/verify_granular_port.py` generates a fresh project through the
  firmware, stages private synthetic WAVs, and verifies real FLEX pool loading,
  both DSP cores, MAIN L/R pitch/residuals, 8-track ordinary FLEX long-path
  overhead against stock `1.40C`, single-track multi-step sample locks, MIDI
  Stop sleep and MIDI Start wake, mid-tail invalidation (`thru-tail`,
  `part-tail`, `slot-clear-tail`, `reload-tail`), `+12` st near `END`,
  `density-one` envelope continuity, `TSTR = OFF` vs `TSTR = NORM` bit-identity
  and ISR parity, sustained dense profiles, and demand-loaded FX/bus sends.

## Composition

The optional test remixes `granular`, `granular-octabam`, `granular-bus`, and
`machines-coexistence` exercise standalone, standard-derivative, bus-derivative,
and multi-machine coexistence builds without modifying `octabam` or
`octabam-bus`. Alone, GRANULAR keeps its standalone `hooks.s` bytes; beside
USB MIDI TRACKS, CX OSC, OCTA303, WAVE CF, SAWWW, DRUMMER, or ANALOG BD, HOOKS
chains the FLEX renderer (`0x400d6438`) and PLAYBACK page resolver
(`0x40031ece`), and GRANULAR skips any FLEX track signed by a machine present in
the remix even if its slot sample name begins `GRAN`. GRANULAR conflicts with
SYNTH MACHINE and BLACKPYRAMIDS_303.
