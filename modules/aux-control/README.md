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

On a track with SEND on FX2 (T1-T7) the send is SEND's own page-1 knob, not the
pair: `ax_send_get` and `ax_send_set` choose, for the sends page, the CCs and
the CC feedback. A pair found beside a SEND adds to the knob, and the next edit
moves the sum into the knob and clears the pair.

## TAP and the SEND effect

SEND runs before the fader, on both cores. Each block, core A writes what TAP
takes off each track's sends to `Y:0x36092 + 3 x track` (DEL, REV): 1/4 less the
track's MAIN gain for POST, 0 for PRE. SEND scales its levels by 1/4 less that
word before its own ramp (`_sendtap` in `tools/build/build_bus.py`), so a mute
fades its send over a few blocks.

## CC map

The 37 CCs are `BUS_CCS` in `tools/remix/midi_cc.py`; the table is in
`remixes/octabam-bus/README.md`.
