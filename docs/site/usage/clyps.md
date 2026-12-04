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

## Beside BlackPyramids 303

- One BLKPYRAMD per DSP core still holds when BLACKPYRAMIDS_303 is in the remix.
- Anything that brings a sound with it is refused whole if it would put a second BLKPYRAMD on T1-4 or on
  T5-8. That covers a load with its sound, a temp save put back and a reload from the card. Nothing loads,
  not even the sequence, and the screen says ONE 303 PER CORE!.
- A load of the sequence alone never brings a machine, so it always loads.

## Memory

CLYPS keeps its originals, temp saves and undo in sample memory: about 10 MB of
the 85.5 MB.

## More

Groups, peeking at a parameter page, names and the rest are in the
[CLYPS user manual](https://github.com/Zac-Kyoti/octatrack-kyoti-fw/blob/main/docs/clyps/MANUAL.md).
