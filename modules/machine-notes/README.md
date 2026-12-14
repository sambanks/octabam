# MACHINE NOTES

Platform module: plays a note on an OCTA-303, WAVE or CX OSC track from code, the way a MIDI note plays an
audio track, without MIDI. CHORDS FACTORY's trig mode and the audio arpeggiator use it to play a machine track
([#1363](https://github.com/sambanks/octabam/issues/1363)). A musician sees nothing of its own.

## Service

Register calls: d0-d1 / a0-a1 scratch, the rest kept. The `_c` entries are the same routines as C functions
(arguments on the stack, `int` each).

| entry | input | result |
| --- | --- | --- |
| `mn_kind` / `mn_kind_c(track)` | d0 track 0..7 | d0 = 1 OCTA-303, 2 CX OSC, 3 WAVE; 0 for any other machine, or a machine this remix does not carry |
| `mn_on` / `mn_on_c(track, semitones)` | d0 track, d1 semitones from raw 64 | d0 = 1: the voice starts at raw 64 + d1 on the next frame (on WAVE one note: CHRD locked to UNI); 0 and nothing written on a track `mn_kind` answers 0 |
| `mn_off` / `mn_off_c(track)` | d0 track | d0 = 1: the voice is released on the next frame; 0 as above |
| `mn_slot` / `mn_slot_c(track, slot)` | d0 track, d1 CHORDS FACTORY slot 0..15 | d0 = 1: a WAVE track's voices start on the slot's chord (a CHRD lock of 32 + slot, TUNE the Part's); 0 and nothing written on any other track |

Raw 64 is C3 on OCTA-303 and WAVE (TUNE) and PTCH 0 on CX OSC. The pitch is clamped to the machine's range:
TUNE C1..C5 (raw 40..88), PTCH -64..+63 (raw 0..127).

A track takes one command a frame. A second `mn_on` before the frame has taken the first replaces it, pitch
included. A chord on WAVE is therefore one start with a voicing, not four notes: `mn_slot` locks CHRD (the
block's byte 2, PLAYBACK's third slot) to the slot, which WAVE built beside CHORDS FACTORY plays.

## How

Stock's MIDI note-on for an audio track (`docs/firmware/MIDI.md`, Appendix B section 2) writes the track's
32-byte lock block at `0x46c7dfda + 32 * track` (byte k the page-1 slot k's lock: byte 0 the pitch, every
other byte -1, no lock), sets the
track's bit in the gate mask `0x46c7fb08` and puts command `0x1d` in `0x46c80354 + 4 * track`. Its note-off
puts `0x40` there and clears the bit. The frame path copies the block to the voice's locks
(`0x80001558 + 32 * track`) and starts or releases the voice. `mn_on` and `mn_off` make the same writes,
the command last, so a frame that falls between them starts nothing.

WAVE and CX OSC run the AMP envelope themselves and keep a note for its AMP HOLD, whatever the voice command
says (CX OSC ignores the `0x40` on purpose: `po_rel`). So `mn_off` also sets the track's bit in `mn_rel`, a
byte with bit t for track t. Built beside MACHINE NOTES (`HAVE_MN` in their `remix.inc`), WAVE's `wc_amp` and
CX OSC's `po_mono_env` test and clear it once a frame and start the AMP page's release, as when HOLD runs out.
`mn_on` clears the bit, so a release request never ends a note started after it. Without MACHINE NOTES the
branches are not assembled; WAVE's engine still holds the small `wcf_release` they call.

The machine is read from the Part the audio engine plays (`store_part_audio_context`, then `store_part_read`
of the machine byte `Part + 0x22 + track` and the signature `Part + 0x3c + 30 * track`). MACHINE NOTES is a
STORE Part client with those two windows to read and no byte to write.

No detour, no poke, no stock site: one DRAM unit (`notes.s`), and the two `HAVE_MN` branches above.

## Gate

`tools/verify/verify_machine_notes.py` (the test remix `machine-notes`), under the port, on a track of each
machine with no trig: `mn_kind` answers the machine and 0 on a FLEX track, `mn_on` on a FLEX track plays
nothing, `mn_on(0)` then `mn_on(+7)` sound a fifth apart (C3 then G3 on WAVE), `mn_off` releases the voice to
silence, and a pitch past the range starts the voice at the range's end.
