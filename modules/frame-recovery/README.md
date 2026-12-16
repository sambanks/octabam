# FRAME RECOVERY

This module stops a missed frame from playing as a full-scale burst.
It works alongside [FRAME GUARD](../frame-guard/README.md) in the
[frame-recovery test remix](../../remixes/test/frame-recovery/README.md).

Core A joins 512 incoming halfwords into 256 samples in place, and the two
banks it joins from alternate. When FRAME GUARD skips a frame, the ColdFire
does not refill the bank whose turn it is. That bank still holds the
samples its last join made two frames earlier, and joining them again
turns them into a full-scale burst of 16 samples.

After the CUE mix, the module sums the bank's 512 words and keeps the sum
for that bank. Before the next join from the same bank, it sums the words
again. If the sum is unchanged, the stock join runs one iteration into
scratch at X:$37f82 instead, so the bank's earlier samples play again. A
missed frame then sounds as one repeated 16-sample frame. A sum of 0 always
takes the stock join: a silent bank the ColdFire refilled sums to 0 too, and
skipping its join held a constant offset in MAIN.

The two sums cost about 2,000 DSP instructions on core A every frame. The
ColdFire interrupt and sequencer are unchanged.
