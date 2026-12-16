# FRAME RECOVERY

This bench module keeps a repeated bank of track audio from being unpacked
twice. It works alongside [FRAME GUARD](../frame-guard/README.md) in the
[frame-recovery test remix](../../remixes/test/frame-recovery/README.md).

Core A joins 512 incoming halfwords into 256 samples in place. If output
DMA has reached the current half by the end of the CUE mix, the module
copies the entire input bank to X:$33e00 and saves its address at X:$37f80.
An on-time mix clears the address.

If the next bank has the same address and all 512 words still match, the
stock join runs once into scratch at X:$37f82. The track samples stay intact.
A change in either half of the bank selects the full stock join.

Samples already sent to MAIN or CUE can still click. A short attack can
still be interrupted. The snapshot adds DSP work on a late frame, and a
repeated bank costs a comparison on the following frame. The ColdFire
interrupt and sequencer are unchanged.
