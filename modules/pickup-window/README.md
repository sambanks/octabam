# PICKUP WINDOW

Adds two live non-destructive loop-window controls directly on the Pickup machine's Playback (`SRC`) page:

- **Encoder C (`DIV`):** 18 musical + granular loop-window divisions (`1/1, 3/4, 2/3, 5/8, 1/2, 3/8, 1/3, 1/4, 3/16, 1/5, 1/6, 1/8, 1/12, 1/16, 1/32, 1/64, 1/128`). Both indices `0` and `1` map to `1/1` so existing saved projects (`LEN = 1`) open at full loop. Hold **`[FUNC]` + turn `DIV`** to snap cleanly across even power-of-2 divisions (`1/1 ↔ 1/2 ↔ 1/4 ↔ 1/8 ↔ 1/16 ↔ 1/32 ↔ 1/64 ↔ 1/128`).
- **Encoder D (`SHFT`):** `0..127` slides the active window smoothly across the recorded buffer when `DIV > 1` (P-Lock, Scene/crossfader, and LFO compatible).

Automatically bypasses windowing while overdubbing (`voice+2 != 0`) so overdub writes stay aligned with the full recorded buffer, and cleanly restores `[0, END)` when returning to `DIV = 1/1`.
