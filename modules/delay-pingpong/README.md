# DELAY PINGPONG

Replaces stock DELAY (FX2 id 8) in place. Page-2 X becomes a 0..127 knob:

- 0 = stock OFF, 64 = stock ON; 1..63 blend each channel's repeats into the other.
- 65..127 keep the feedback fully crossed and slide the signal written into the delay to a
  mono sum on the right only (L fades out, R becomes (L+R)/2). The dry output is unchanged.
  The cross swaps that sum to the left on its way out, so repeats start on the left.
- A stored 1 is a 1/64 blend like any other value. A stock project saved with X ON stores 1,
  so it plays nearly straight until X is set to 64.
- A stock OS opening a project saved here clamps X 1..127 to ON.

Seams, all detours:

- 0x4000365c, stock's X test: X >= 64 takes stock's own swapped tap loop, X < 64 the
  straight one.
- 0x40003704, after the tap loop's state save: blends the read-back for X 1..63.
- 0x4000372e, the mix/feedback loop: for X > 64 the same arithmetic with the slide folded
  into three SEND gain ramps (SEND(1-s) on L, SEND(1-s/2) on R plus SEND·s/2 of L into R),
  each set up once a block.

Guards:

- Every hook reads the track's FX2 id first and leaves any track that is not DELAY (id 8)
  on stock's path; such a track's output is stock's, bit for bit.
- X is 0..127 from the knob, and the Part validator clamps a loaded page byte to its
  descriptor's count (128), so the X test's bit 6 is X >= 64. A byte past that (128..255,
  written directly) is not masked; every such value finishes bounded, with no sample at full
  scale and its peak close to that of X & 127.
- Tracks are independent: eight tracks at eight X values each play as they do alone.
- X 0 and 64 run stock's own arithmetic; the cost of every X range is held to the ceilings
  below.

Cost: extra ColdFire instructions per frame over stock, the whole delay routine, all eight
tracks in that state (`verify_delay_pingpong.py` holds each to this ceiling):

| Tracks | Extra per frame | Per track |
|---|---:|---:|
| not on DELAY | +128 | +16 |
| DELAY, X = 0 | +184 | +23 |
| DELAY, X = 1..63 | +1,800 | +225 |
| DELAY, X = 64 | +208 | +26 |
| DELAY, X = 65..127 | +1,352 | +169 |
