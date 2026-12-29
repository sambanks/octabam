AMP SETUP on an audio track has a list on its left. On a [WAVE](wavecf.md), [CX OSC](cxosc.md) or [OCTA-303](octa303.md) track it holds the track's chord and an arpeggiator. On a FLEX or STATIC track it says whether the track plays in the Kit's scale.

[Play chords and arps on WAVE, CX OSC and OCTA-303](../../howto/machine-chords-arps.md) goes through it step by step.

## Opening it

Press **FUNC + AMP** on an audio track. **UP** and **DOWN** choose a row, and the knobs edit it as you turn. It opens on the row you used last.

![The CHORD row.](../../img/machine-arp/chord.png)

- **AMP** is the stock AMP SETUP page.
- **CHORD** is the chord the track plays (WAVE, CX OSC and OCTA-303).
- **ARP** is the arpeggiator (WAVE, CX OSC and OCTA-303).
- **SCALE** has one setting, SCAL (FLEX and STATIC).

The chord and the arp belong to the track. The scale belongs to the [Kit](kits.md#the-kits-scale-and-chords), so all its tracks share it.

## CHORD

| knob | values | what it does |
| --- | --- | --- |
| A SHPE | OFF, 135, 1357, 1359, 15, 125, 145, 1356, 1379, 1457 | the chord, counted in steps of the scale from the note you play: 135 is a triad, 1357 a seventh chord |
| B STYL | ROOT, CNTR, SPRD | ROOT keeps the notes close above the root; CNTR centres them round it; SPRD puts every other note an octave up |
| C BASS | OFF, -1, -2, -3 | adds the root one to three octaves down; on a chord of four notes it takes the place of one |
| D SCAL | KIT, OFF | KIT: the track plays in the Kit's scale. OFF: it does not |

With no scale, SHPE lists 21 plain chords instead: MAJ, MIN, 7, MAJ7 and so on. The keyboard under the list shows the chord on the scale's first note.

WAVE plays the chord. CX OSC and OCTA-303 play one note at a time, so they need the arp to play it.

WAVE's SRC page has a CHRD knob of its own. On **TRCK**, its last position, WAVE plays this row's chord, and a new WAVE track starts there. On any other CHRD this row shows `SRC:` and that chord. Turn SHPE to change over to the row.

![A WAVE track with a chord on its SRC page.](../../img/machine-arp/chord-src.png)

## ARP

![The ARP row.](../../img/machine-arp/arp.png)

| knob | values | what it does |
| --- | --- | --- |
| A TRAN | -24 to +24 | moves the whole arp by semitones, onto the nearest note of the scale; you hear it as you turn |
| B LTCH | OFF, ON | a key you let go plays on, until you press it again or press another |
| C MODE | OFF, UP, DOWN, CYCL, RND | the order of the notes; CYCL goes up and back down |
| D SPD | 1/64 to 1/1 | the time between notes |
| E RNGE | 1 to 4 | how many octaves |
| F NLEN | 1 to 16 | how long each note lasts; 16 joins them |

The knobs sit where MIDI ARP SETUP has them. The line under the list names the chord the arp plays. With no chord it says **PLAYS NOTE**, and the arp repeats the track's own note.

1. Choose a chord on the CHORD row.
2. Turn **MODE** to UP on the ARP row.
3. Hold a key in CHROMATIC or CHORDS mode, or place a trig.
4. For trigs, set **HOLD** on the AMP page: it is how long the arp runs. At INF it runs until the next trig.

Each trig starts the arp again from its own note, and the trig's parameter locks last for the whole run. An arp you start with a key or a MIDI note stops when you let go, unless LTCH is ON.

## Notes and the scale

The CHROMATIC keys play in the Kit's scale. Notes already placed on steps stay where they are when you change the scale, on tracks and Kits that start new. In a project from before this feature, WAVE's placed notes keep moving to the scale as they did.

## Saving

The settings are saved with the project and with each [Kit](kits.md). Saving, reloading, clearing, copying and pasting a Part take them along.
