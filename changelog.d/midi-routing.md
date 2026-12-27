- **MIDI LOOPBACK is now MIDI ROUTING** (`modules/midi-routing`, in octabam and octabam-verbs). It is octabam's own copy of radiohagen's MIDI Loopback, credited, with its MIT notice, and renamed because it now routes a MIDI track to the ports, inside the Octatrack or straight to one audio track. Its MIDI Scenes bridge is octabam's own copy too, as MIDI ROUTING SCENES, added by itself when MIDI SCENES is in the remix, so octabam no longer builds anything from radiohagen's MIDI Loopback. The menus are the same, and projects that used MIDI LOOPBACK load with their DEST and T1..T8 settings unchanged. Gates: `verify_midi_routing*`.

- MIDI ROUTING and LOCKS can share a remix again: MIDI ROUTING's T1..T8 note
  hook sat where LOCKS' MIDI map hooks incoming notes. With LOCKS selected,
  other notes now pass through LOCKS' map as before.
