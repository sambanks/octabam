Play one audio track straight from a MIDI track: set the MIDI track's CHAN to
T1..T8. Its notes, arp and chords play that audio track and nothing else, with
no MIDI cable, no channel to match and AUDIO NOTE IN left OFF.

MIDI Routing was called MIDI LOOPBACK before.

## Play an audio track (T1..T8)

1. On a MIDI track, open NOTE SETUP with FUNC + SRC.
2. Turn A: CHAN past 16 to T1..T8.
3. Press A or YES to apply it, as for any NOTE SETUP value.

Leaving NOTE SETUP without pressing A or YES keeps the old CHAN.

![MIDI NOTE SETUP: CHAN past 16 reaches T1..T8; T5 plays audio track 5 directly.](../../img/midi-routing/channel-target.png)

The MIDI track then plays that audio track:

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
- With MIDI Scenes in the remix, the MIDI track's scene CCs reach the audio
  track too, by the same rules, and never leave the ports.

![MIDI CTRL 1 on a T5 track: PB and CC 7 reach audio track 5; AT and CCs stock applies to every track show --.](../../img/midi-routing/ctrl-target.png)

Choose a channel or OFF to go back: the MIDI track then sends to the DIN and
USB ports as on stock. T1..T8 is saved per MIDI track in each Part.

## Notes

MIDI Routing needs STORE.

Several MIDI tracks can play one audio track. Avoid holding the same pitch from
two of them: the audio track keeps one held state per pitch, and the first
release ends the note.

Sequenced routing follows each MIDI track's applied Part, independently of
an audio voice retaining another Part or a Part selected for editing.
Save, Reload, Clear and Paste use the existing Part operations.

## Stock compatibility

A T1..T8 track is stored as CHAN OFF plus the audio track in a spare byte of
the Part. Stock 1.40C loads it as CHAN OFF, so it sends nothing, and clears the
byte on a cold project load. Saving the bank on stock loses the T1..T8 setting.
Keep a separate project backup before returning to stock if it matters.
