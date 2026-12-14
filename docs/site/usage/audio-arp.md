**AUDIO ARP** is an arpeggiator for [OCTA-303](octa303.md), [CX OSC](cxosc.md)
and [WAVE](wavecf.md) tracks. It plays on the track itself, with no MIDI
LOOPBACK. Hold a chord on the trig keys and the arp plays its notes one at a
time, at the sequencer's tempo.

## Playing

1. Select an OCTA-303, CX OSC or WAVE track.
2. Press SRC, then SRC again: the arp's page opens. Turn **A** to ON.
3. Press FUNC + DOWN and pick the third row, **CHORDS** (it is SLOTS on other
   audio tracks). The trig keys now play the slots of
   [CHORDS FACTORY](chords.md): green keys hold a chord.
4. Hold a trig key. The arp plays that chord's notes until you let go. With
   several keys held, the last one pressed plays.

The arp follows the tempo with the sequencer stopped or playing. While the
pattern plays it stays on the pattern's steps.

With the arp off, a trig key plays the chord's lowest note on OCTA-303 and
CX OSC, and the whole chord on WAVE.

## The page

| knob | name | values | |
|---|---|---|---|
| A | ARP | OFF, ON | the arp on this track |
| B | MODE | UP, DOWN, UPDN, RND | the order: low to high, high to low, up then down, at random |
| C | SPD | 1/64 to 1/1 | how often a note plays; 1/16 is one step |
| D | RNGE | 1OC to 4OC | the octaves: the chord, then the chord an octave up, and so on |
| E | LEN | 1/16 to 16/16 | how long each note sounds, as a part of SPD; 16/16 holds it to the next note |

A new track starts at OFF, UP, 1/16, 1OC and 8/16. Each audio track has its
own settings. They are saved with the project.

The page follows the track you select while it is a machine track. It closes
when you leave the SRC page or select another kind of track. On a track that
is not a machine track, SRC again does not open it.

## Notes

- AUDIO ARP plays the chord held on the trig keys only. A trig on a step does
  not start it.
- The arp and the track's trigs share one voice: a trig and an arp note at the
  same time cut each other off.
