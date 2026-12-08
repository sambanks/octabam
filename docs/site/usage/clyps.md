This module is a clip launcher and reload suite, in the spirit of Ableton
Live's Session view. Every pattern in a bank holds a sequence for each track;
CLYPS treats each of those as a clip. While a pattern plays, you can load any
other pattern's sequence onto one track, alone or with its sound, and the other
tracks carry on. Whatever you load, you can put back.

## Opening CLYPS

- **[PTN] + [BANK]** (pressed together) opens CLYPS. **[NO]** closes it. With a
  group (a Multi) showing, the first **[NO]** hides the group and CLYPS stays
  open; the second closes it.
- The screen and the trig keys show the active track's sequence in all 16
  patterns of the bank. Pick another track with its **[TRACK]** key.
- CLYPS does not open while the arranger is on.

![The CLYPS view: the active track's sequence in each of the bank's 16 patterns; the highlight is the playing pattern.](../../img/clyps/view.png)

## Loading

- **Trig**: load that pattern's sequence onto the active track.
- **[FUNC] + trig**: load it with its sound, that is the machine, sample, FX and
  settings from that pattern's Part.
- **Your own pattern's trig**: put the track's original back, the sequence as
  the bank was loaded.
- **[FUNC] + [NO]**: cancel a load that is still waiting, or else undo the last
  load. Press it again to redo.

![Pattern 2's sequence loaded onto the active track: the playing pattern's slot shows A02, and the box marks where it came from.](../../img/clyps/load.png)

## Temp saves and the card

These work inside and outside CLYPS.

- **[TRACK] + [YES]**: temp-save the track.
- **[TRACK] + [NO]**: put the temp save back. Until you have temp-saved the
  track, it shows SAVE FIRST! and changes nothing.
- Temp saves live only in memory. Loading, reloading or saving the project,
  a new project, and saving or reloading the bank you're on clear them.
- **[PTN] + [TRACK]**: reload the track's sequence from the project saved on the
  card. **[BANK] + [TRACK]** reloads its sound too.

## Timing

- Direct Jump (Kyoti) comes with CLYPS. With it off, as at power-on, a new load
  is cued and lands where a pattern change would.
- Turn Direct Jump on with **[PTN] + [YES]** and loads take over on the track's
  next step, in time, as fast as you can press trigs.
- Putting something back always takes over on the next step.

## Machine limits

The machine modules limit how many of their tracks a Part can hold, and CLYPS keeps those limits:

- **BLACKPYRAMIDS_303**: one BLKPYRAMD on T1-4 and one on T5-8. Over the limit, the screen says ONE 303 PER CORE!.
- **OCTA303** and **WAVE CF**: two machines in a Part. Beside each other or CX OSC, every kind counts
  together. Over the limit, the screen says MAX 2 MACHINES (MAX 2 OCTA-303 when OCTA303 is the only machine).
- **CX OSC**: six CX OSC tracks in a Part. Over the limit, the screen says CX OSC: 6 MAX.

Each limit applies to anything that brings a sound with it: a load with its sound, a temp save put
back and a reload from the card. A load that would break a limit is refused whole: nothing loads, not
even the sequence, and the screen shows the same message as the machine list. A load of the sequence
alone never brings a machine, so it always loads.

A reload from the card is checked once the card has been read, so its message comes just after the press. A
refused one shows only the limit's message.

A load waiting for the pattern change is checked again whenever the Part changes, for example when you pick
a machine in the list. If the waiting loads would now break a limit, they are all refused at once and nothing
of them lands. The machine you picked stays. The screen says T3 LOAD CANCELLED (several: 2 LOADS CANCELLED)
over the limit's message.

## With other modules

A remix with CLYPS can't also have RELOAD_FROM_PROJECT, Tim Hastie's DIRECT JUMP, FREE LOOP, KITS
or TRACK PATTERNS. The build refuses them.

CLYPS also builds only beside the machine modules it knows the limits of: OCTA303, WAVE CF, CX OSC,
BLACKPYRAMIDS_303, ANALOG BD, DRUMMER and SYNTH MACHINE. The build refuses a machine module it has not been
checked against.

These modules build with CLYPS, but some loads won't do what you expect:

- **PLOCKS P2** (and **SEQ**, which writes its page-2 locks through it): page-2 FX locks stay
  with the pattern and step, not with the sequence. A loaded sequence plays with the page-2 locks
  your pattern already had on those steps. It doesn't bring the source pattern's own. Putting a
  track back from a temp save or the card doesn't restore page-2 locks either.
- **MIDI SCENES**: a MIDI track's scene locks belong to the Part. A MIDI load brings the source
  Part's settings but keeps the scene locks of the Part that's playing.

## Memory

CLYPS keeps its originals, temp saves and undo in sample memory: about 10 MB of
the 85.5 MB.

## More

Groups, peeking at a parameter page, names and the rest are in the
[CLYPS user manual](https://github.com/Zac-Kyoti/octatrack-kyoti-fw/blob/main/docs/clyps/MANUAL.md).
