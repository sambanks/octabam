# `lock-skip` — LOCK SKIP

Frees ColdFire time in every frame where a note starts. A trig with no
parameter locks, after a trig with none, no longer walks stock's lock
loops. Nothing on the panel changes, and nothing you hear changes.

`Kind.CF_PATCH`: two detours into the frame interrupt's trig path, no
setting.

## What you hear

Nothing different. A step with locks plays its locks, and the next step
puts the Part's values back, exactly as stock does.

## How it works

Every trig that starts a voice runs two loops in the frame interrupt
([STEP_LOCKS.md](../../docs/firmware/STEP_LOCKS.md) section 5):

1. The restore walks the 32 bits of the track's lock mask. For each lock
   the last trig applied, it puts the Part's value back into the live
   lane and the DSP's record.
2. The apply walks the 32 bytes of this trig's lock record. Each byte
   that is not `0xff` is a lock: it goes into the live lane and the DSP's
   record, and its bit into the mask.

A trig with no locks after a trig with none finds a zero mask and 32 bytes
of `0xff`. The loops then read 64 times and write nothing. That is about
650 instructions a trig, on the frame that already carries the voice's
start.

`skip.s` tests the mask, and the record four bytes at a time. When a loop
has nothing to do, it jumps past that loop. The registers are set to what
the loop would have left, so the code after it runs from stock's state.
When there is anything to do, stock's loop runs.

- `lskip_rest` (`0x4000c52e`) is the restore's second loop, bits 6 to 31.
  The first loop, bits 0 to 5, runs as stock's: its branch target
  `0x4000c4ac` would sit inside a detour on its head.
- `lskip_apply` (`0x4000c5a4`) is the apply loop. PLOCKS P2 joins stock
  here after its page-2 locks, so the two modules sit side by side.

PLOCKS P2 does the same for its own page-2 record: a record of `0xff`
skips its apply loop.

## Limits

- A trig with locks, or the trig after one, costs what stock costs.

<!-- no-screen: Skips stock lock loops on lock-less trigs without adding controls. -->
