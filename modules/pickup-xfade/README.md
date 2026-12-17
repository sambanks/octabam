# `pickup-xfade` — PICKUP XFADE

<!-- no-screen: PICKUP XFADE adds no menus, pages, or popups; it crossfades Pickup Machine recorder buffers transparently. -->

Eliminates the loop-boundary and overdub clicks ("Clickup Machines") on
Pickup Machine tracks. Nothing on the panel changes: record and overdub Pickup
loops as usual with `REC1` and `REC2`, and the loop seam plays cleanly without
having to compromise loop start or end with fade-in/fade-out gaps.

`Kind.CF_PATCH`: one loader-owned DRAM unit and six detours in `0x400068e4`, no
settings, no panel changes, and zero effect on `STATIC`, `FLEX`, `THRU`, or
`NEIGHBOR` tracks.

## How to use it

Use Pickup Machines normally:

- **Initial take to Play (`REC1` then `REC2`, or fixed `RLEN` / `LEN`):**
  With the default `FIN = 0` and `FOUT = 0`, PICKUP XFADE captures the live
  post-roll continuation right after `END` and crossfades it across the first
  256 stereo frames (`5.8 ms` at 44.1 kHz) of the loop (`0 .. 255`, or
  `END - 1 .. END - 256` on reverse buffer traversal) using a raised-cosine
  curve, so sample `END - 1` flows continuously into sample `0`.
- **Initial take straight into Overdub (`REC1` then `REC1`):**
  Existing buffer samples at the start of the loop fade in smoothly over 256
  frames underneath the continuing live input instead of snapping to full
  volume at sample `0`.
- **Overdub punch-in and punch-out (`REC1` / `REC2` while looping):**
  With `FIN = 0` and `FOUT = 0`, overdubs taper in over 256 frames and decay
  out over 256 frames using complementary raised-cosine weights
  ($\alpha_k + (1 - \alpha_k) = 1$), leaving existing loop audio at exact unity
  gain across any number of passes.
- **Manual `FIN` / `FOUT`:**
  If you set `FIN` or `FOUT` above `0` in `RECORDING SETUP`, stock's fade times
  remain in charge and PICKUP XFADE only smooths any residual step jump left
  across `END - 1 -> 0`.

## How it works

Stock OS 1.40C Pickup Machines click at the loop point for four separate
reasons inside the per-track recorder routine `0x400068e4`:

1. **No crossfade across `END -> 0`.** `FIN` and `FOUT` default to `0`
   (`0x400d3c74 + 0x96`), and even when raised they only fade inside the take
   rather than crossfading post-roll audio across `END -> 0`. At 1:1 pitch
   (`0x4000823e`), the voice renderer copies `END - 1` directly into `0`.
2. **Mid-frame `END` zero-hole (`0x40006f90`).** When an initial take's `END`
   is not a multiple of 16 samples (for example `82,687` samples at 128 BPM),
   `0x40006f90` skips the `write_pos + count <= END` clamp on Pickup tracks,
   clears the source mask `fp@(12)` mid-call at `0x400070c8`, and zeroes the
   final `1..15` samples `buf[END - m .. END - 1]` before `END`.
3. **Keep-gain clobber (`0x40007050` / `0x400070a0`).** When `write_pos` wraps
   `END -> 0`, stock overwrites `fp@(64) = 0xe0000000` (unity keep gain),
   bypassing `0x40007486`'s S-curve keep-gain ramp so `buf[0]` jumps on at
   full amplitude when wrapping into overdub.
4. **Zero-sample overdub punches (`0x400073d4` / `0x400073fa`).** With
   `FIN = 0` and `FOUT = 0`, overdub punch-in and punch-out step the input
   gain between `0` and `1` in a single sample.

PICKUP XFADE resolves each track's playing audio bank and Part from the audio
engine's per-track latches (`0x8000182a` / `0x80001832`, falling back to the
applied engine context `0x80001828` / `0x80001829` while unlatched) rather than
the edited UI Part (`0x100b14cf`), and hooks six sites inside `0x400068e4`:

| site | stub | role |
|---|---|---|
| `0x400069cc` (6 B) | `pxf_arm_stub` | Reached on every recording start (`rec+2: 1 -> 2`), leaving the master-Pickup write at `0x400069b6` untouched; cancels any pending crossfade on non-Pickup starts, or latches `INAB`/`INCD`/`SRC3` routing, playing bank/Part, buffer invariants, and the 256-sample punch-in taper on Pickup overdubs with `FIN == 0`. |
| `0x40006f90` (6 B) | `pxf_clamp_stub` | Clamps `count` to `END - write_pos` when a Pickup initial take ending into Play straddles `END` mid-frame so the final `1..15` tail samples retain unity input gain. |
| `0x400070da` (6 B) | `pxf_odub_wrap_stub` | Reached only when a Pickup initial take wraps directly into Overdub; scales `buf[0 .. N - 1]` (or `buf[END - 1 .. END - N]` on reverse traversal) by the raised-cosine fade-in $\alpha_k$ right before `0x400072de` unpacks `buf` for overdub mixing. |
| `0x400078c4` (6 B) | `pxf_frame_stub` | Blends unpacked `0x8000644c` (`buf_0`) and mixed `0x800062cc` (`buf_0 + v`) by $\alpha_k$ over the first 256 samples of an overdub punch-in, aborting cleanly if the playing Part, machine assignment, or buffer geometry changes. |
| `0x40007918` (8 B) | `pxf_end_stub` | On initial-take stop (`FIN = FOUT = 0`), immediately crossfades the 64 post-roll `INAB`/`INCD` frames already sitting in SRAM `0x80005660` (or snapshots `head[0..15]` when `SRC3` is active) and schedules the remaining frames; on overdub stop (`FOUT = 0`), decays the live input tail by $1 - \alpha_k$ without scaling existing buffer samples. |
| `0x40006b98` (6 B) | `pxf_idle_stub` | Fast-exits in two instructions when idle; while a post-roll is active, verifies latched Part/machine/buffer invariants and mixes 16 frames per interrupt into the recorder's 16-bit (`4` B/frame, `1,536` frames/page) or 24-bit (`6` B/frame, `1,024` frames/page) arena pages via `0x46c2e9c0` and `ARENA_BASE`, aborting cleanly if an arena page is freed mid-tail. |

When an initial take completes (or when `FIN`/`FOUT > 0` leaves a residual step
from stock's keep-gain clobber), `pxf_seam_guard` evaluates the symmetric
quadratic boundary jump across `END - 1 -> 0`:

$$\Delta = \frac{15\,(x[0] - x[-1]) - 10\,(x[1] - x[-2]) + 3\,(x[2] - x[-3])}{8}$$

against a deadzone of four times the local third-difference peak plus 16 LSB.
Smooth periodic loops and completed live post-roll crossfades sit inside the
deadzone (`0` samples touched); any residual step or slope jump above the
deadzone is cancelled across `±64` / `±16` samples by symmetric $C^2$ Hermite
quintic kernels, making the operation strictly idempotent ($P(P(x)) = P(x)$).

## Cost and limits

ColdFire instruction counts per call (instruction counts, not chip cycles; a
16-sample `362.8 µs` frame at 44.1 kHz has a `63,840`-instruction nominal frame
budget):

| path | 16-bit | 24-bit | share of 16-sample frame |
|---|---|---|---|
| Idle recorder call (`pxf_idle_stub`, inactive) | `+2` | `+2` | `< 0.01%` |
| Active recorder pack tail (`pxf_frame_stub`, no punch-in) | `+3` | `+3` | `< 0.01%` |
| Active 16-sample overdub punch-in (`pxf_on_punch_in_frame`, 16 frames) | `1,706` | `1,849` | `2.7%` / `2.9%` |
| Active 16-sample post-roll stream (`pxf_on_idle`, 12–16 frames) | `2,888` | `3,369` | `4.5%` / `5.3%` |
| Initial-take stop pre-draining 64 `INPUT_RING` frames (`pxf_on_stop`, once) | `11,183` | `13,104` | `17.5%` / `20.5%` |
| Initial-take -> overdub 256-sample wrap (`pxf_on_odub_wrap`, once) | `6,404` | `24,066` | `10.0%` / `37.7%` |
| $C^2$ seam guard (`pxf_seam_guard`, inside deadzone / active `±64` samples) | `1,421` / `12,694` | `1,421` / `12,694` | `2.2%` / `19.9%` |

- **Frame interrupt headroom:** steady-state median frame-interrupt load is
  `36.1%–36.4%` (stock `36.1%`), peaking at `60.9%–62.3%` on the single take-close
  or overdub-wrap frame with zero late frames.
- **Memory:** `14,286` bytes in DRAM (`1,472` bytes `.data` for per-track state,
  `676` bytes `.rodata` lookup tables, `0` bytes `.bss`, no DSP words, no CS1
  bytes); deepest stack frame is about `480` bytes.
- **Minimum loop length:** loops shorter than 64 samples (`1.45 ms`) are left
  untouched; loops between 64 and 1,023 samples scale the crossfade window down
  to a power of two (`16..128` samples) at most one quarter of `END`.
- **Compatibility:** zero site overlap with `RECORDER LOOP FIX`, `PART SRAM`,
  `BUFFER SAVER`, `FREE LOOP`, `RLEN PLEN`, `MUTE_MODES`, the master-Pickup
  sites (`0x400069b6` / `0x40006bc2`), and every module in `octabam`,
  `octabam-verbs`, and `octabam-bus`.
