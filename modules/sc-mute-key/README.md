# SC MUTE KEY

With its setting on, a muted KEY track stops keying [SIDECHAIN_COMPRESSOR](../sidechain-compressor/README.md). Off, a muted key keeps ducking, as on stock: a mute cuts a track's level after its FX, and the side-chain taps the key before them.

Author: [sambanks](https://github.com/sambanks). ColdFire only, one linked DRAM unit (`scmutekey.s`). It needs SIDECHAIN_COMPRESSOR. Setting in BRAIN: `MUTE STOPS` (off by default, live).

## Using it

- BRAIN > SETTINGS > SC MUTE KEY > `MUTE STOPS`.
- On: muting the KEY track fades its key out (down 40 dB in about 25 ms), and the compressor releases. Unmuting brings it straight back.
- A track cut by another track's solo counts as muted. A soloed track keeps keying, even when muted (stock's rule for what is heard).
- A ghost kick (a key you duck from but do not hear) is the KEY track's level turned down, not a mute.

## How

A `jmp` detour at the frame builder's `jsr 0x40004bd4` (`0x4000d0e4`) replays the call. That call writes this frame's FX ids into the DSP voice records (`0x80000110 + ping·0x200 + 64·t`). Then, with the setting on, `smk_back` works out the silenced tracks from `0x80000008` (mute bits 8..15, solo bits 0..7): a track is silenced when it is not soloed and it is muted or any track is soloed, as stock's level-cut routine `0x40004db8` decides. For each COMPRESSOR slot (FX1 id `+55`, FX2 `+57`) whose KEY (`+38`, `+50`: 1..8) is silenced, it sets bit 7 of the KGN byte (`+39`, `+51`, `x:(r6+$d)` bit 15).

SIDECHAIN_COMPRESSOR's `scdet` indexes its KEY GAIN table with KGN `>> 3`. With bit 7 set, the index is 16..31, where the table holds zeros, and the applied gain glides to 0 through the KGN smoother (a 5 ms one-pole: -40 dB after about 23 ms). Its README's "A silenced key" is that side. The copy loop at `0x4000cb2a` rewrites each record every frame, so the bit holds for one frame. The LFO block (`0x4000cf40`) has already run, so an LFO on KGN cannot clear it.

`tools/verify/verify_sc_mute_key.py` runs the linked code against record fixtures; `tools/emu_sc_dsp3.py` in SIDECHAIN_COMPRESSOR's repository checks the DSP side.
