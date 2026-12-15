# `varispeed` -- VARISPEED

STATIC and FLEX `TSTR` get a fifth position, VARI: the sample plays dry, tape-style, at
(project BPM × p) / (sample BPM × q), exact in integers, with an octave fold above 2×; RATE
still applies, and AUTO plays a sample whose ATTR TIMESTRETCH is VARI the same way. On a VARI
track `PTCH` becomes `QUAN` (the ratio p/q: 1/2 to 2/1). Entering VARI, `QUAN` starts at 1/1, or
at the `QUAN` the track had when it last left VARI. A VARI note held over a Part switch keeps its
speed until its own next trig. Nothing is emulated: the DSP is stock and SPRING REV stays.

Built from [Zac-Kyoti/octatrack-kyoti-fw](https://github.com/Zac-Kyoti/octatrack-kyoti-fw)
(submodule `upstream/`, pinned to `7f80ceb` on the fork
[sambanks/octatrack-kyoti-fw](https://github.com/sambanks/octatrack-kyoti-fw) until its frame-poll fix lands upstream). `Kind.CF_PATCH`:
- the linked unit `vari_cf` (`varispeed.s`; DRAM or a ROM cave by the `PLACE` setting,
  default DRAM). It is VARISPEED_EMUS's source with its switch at 0, read from
  `../varispeed-emus/` in the same checkout, so the two modules assemble one source, with
  QUAN's rotary switch (`tools/ui_switch.s`, shared with SIDECHAIN_COMPRESSOR) inlined;
- beside BLACKPYRAMIDS_303, the same unit with two routines more (`VEM_BP`): `vh_bptake` and
  `vh_bpback`, which BLKPYRAMD calls when it takes a track and gives it back, so a VARI track
  comes back on VARI with its `PTCH` and `QUAN`. It has its own reference. `PLACE=CAVE` is
  refused beside BLACKPYRAMIDS_303: the voice finds the routines in the platform runtime's link;
- 16 detours, four pokes and six symbol refs on the STATIC / FLEX descriptors;
- a STORE client (`vari_store`, `varispeed_store.s`; requires STORE): the PART menu's CLEAR is
  STORE's site (`0x4004a9d0`), so VARISPEED holds its per-track state on `partclear` and lets
  it go on the `partsaved` that ends the clear (stock Part Clear tail-jumps into Part Save).
  The standalone image keeps its own detour there.
- four bytes of every track in the Part window (claimed): THRU page 1 slots 2 and 5 (STATIC's
  and FLEX's PTCH while on VARI) and THRU's and NEIGHBOR's slot bytes (the `QUAN` each machine
  remembers off VARI). Stock never edits or shows them. An older build kept its PTCH in
  NEIGHBOR's `---` bytes; it is moved in the first time the track is seen.
- a machine's signature (NEIGHBOR page 1 bytes 0–2) is never written over. VARI keeps off a
  track signed by a machine the remix carries, read from HOOKS' `mc_all_sigs` through a weak
  symbol; a track signed by a machine the remix lacks plays as FLEX and can take VARI. With no
  table, any signature-shaped bytes keep VARI off.

`upstream/octabam-modules/varispeed/README.md` is the full description.
