# GRANULAR

A four-grain ColdFire sample machine and FLEX source engine using the stock RAM
pool. With `MACHINES` in the remix, `GRANULAR` appears on the track machine list
and `SRC SETUP` (`'G','R',1`) and granulates any FLEX slot (`1..128`) or live
`R1`–`R8` track recorder buffer (`129..136`), while keeping the stock FLEX voice
lifecycle, AMP/FX chain, parameter locks, scenes, and LFOs. Unsigned FLEX tracks
also activate `GRANULAR` automatically whenever the assigned or sample-locked
FLEX slot's filename basename begins `GRAN` (case-insensitive); ordinary FLEX
samples on unsigned tracks use the stock renderer and page.

## Controls

### PLAYBACK (Page 1)

| Knob | Range | Mapping |
|---|---|---|
| PTCH | `-12` to `+12` st (`4..124`, `64` unity) | Stock FLEX pitch scale (`0.5x` to `2.0x`), smoothly interpolated across the full 16-bit modulation word |
| SCAN | `0..127` | Initial scan offset across the active window (`SLCE = ON` with slices selects slice `SCAN / 2`; `SCAN = 127` on a live `R1`–`R8` recording follows the write head) |
| SIZE | `0..127` | Grain duration, `64` to `8,192` output frames (`64 * (SIZE + 1)`, ~`1.45` to `185.76 ms` at `44.1 kHz`) |
| SPEED | `0..127` | Scan rate in Q8 (`SPEED * 4`): `0` frozen, `64` unity (`1.0x`), `127` ~`1.98x` |
| DENS | `0..127` | `1 + ((DENS * 4) >> 7)` overlapping grains (`1..4`); `hop = max(1, grain_frames / density)` |
| SCAT | `0..127` | Bipolar LCG start jitter around `scan_position`, up to `+- (window_frames * SCAT) / 1016` |

### SRC SETUP (Page 2 on signed `GRANULAR` tracks)

| Knob | Range | Mapping |
|---|---|---|
| LOOP | `OFF` / `AUTO` / `ON` / `PIPO` | `OFF`: one-shot carrier and one-pass scan; `AUTO`: sustaining carrier with one-pass scan saturation; `ON` (default): circular scan wrap across the window; `PIPO`: ping-pong scan bounce between window boundaries |
| SLCE | `OFF` / `ON` | `OFF`: full buffer (`0..sample_frames`); `ON`: confine scan, loops, and grain bounds to slice `SCAN / 2` (or `TRIM` when no slices exist) |
| SHMR | `0..127` | Probability per spawned grain of doubling grain rate (`+12` st octave shimmer) |
| REV | `OFF` / `ON` | Reverse grain playback within the active window |
| SREV | `OFF` / `ON` | Reverse scan direction |
| SPRD | `0..127` | Stereo spread: pans alternating grains across the stereo field (`0` centered, `127` full left/right width) without boosting past full scale |

On unsigned `FLEX` tracks activated via a `GRAN*` filename, `SRC SETUP` remains
stock `FLEX` (`LOOP, SLIC, LEN, RATE, TSTR, TSNS`): `LOOP` (`OFF`/`AUTO`/`ON`/`PIPO`)
still selects the scan loop mode while `SLIC..TSNS` keep their stock `FLEX` meanings.

## Architecture, windowing, and precision

- **Renderer fast path (`modules/granular/hooks.s`):** `gr_render` (`SymbolRef`
  at `0x400d6438`) inspects `gr_state[track].active` before building a C stack
  frame. Unlatched non-`START` calls jump straight to stock `0x40004008` in 15
  instructions (Call 1, `end < 16`) or 19 instructions (Call 2, `end == 16`
  without `NIBBLE[track] & 0x10`), with zero path scanning. Once `voice[0] == 0`
  and all four grains drain to `remaining == 0`, `gr_mix` clears `state->active = 0`
  so idle tracks return to the 15-instruction bypass until the next `START`.
- **Audio engine context and per-trig sample locks:** `gr_audio_context`
  resolves the track's playing `(bank, part)` from the audio engine's per-track
  latches (`0x8000182a + track`, `0x80001832 + track`), falling back to the
  applied engine context (`0x80001828`, `0x80001829`) while unlatched so UI Bank
  or Part browsing never misroutes playing audio. Every `START` resolves the
  step's slot from `voice + 8` (`0x100b14f0 + 0x448 * slot`) across all `136`
  pool records (`0..127` FLEX slots and `128..135` `R1`–`R8` recorder buffers),
  caching `GRAN*` basename scans in `gr_slot_cache[136]` keyed by pool generation.
- **Division-free dynamic Hann window (`gr_hann_table[1024]`, `gr_inv_weight[384]`):**
  Grains use a 1,024-entry raised-cosine Hann window (`0..128`), giving exact
  constant-sum partition of unity for 2 and 4 overlapping grains. Accumulation
  normalizes by `max(total_weight, 128)` via a reciprocal lookup table so a lone
  grain or draining tail preserves its full smooth Hann fade-in and fade-out,
  2–4 overlapping grains normalize without clipping, and `gr_mix` executes zero
  hardware divide instructions.
- **Full 24-bit interpolation and contiguous page-pair fetches:** Both 16-bit
  and 24-bit mono/stereo pool formats preserve full 24-bit signed precision
  through overflow-safe Q8 linear interpolation and Q5 single-multiply weighted
  accumulation.
  Within an arena page, `frame` and `frame + 1` are decoded from one cached
  pointer check; reverse grains pre-fetch aligned arena runs (`frame & ~255`) so
  backward traversal shares the same per-block page cache.
- **High-pitch and shimmer boundary clamping (`gr_grain_span`):** Forward,
  reverse, `+12` st, and octave-shimmer grains clamp start positions and scale
  duration when a window is shorter than `ceil(grain_frames * rate)` so grains
  never read past `win_end` or underflow `win_start`.
- **Live `R1`–`R8` recorder granulation:** On `slot >= 128`, `gr_sample_meta`
  reads the active recorder state (`0x80004f1c`), advances `voice + 100` during
  Pass-1 capture so the stock carrier stays open, falls back to the arena page
  tables (`0x80006914`/`0x80006918` + `ARENA_BASE`) when stock `0x4009499c`
  withholds unfinalized cross-track pages, and follows the live write head
  continuously whenever `SCAN == 127`.
- **Pool lifetime and invalidation:** Raw DRAM sample pointers exist only on
  `gr_mix`'s stack for one 16-sample block. Before every latched block,
  `gr_state_valid` checks `KILL_MASK`, `POOL_READY_FLAG`, playing `(bank, part)`,
  Part machine/signature/base slot, live machine byte, pool control record, and
  `voice + 0x90` stop increments, resetting `GrTrack` immediately on sample
  replacement, `CLEAR SLOT`, Part changes, `FLEX -> THRU -> FLEX`, or reload.

## Frame-profile envelope

Measured under `ot_emu --frame-profile` against the `63,840`-instruction
16-sample ColdFire frame budget (emulator instruction counts, not hardware bus
cycles):

| Fixture | Settled ISR insns/frame | Peak ISR insns | Budget % (mean / peak) | Late frames | Clipped MAIN L/R |
|---|---:|---:|---|---:|---|
| 8 ordinary FLEX tracks, long nested paths (stock `1.40C`) | 26,134 | 45,412 (step 1) | 40.9% / 71.1% | 0 | 0 / 0 |
| 8 ordinary FLEX tracks, long nested paths (`granular`) | 26,390 (`+32`/track) | 53,823 (step 1) | 41.4% / 84.3% | 0 | 0 / 0 |
| 1 `GRANULAR` track active -> sleeping after tail (`stop`) | 29,457 -> 19,680 | 30,233 | 46.1% -> 30.8% | 0 | 0 / 0 |
| 2 `GRANULAR` tracks, `TSTR = OFF` vs `TSTR = NORM` (`96` BPM) | 39,196 vs 39,196 | 40,483 vs 40,483 | 61.3% / 63.4% | 0 | 0 / 0 |
| 1 sustained 4-grain dense track (`one-dense`, 4 s stereo) | 30,962 | 31,477 | 48.5% / 49.3% | 0 | 0 / 0 |
| 2 sustained 4-grain dense tracks (`two-dense`, 4 s stereo) | 42,379 | 43,193 | 66.4% / 67.7% | 0 | 0 / 0 |
| 3 sustained 4-grain dense tracks (`three-dense`, 4 s stereo) | 53,797 | 55,042 | 84.3% / 86.2% | 0 | 0 / 0 |
| 4 3-grain reference clouds (`four-tracks`, `DENS 80`) | 53,176 | 55,689 | 83.0% / 87.2% | 0 | 0 / 0 |

Each sustained maximum-density stereo track (`PTCH 69, SCAN 0, SIZE 0, SPEED 127, DENS 127, SCAT 127`
over a 176,400-frame source) adds `~11,418` ISR instructions/frame (`17.9%` of
budget): two simultaneous maximum-density tracks (`66.4%` mean) or four moderate
3-grain clouds (`83.0%` mean) leave headroom for concurrent ColdFire modules and
UI tasks, three maximum-density tracks (`84.3%` mean, `86.2%` peak) run cleanly
on a minimal setup, and four simultaneous maximum-density tracks exceed the
16-sample frame budget.

## Verification

```bash
python3 modules/granular/generate.py --check
make bus REMIX=granular
python3 tools/verify/verify_granular.py granular
python3 tools/verify/verify_granular_port.py granular
python3 tools/verify/verify_cf_forms.py granular
REMIX=granular python3 tools/verify/verify_dram_boot.py
```

## Composition

The test remixes `granular`, `granular-octabam`, `granular-bus` and
`machines-coexistence` pair `MACHINES` and `GRANULAR` across stock,
standard-derivative, bus-derivative and multi-machine selections without
modifying `octabam` or `octabam-bus`. Beside
USB MIDI TRACKS, CX OSC, OCTA303, WAVE CF, SAWWW, DRUMMER, or ANALOG BD, HOOKS
chains the FLEX renderer (`0x400d6438`) and PLAYBACK page resolver
(`0x40031ece`), and GRANULAR skips any FLEX track signed by another machine in
the remix even if its slot sample name begins `GRAN`. GRANULAR conflicts with
SYNTH MACHINE and BLACKPYRAMIDS_303.
