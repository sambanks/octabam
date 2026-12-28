# `lock-skip` — LOCK SKIP

Frees ColdFire time in every frame where a note starts. A trig handles
only the parameters it locks, and no longer walks all 32. Nothing on the
panel changes, and nothing you hear changes.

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

Both loops take 32 passes however few locks there are: about 900
instructions a trig, on the frame that already carries the voice's start.

`skip.s` goes from one set bit of the mask to the next, and passes over the
record four bytes at a time. It makes the same writes as stock's loops. A
trig with no locks, after a trig with none, takes about 30 instructions; a
trig with three locks, after one with three, takes about 320.

- `lskip_rest` (`0x4000c436`) is the restore, up to the point where stock's
  restore and apply join (`0x4000c59e`).
- `lskip_apply` (`0x4000c5a4`) is the apply. PLOCKS P2 joins stock here
  after its page-2 locks, so the two modules sit side by side.

PLOCKS P2 checks its own page-2 record the same way: a record of `0xff`
skips its apply loop.

## Limits

- The more parameters a trig locks, the less it saves. A trig that locks
  all 32 still costs less than stock.

<!-- no-screen: Skips stock lock loops on lock-less trigs without adding controls. -->
