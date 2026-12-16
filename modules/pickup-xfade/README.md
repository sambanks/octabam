# `pickup-xfade` — PICKUP XFADE

Eliminates the loop-boundary and overdub clicks ("Clickup Machines") on
Pickup Machine tracks. Nothing on the panel changes: record and overdub Pickup
loops as usual with `REC1` and `REC2`, and the loop seam plays cleanly without
having to compromise loop start or end with fade-in/fade-out gaps.

`Kind.CF_PATCH`: one loader-owned DRAM unit and six Pickup-guarded detours in
`0x400068e4`, no settings, no panel changes, and zero effect on `STATIC`,
`FLEX`, `THRU`, or `NEIGHBOR` tracks.

## How to use it

Use Pickup Machines normally:

- **Initial take to Play (`REC1` then `REC2`, or fixed `RLEN` / `LEN`):**
  With the default `FIN = 0` and `FOUT = 0`, PICKUP XFADE captures the live
  post-roll continuation right after `END` and crossfades it across the first
  256 stereo frames (`5.8 ms` at 44.1 kHz) of the loop (`0 .. 255`) using a
  raised-cosine curve, so sample `END - 1` flows continuously into sample `0`.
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

PICKUP XFADE hooks six sites inside `0x400068e4`:

| site | stub | role |
|---|---|---|
| `0x400069b6` (6 B) | `pxf_arm_stub` | Reached only on Pickup (`machine == 4`) when `rec+2` transitions `1 -> 2`; latches `INAB`/`INCD`/`SRC3` routing, ring latency, and arms the 256-sample punch-in taper on overdubs with `FIN == 0`. |
| `0x40006f90` (6 B) | `pxf_clamp_stub` | Clamps `count` to `END - write_pos` when a Pickup initial take ending into Play straddles `END` mid-frame so the final `1..15` tail samples retain unity input gain. |
| `0x400070da` (6 B) | `pxf_odub_wrap_stub` | Reached only when a Pickup initial take wraps directly into Overdub; scales `buf[0 .. N - 1]` by the raised-cosine fade-in $\alpha_k$ right before `0x400072de` unpacks `buf` for overdub mixing. |
| `0x400078c4` (6 B) | `pxf_frame_stub` | Blends unpacked `0x8000644c` (`buf_0`) and mixed `0x800062cc` (`buf_0 + v`) by $\alpha_k$ over the first 256 samples of an overdub punch-in. |
| `0x40007918` (8 B) | `pxf_end_stub` | On initial-take stop (`FIN = FOUT = 0`), immediately crossfades the 64 post-roll `INAB`/`INCD` frames already sitting in SRAM `0x80005660` (ahead of `0x40007960`'s first playback pass) and schedules the remaining 192 frames; on overdub stop (`FOUT = 0`), decays the live input tail by $1 - \alpha_k$ without scaling existing buffer samples. |
| `0x40006b98` (6 B) | `pxf_idle_stub` | Fast-exits in two instructions when idle; while a post-roll is active, mixes 16 frames per interrupt into the recorder's 16-bit (`4` B/frame, `1,536` frames/page) or 24-bit (`6` B/frame, `1,024` frames/page) arena pages via `0x46c2e9c0` and `ARENA_BASE`. |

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

- **Idle overhead:** two instructions (`tst.b pxf_any_active ; beq.s`) per idle
  recorder call in `0x400068e4`; zero instructions on active `FLEX`/`STATIC`
  recordings.
- **Active crossfade window:** 16 stereo frames per interrupt for at most 16
  frames (`5.8 ms`) right after a Pickup take or overdub ends, using 32-bit
  fixed-point integer arithmetic and `672` bytes of `.rodata` lookup tables.
- **Minimum loop length:** loops shorter than 64 samples (`1.45 ms`) are left
  untouched; loops between 64 and 1,023 samples scale the crossfade window down
  to a power of two (`16..128` samples) at most one quarter of `END`.
- **Compatibility:** zero site overlap with `RECORDER LOOP FIX`, `PART SRAM`,
  `BUFFER SAVER`, `FREE LOOP`, `RLEN PLEN`, `MUTE_MODES`, and every module in
  `octabam`, `octabam-verbs`, and `octabam-bus`.
