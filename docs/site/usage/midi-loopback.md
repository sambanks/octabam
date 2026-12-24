Route each MIDI track to external MIDI, the Octatrack's internal MIDI receiver,
or both. For example, an internal MIDI track can sequence audio-track CC
controls while another MIDI track drives external equipment. A MIDI track can
also play one audio track directly: set its CHAN to T1..T8.

## Operation

1. On a MIDI track, open NOTE SETUP with FUNC + SRC.
2. Choose A: CHAN, then press A to apply it and open ROUTING.
3. Turn A: DEST to EXT (default), INT, or BOTH. Changes apply immediately.
4. Press A, YES or NO to close. Track/page keys close the window first.

CHAN shows an I or B suffix for INT or BOTH. CHAN OFF still disables sequencer
output.

## Play an audio track (T1..T8)

Turn CHAN past 16 to T1..T8, then press A. The MIDI track's notes, arp and
chords now play that audio track, and nothing else:

- The audio track needs no MIDI channel and AUDIO NOTE IN can stay OFF.
- No note leaves the DIN or USB ports. Other tracks, whatever channel they
  listen on, and the auto channel never hear these notes.
- The audio track plays them as the chromatic keys do. CX OSC, WAVE and
  OCTA-303 tracks play every note in semitones. Any other machine gets notes
  outside 72..96 folded by octaves into that range, so no note triggers
  samples or mutes the way the STANDARD note map does.
- Only notes are sent. The MIDI track's CCs, pitch bend, pressure and
  bank/program changes go nowhere.

ROUTING shows the audio track in place of DEST. Choose a channel or OFF to go
back to normal routing. Receiver channel assignments and receive switches still apply.
DEST is saved per MIDI track in each native Part. Fresh Parts use EXT.

## Notes

MIDI Loopback needs STORE. With MIDI Scenes, scene CCs follow the same DEST:
each MIDI track's scene CCs, and the crossfader's, go where that track's
notes go, using the Part the scenes are mixing. The bridge that does this,
MIDI LOOPBACK SCENES, is added with them and has no controls.

Held notes are released at their original destination when routes change.
Avoid overlapping internal and external held notes on the same channel/pitch:
the stock receiver merges their held-note state, and the first release ends
the shared note. Independent sustain from each source is not supported. Internal delivery filters out MIDI-track receivers,
so it cannot retrigger a MIDI track through the internal path, even with
matching MIDI/auto-channel assignments. A no-listener internal note-on is
rejected before it can allocate held state without an audio recipient. External echo loops remain
possible when BOTH output returns through a cable or another device; use INT
for internal-only control.
Clock, transport, SysEx and project-wide program-change sync stay global.

Stock 1.40C cold project load resets the destination flags to zero (EXT) in
both working and saved Parts. The native flags field accepts only zero on stock,
whereas STORE allows 0–0x90; INT/BOTH occupy bits 2–3 and T1..T8 bits 4–7.
A T1..T8 track is stored as CHAN OFF, so stock loads it silent: it sends
nothing to external gear. Saving that bank on stock loses its INT/BOTH and
T1..T8 settings. Other bank files stay
unchanged until saved; keep a separate backup before returning to stock.


Sequenced routing follows each MIDI track's applied Part, independently of
an audio voice retaining another Part or a Part selected for editing. Matching
audio and MIDI track numbers do not imply shared playback state.
