# NEIGHBOR RETURN

A NEIGHBOR chain plays out of its source track. With T1 a sample or THRU
track and T2 (and T3, T4) NEIGHBOR, the chain's processed sound comes out
of T1: T1's LEVEL, mute, solo, cue and crossfader (XVOL) govern the whole
chain. The NEIGHBOR tracks add only their effects and AMP; their own
LEVEL, mute and cue do nothing.

ColdFire only; nothing on the panel, nothing saved. Author: Slingdinger.

## How to use it

Build a chain as on stock: a source track, then one or more NEIGHBOR
tracks to its right on the same side (T1-T4 or T5-T8; a chain cannot
cross from T4 to T5, as on stock). Mix the chain on the source track.

- Mute or solo the source to mute or solo the chain.
- Cue the source to hear the chain on CUE.
- The crossfader's XVOL locks on the source apply to the chain.
- A NEIGHBOR track's LEVEL, mute and cue are ignored. Soloing a NEIGHBOR
  track silences everything else, the chain included.
- Two chains on one side work independently (T1→T2 and T3→T4).
- A chain that starts on T1 or T5 itself (a NEIGHBOR there plays silence
  on stock) is left as stock leaves it.

The chain still runs through every NEIGHBOR's effects in order, so it is
heard 64 samples (1.45 ms) per NEIGHBOR later than the source would be on
its own, as on stock. A level or mute change on the source reaches the
chain's sound with the same delay.

With MUTE MODES in a mode other than OT: muting the source cuts the chain
at once (OT's cut); muting the chain's last NEIGHBOR still silences the
chain softly, as MUTE MODES does for a chain.

## How it works

The frame builder `0x40004db8` writes, once a frame, one gain record per
track into the mixer page core 0 mixes MAIN and CUE from: cue send, MAIN,
XLV (the crossfader level) and split
([LEVEL_LAW.md](../../docs/firmware/LEVEL_LAW.md), "NEIGHBOR chains at the
mixer"). Stock's last loop zeroes MAIN on every track that feeds a
NEIGHBOR, so a chain is heard from its last track, under that track's
record.

One `jmp` detour at `0x40004e22` replaces that loop with `nr_route`
(`route.s`, 132 bytes in the DRAM runtime). For each chain it copies the
source's record (mute and solo already applied to its MAIN) onto the
chain's last track and zeroes the cue and MAIN of the source and of every
NEIGHBOR before the last. A NEIGHBOR's input is the previous track's
post-FX read-back, taken before these gains, so the chain's processing does
not change.

## Gate

`tools/verify/verify_neighbor_return.py` (`remixes/test/neighbor-return`):
T1 THRU on a noise input, T2 NEIGHBOR, the image and stock each booted
under the port with T1's and T2's LEVEL and mute changed in turn. With the
module, MAIN OUT follows T1 and ignores T2, at the loudness of stock's
chain; stock follows T2.
