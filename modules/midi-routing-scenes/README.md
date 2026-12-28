# MIDI Routing / MIDI Scenes bridge

<!-- no-screen: The bridge sends MIDI Scenes' messages through MIDI Routing and adds no controls or screens. -->

Part of [MIDI Routing](../midi-routing/README.md): the build adds it by itself
whenever MIDI ROUTING and MIDI SCENES are in one remix, and nobody selects it.
It is a module of its own only because it stands in for USB's detour at the
shared MIDI sender, which a module cannot claim for some remixes and not others.

Keeps a T1..T8 track's scene CCs inside: they reach the track's audio track
by MIDI Routing's rules and never leave the DIN/USB ports. Every other track's
scene CCs, and every other DIN/USB sender, are unchanged.

## Composition

The build adds this bridge to any selection that carries MIDI ROUTING and
MIDI SCENES (`Module.joins`). Without it the ledger refuses the pair: MIDI
Scenes replaces stock's CC loop with its own sender, so a T1..T8 track's scene
CCs would bypass MIDI Routing and go out DIN/USB on its stand-in channel. It requires USB, whose
sender at `0x40010bc8` it stands in for (`Override`).

## How it works

`lb_scenes_send` replaces USB's detour at the shared MIDI sender. A
three-byte control change whose caller lies in MIDI Scenes' CC loop
(`scn_ccnote`..`scn_clear`) goes through MIDI Routing's `lb_packet` with the
track's applied route; every other call continues to USB's
`usbmidi_send_shim`. The crossfader's CCs leave through stock's control
emitter, which reads the Part's CHAN and so sends nothing for a target track.
