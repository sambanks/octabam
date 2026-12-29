Route each MIDI track to external MIDI, the Octatrack's internal MIDI receiver,
or both. For example, an internal MIDI track can sequence audio-track CC
controls while another MIDI track drives external equipment. A MIDI track can
also play one audio track directly: set its CHAN to T1..T8.

MIDI Routing was called MIDI LOOPBACK before. Projects made with it load
unchanged, with every DEST and T1..T8 setting kept.

## Operation

1. On a MIDI track, open NOTE SETUP with FUNC + SRC.
2. Choose A: CHAN, then press A to apply it and open ROUTING.
3. Turn A: DEST to EXT (default), INT, or BOTH. Changes apply immediately.
4. Press A, YES or NO to close. Track/page keys close the window first.

CHAN shows an I or B suffix for INT or BOTH. CHAN OFF still disables sequencer
output.

## Play an audio track (T1..T8)

Turn CHAN past 16 to T1..T8, then press YES, as for any NOTE SETUP change.
Leaving NOTE SETUP without YES keeps the old CHAN.
The MIDI track's notes, arp and chords now play that audio track, and nothing
else:

- The audio track needs no MIDI channel and AUDIO NOTE IN can stay OFF.
- No note leaves the DIN or USB ports. Other tracks, whatever channel they
  listen on, and the auto channel never hear these notes.
- The audio track plays them as the chromatic keys do. CX OSC, WAVE and
  OCTA-303 tracks play every note in semitones. Any other machine gets notes
  outside 72..96 folded by octaves into that range, so no note triggers
  samples or mutes the way the STANDARD note map does.
- A WAVE track plays the notes as sent. The MIDI track's scale has placed
  them, so WAVE does not move them to the Part scale, and it builds no chord
  of its own on them (CHRD and VOIC play no part). The notes held together
  play together, up to four, so a chord from the MIDI track sounds whole, in
  CHORD and POLY mode alike.
- Pitch bend bends the audio track by up to 2 semitones either way, smoothly,
  on sample tracks and on CX OSC, WAVE and OCTA-303. The bend stays until the
  MIDI track sends another, and goes when CHAN leaves T*n*.
- The CCs that control one audio track reach it: level (7 and 46), balance
  (8), the track parameters (16-45), cue level (47), the track functions
  (49-53, 57-58) and notes by CC (59-60). AUDIO CC IN can stay OFF.
- Aftertouch, bank and program changes, and the CCs that act on every track
  (the crossfader, scenes, bank select, 61 and 112-127) or that CC MAP
  takes, go nowhere. Their values show `--` on the CTRL pages and on NOTE
  SETUP's BANK, SBNK and PROG.

![MIDI CTRL 1 on a T5 track: PB and CC 7 reach audio track 5; AT and CCs stock applies to every track show --.](../../img/midi-routing/ctrl-target.png)

ROUTING shows the audio track in place of DEST. Choose a channel or OFF to go
back to normal routing. Receiver channel assignments and receive switches still apply.
DEST is saved per MIDI track in each native Part. Fresh Parts use EXT.

## Notes

MIDI Routing needs STORE. With MIDI Scenes, scene CCs follow the same DEST:
each MIDI track's scene CCs, and the crossfader's, go where that track's
notes go, using the Part the scenes are mixing. This is part of MIDI
Routing: the build adds it whenever MIDI Scenes is in the remix, and it has no
controls.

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
