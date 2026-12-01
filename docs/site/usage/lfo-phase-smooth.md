Stock's LFOs all start their cycle at the same point, and a waveform with an
edge (SQR, RND, a designer step) moves its parameter in a jump. This adds
two values to each LFO of an audio or a MIDI track: PHS, where in its cycle
the LFO is read, and SMT, how smoothly its value follows the waveform.

![PHS and SMT of the track's three LFOs.](../../img/lfo-phase-smooth/page.png)

## Operation

1. On a track press LFO, then LFO again. The LFO page's knobs give way to
   PHS1, PHS2 and PHS3 over SMT1, SMT2 and SMT3: one column for each LFO.
2. Turn encoders A to C for PHS, D to F for SMT.
3. Press LFO once more for the LFO page. A double press opens LFO SETUP as
   before.

In MIDI mode the same presses open the page of the MIDI track.

| value | range | what it does |
|---|---|---|
| PHS | 0 to 127 | reads the waveform that many 128ths of a cycle ahead: 32 is a quarter, 64 a half, 96 three quarters |
| SMT | OFF, 1 to 127 | makes the LFO's value glide to where the waveform is; the glide doubles in length every 8 steps |

PHS does not change the LFO's speed or TRIG mode. A trig restarts the LFO
from the PHS point, so two LFOs at the same SPD and MULT stay PHS apart: a
SIN on LFO 1 and a SIN on LFO 2 with PHS 32 trace a circle between two
parameters.

SMT rounds the edges of a waveform. A SQR with SMT at 56 glides for about a
twentieth of a second at each change, at 64 for about a tenth, at 88 for
about a second. A RND with SMT becomes a wandering line. A low SMT takes the
click out of a jump on VOL or a filter.

The glide is a length of time: it stays the same when the tempo changes,
while the LFO itself speeds up or slows down. The same SMT gives the same
glide on an audio track and on a MIDI track.

## Notes

- PHS and SMT are saved with the project for each Part, like the LFO page's
  own values. Like them, a value you turned and did not save is still there
  after a power cut.
- PART SAVE keeps PHS and SMT with the rest of the Part, and RELOAD PART
  (FUNC + CUE) brings them back. Part Clear sets them to 0 and OFF.
- A Part you copy and paste takes its PHS and SMT along, and undoing the
  paste puts the old ones back.
- SAVE CUR BANK and RELOAD CUR BANK, in the PROJECT menu, store and bring
  back the bank's PHS and SMT with the rest of the bank.
- A MIDI track's LFO moves 96 times a quarter note, so it cannot glide for
  less than one of those moves. At 120 BPM, SMT up to 31 does nothing on a
  MIDI track; at 60 BPM up to 39.
- On their own they take no parameter locks: while you hold a scene, or a
  trig in GRID RECORDING, the page closes and the LFO page's knobs take the
  lock. In a remix with LFO PHASE SMOOTH LOCKS the page of an audio track
  stays open instead, and a turn locks PHS or SMT on the held trig or
  scene. The locked value is shown inverted.
- A bank's file copied on a computer does not bring its PHS and SMT: every
  bank's are in the project's `lfophs.work`. With KITS, a Kit does not carry
  them either: they stay with the Part.
