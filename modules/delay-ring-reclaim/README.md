# `delay-ring-reclaim` — DELAY RING RECLAIM

<!-- no-screen: Reclaims tracks 1-7's unused ColdFire delay rings and skips their transfers without adding panel controls or LCD pages. -->

Reclaims the 9.42 MiB (`9,879,296` bytes) of ColdFire SDRAM that stock OS 1.40C reserves for tracks 1–7's stock Echo Freeze `DELAY` rings (`0x47502c10..0x47e6eb10`, uncached `0x4f502c10..0x4fe6eb10`) for bus rigs that use stock `DELAY` on track 8 only. The FX2 chooser still offers `DELAY` on tracks 1–7, but it makes no echo there: don't add this module to a remix whose players use `DELAY` on those tracks. Nothing on the panel changes.

When `STEM REC` is in the remix, `STEM REC` places its 8 MiB zero-copy streaming ring inside the reclaimed span instead of reserving `1,366` pages (`8.0 MiB`) from the audio page arena — returning **+8.0 MiB (`+1,366` pages)** of Flex and recorder sample RAM while keeping track 8's stock 4-second Echo Freeze `DELAY` intact.

## What you hear

- **Tracks 1–7 (`0..6`):** unity dry pass through stock's own EMAC dry-gain ramp from frame 0 onward, bit for bit identical to any non-`DELAY` track. Even if an unstamped Part still holds `FX2 = DELAY` (`0x08`) on tracks 1–7, `drr_fx2_guard` forces the unity-dry non-`DELAY` gain path so dry audio is never muted and the reclaimed SDRAM is never read or written.
- **Track 8 (`7`, master / beat-repeat track):** full stock 4-second Echo Freeze `DELAY` (`0x47e6eb10..0x47fc7410`), plus `DELAY REST`'s automatic silence rest (`0` eDMA transfers once `SEND` is at `0` and echoes have stayed within `2,048` counts of zero for one `4.0` s lap).

## How it works

Stock's delay startup (`0x40002f44`) clears all eight `1,411,328`-byte delay rings (`705,664 × 16` bytes = `11,290,624` bytes at `0x4f502c10..0x4ffc7410`), and stock's per-frame routine (`0x400031a0`, [COLDFIRE_DELAY.md](../../docs/firmware/COLDFIRE_DELAY.md)) executes eDMA tap reads and eDMA ring writes across all eight rings on every frame — including the first `11,025` frames (`4.0` s) before `DELAY REST` can rest a silent ring.

`DELAY RING RECLAIM` (`Kind.CF_PATCH`) makes two boot pokes and five detours:

1. **Boot clear (`0x40002fb6`, `0x40002fbc`):** starts the uncached `movem.l` clear at track 7's ring (`0x4fe6eb10`) for `88,208 × 16` bytes (`1,411,328` bytes), leaving `0x4f502c10..0x4fe6eb10` untouched and removing `9.42 MiB` of uncached boot writes.
2. **Prologue track-0 tap read (`0x4000332a` -> `drr_first`):** jumps straight to `0x40003382` so track 0 never starts an eDMA tap read.
3. **FX2 id guard (`0x40003502` -> `drr_fx2_guard`):** forces tracks `0..6` onto `0x40003554` (`FX2 != 0x08` unity-dry gains) and lets track 7 test `FX2 == 0x08` normally.
4. **Tap wait and prefetch (`0x400035a8` -> `drr_wait_and_next`):** skips `0xfc04507e` `DONE` polling and prefetching on tracks `0..5` (critical on frame 0 when boot `0x40003068` left `0xfc04507e = 0`), prefetches track 7's taps on track 6 when track 7 is awake, and polls `0xfc04507e` on track 7 only when its taps were prefetched.
5. **Filter/mix seam and ring commit (`0x4000362a` -> `drr_seam`, `0x4000377a` -> `drr_write`):** runs only the 2-sample-per-pass EMAC dry ramp on tracks `0..6` (advancing `0x800000e8` and `0x80006180` so track 7 sees its exact scratch toggle and filter state record), runs stock `DELAY` with 1-lap silence rest on track 7, and starts `0xfc045080..0xfc0450b0` ring writes on active track 7 alone (`0x4000378a` on its first write after boot, `0x40003780` thereafter).

Exported runtime symbols: `drr_reclaimed_base` (`0x47502c10`), `drr_reclaimed_uncached` (`0x4f502c10`), `drr_reclaimed_bytes` (`9,879,296`) and `drr_state`.

## Limits

- **Track 8 only for stock `DELAY`.** Stock Echo Freeze `DELAY` (`0x08`) produces echoes on track 8 only; tracks 1–7 pass dry audio through the ColdFire delay stage and use the DSP bus (`DELAY SERVER` / `SEND`) or FX1 inserts for effects.
- **Conflicts with `DELAY REST` and `TAPE ECHO`.** `DELAY RING RECLAIM` replaces `DELAY REST` (including track 8's 1-lap silence rest), and `TAPE ECHO` writes per-track delay rings inside the reclaimed span.
