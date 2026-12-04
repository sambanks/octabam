# DELAY PINGPONG

Replaces stock DELAY (FX2 id 8) in place. Page-2 X becomes a signed knob, −64..+63. The page
byte stores 0..63 as itself and −64..−1 as 64..127:

- 0 = stock OFF, 1 = stock ON, stored as stock stores them, so a project moves between this and a
  stock OS with X intact.
- 2..63 keep the feedback fully crossed and slide the signal written into the delay to a mono
  sum on the right only (L fades out, R becomes (L+R)/2), s = (X − 1)/62. The dry output is
  unchanged. The cross swaps that sum to the left on its way out, so repeats start on the left.
- −1..−64 blend each channel's repeats into the other: −1 barely, −32 mono, −64 the swapped
  mirror of −1. The curve gives most of the knob to the two ends: one smooth function, the
  left/right balance in dB as a straight line plus a tanh of the steps from mono, moving
  about 0.5 dB a step near −1 and −64 and about 6 dB a step beside −32. `x_curve.py` is its
  one definition: it writes the 64-entry table in `hook.s`, and the gate checks the table
  against it.
- [FUNC] + turn steps X through `x_curve.STOPS`: −64, −42, −36, −32, −28, −22, 0, 1, 16, 32,
  48, 63. PERSONALIZE's FUNC+encoder OFF leaves the plain turn.
- A stock OS opening a project saved here reads any X but 0 as ON.

Seams, all detours:

- 0x4000365c, stock's X test: stored 1..63 takes stock's own swapped tap loop, 0 and 64..127
  the straight one.
- 0x40003704, after the tap loop's state save: blends the read-back for stored 64..127 from
  the table.
- 0x4000372e, the mix/feedback loop: for stored 2..63 the same arithmetic with the slide folded
  into three SEND gain ramps (SEND(1-s) on L, SEND(1-s/2) on R plus SEND·s/2 of L into R),
  each set up once a block.

X's descriptor slot carries three of the module's own words: a formatter that prints the
stored byte signed, a widget that hands stock's knob widget the value shifted by 64 (so the
knob's arc runs −64 at the left to 63 at the right) with a formatter for that shifted value,
and a turn handler that runs stock's generic one on the signed value and stores it back.
Every other slot keeps stock DELAY's words.

Guards:

- Every hook reads the track's FX2 id first and leaves any track that is not DELAY (id 8)
  on stock's path; such a track's output is stock's, bit for bit.
- X is 0..127 from the knob, and the Part validator clamps a loaded page byte to its
  descriptor's count (128). A byte past that (128..255, written directly) is masked by the
  blend and slide hooks but not by the X test; every such value finishes bounded, with no
  sample at full scale and its peak close to that of X & 127.
- Tracks are independent: eight tracks at eight X values each play as they do alone.
- X 0 and 1 run stock's own arithmetic; the cost of every X range is held to the ceilings
  below.

Cost: extra ColdFire instructions per frame over stock, the whole delay routine, all eight
tracks in that state (`verify_delay_pingpong.py` holds each to this ceiling):

| Tracks | Extra per frame | Per track |
|---|---:|---:|
| not on DELAY | +128 | +16 |
| DELAY, X = 0 | +224 | +28 |
| DELAY, X = 1 | +240 | +30 |
| DELAY, X = 2..63 | +1,408 | +176 |
| DELAY, X = −1..−64 | +1,864 | +233 |
