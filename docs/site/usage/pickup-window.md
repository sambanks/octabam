PICKUP WINDOW adds two live, non-destructive loop-window controls directly on
the Pickup machine's Playback (`SRC`) page without touching the recorded audio
buffer.

![Pickup SRC page showing DIV and SHFT.](../../img/pickup-window/src.png)

## Controls

| encoder | name | range | what it does |
|---|---|---|---|
| **C** | **DIV** | `1/1` .. `1/128` (18 steps) | Divides the active playback window to a musical or granular fraction of the recorded loop (`1/1, 3/4, 2/3, 5/8, 1/2, 3/8, 1/3, 1/4, 3/16, 1/5, 1/6, 1/8, 1/12, 1/16, 1/32, 1/64, 1/128`). Both index `0` and `1` map to `1/1` so existing saved projects (`LEN = 1`) open at full loop. |
| **FUNC + C** | **DIV (snap)** | `1/1` .. `1/128` (even steps) | Snaps cleanly across even power-of-2 divisions (`1/1 ↔ 1/2 ↔ 1/4 ↔ 1/8 ↔ 1/16 ↔ 1/32 ↔ 1/64 ↔ 1/128`). |
| **D** | **SHFT** | `0..127` | Slides the active window smoothly across `[0, END - win_len]` when `DIV > 1/1`. Supports P-Locks, Scenes / crossfader, and LFO modulation. |

## Behavior & limits

- **Non-destructive:** returning `DIV` to `1/1` immediately restores full
  `[0, END)` playback; the underlying recorder buffer is never altered.
- **Overdub-safe:** windowing automatically bypasses while overdubbing
  (`voice+2 != 0`) so overdub writes stay aligned with the full recorded loop.
- **Pairs well with `MASTERLESS PICKUP` and `PICKUP XFADE`:** completely
  independent of both modules (zero shared detours or RAM).
