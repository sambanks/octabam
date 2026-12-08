# `mute-modes` -- MUTE_MODES

PERSONALIZE > MUTE MODE chooses what a muted or soloed-out audio track does: OT (stock, an instant cut after the FX), OTFX (the dry sound cuts, FX tails ring out, the sequencer keeps running), OTFX-T (as OTFX, new trigs suppressed), DT-T (the sounding note plays out on its amp envelope, new trigs suppressed). Default OT.

In OTFX-T and DT-T a silenced track's trigs are ignored completely, parameter locks included: when one of its trigs sounds, its own no-restore and no-apply flags are set, so a DT-T tail keeps the pitch of the last step it played, and a trig right after an unmute plays its own locks. A THRU or PICKUP track gets OTFX's dry cut in those modes too, since neither stops by itself. A NEIGHBOR chain mutes from its last track, as on stock: that track's mute acts on the chain's source voice, and a mute on an earlier track of the chain is ignored.

Built from [Zac-Kyoti/octatrack-kyoti-fw](https://github.com/Zac-Kyoti/octatrack-kyoti-fw)
(submodule `upstream/`, pinned to `d72b49c`). `Kind.CF_PATCH`. Two linked units (`patch_softmute.s`, `patch_mutemode.s`; ROM caves or DRAM by the `PLACE` setting, default CAVE), seven `jmp` detours, three `TableGrow`s for the PERSONALIZE label, getter and setter arrays, and four pokes: the row count at `0x40068fb2` (15 to 16 on an MKI, 16 to 17 on an MKII) and the three ANDY restore widenings `pea 0x64` to `pea 0x70`. The tables are grown with `insert_at=2`: MUTE MODE is row 2, after PREVIEW WITHOUT FX, as in the author's standalone build; LED BRIGHTNESS stays the last row, shown on an MKII only.
`upstream/octabam-modules/mute-modes/README.md` is the full description.

## How it works

- `pre` (the frame builder, `0x40004dc6`) works out once a frame which tracks are silenced: the mute and solo bits, with the current Part's machine types for NEIGHBOR chains, less SIDE-CHAIN key tracks. It publishes that set for the trig hooks (`mt_trig`, `mt_rebind`, `dt_trig`, `fresh_bind`, `trigflag`, `lockflags`), so they all agree.
- `lockflags` (`0x4000c42c`, where the frame interrupt tests a sounding trig's flags) sets bit 6 (no restore) and bit 3 (no apply) for a track silenced in OTFX-T or DT-T, so stock leaves its locks out and frees the pending slot as usual. The sequencer prepares a step a whole step before it sounds, so the decision is taken here, when the trig sounds. It also sets bit 31, which PLOCKS P2 reads as no apply for its page-2 locks.
- SHADOW, the hold byte and the published sets live in `mm_softmute` itself, not in SRAM `0x80006924..0x80007873` (the stock timestretch task's work area).
- A track still muted when MUTE MODE leaves OT keeps OT's cut until it is unmuted.

## With SIDECHAIN_COMPRESSOR

A muted track that a COMPRESSOR uses as its KEY keeps feeding it, as on stock, and mutes with OT's cut in every mode (so its FX tails stop with it); a NEIGHBOR chain with a KEY anywhere in it mutes the same way. `patch_softmute.s` includes the unit's `remix.inc`, which carries `.set SC_KEY,1` only when SIDECHAIN_COMPRESSOR is in the remix, and `reference` names that variant (the author's KYOTI V1.8 bytes at `0x400d6d38`). `make check REMIX=kyoti-mute-sidechain` builds it.
