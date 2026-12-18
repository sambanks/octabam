# AUX CONTROL

Per-Part bus controls for BUS2: the delay and reverb engine values, the 16
per-track sends, the tap select, scene locks and the crossfader weights,
with CC control on the BUS channel.

## Storage

- The BUS channel (OFF, 1-16, AUTO) is one setting per project, in
  `auxbus.work` and `auxbus.strd`.
- Each bank and Part holds 32 value bytes and 384 lock bytes (16 scenes x
  2 boxes x 12 slots; `ff` = no lock). Sends are stored inverted.
  Value byte 24 selects PRE per bus; byte 25 enables the mixer tap.
- Each Part keeps a second copy as of its last Part Save. Part Reload
  restores it.
- Kits carry a Part's 32 value bytes and 384 lock bytes.

## Send levels in scene locks

The first two delay-box lock bytes of scenes 1-8 have no engine control.
Each holds one track's inverted DEL and REV send pair (`ff` = off in older
Parts). Scene copy, paste, clear and undo skip the leading word of a scene's
24 lock bytes (`ax_move`), so these bytes stay in place. A change to scene
handling has to keep them.

## CC map

The 37 CCs are `BUS_CCS` in `tools/remix/midi_cc.py`; the table is in
`remixes/octabam-bus2/README.md`.
