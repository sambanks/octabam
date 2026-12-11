This module is a performance-focused clip and pattern launcher in the spirit of Ableton Live's Session view,
coupled with a comprehensive save/recall/reload suite. Every pattern in a bank holds a sequence for each track, and CLYPS treats each of those sequences as a
clip. While a pattern plays, you can load any other pattern's sequence onto one track, alone or with its sound, and
the other tracks carry on. Whatever you load, you can always get back: to the originals, to what's saved on the
card, to your own temp saves, or to before your last load.

!!! tip "Read the manual"
    CLYPS is a complex module: Reading the [CLYPS user manual](https://github.com/Zac-Kyoti/octatrack-kyoti-fw/blob/main/docs/clyps/MANUAL.md)
    to understand its capabilities and conventions before you play is highly recommended. This page is a summary
    of it.

## The big ideas

- **The active pattern and the active track.** The pattern you're on is the active pattern: you can improvise
  freely without ever needing to leave it. The track picked with the TRACK keys is the active track, and CLYPS acts on it, or on
  every member of a Multi. Every pattern of every bank is a library to load from: 256 sequences per track.
- **Track loads and pattern loads.** A track load replaces one track's sequence in the active pattern. The
  pattern, its Part link and the other tracks stay as they are. A pattern load replaces a whole pattern: every
  track, and its Part.
- **Three versions.** Every load takes one of three versions of its source:
    - **CURRENT**: as it is right now, edits included;
    - **ORIGINAL**: as it was when the project or bank was last loaded or saved;
    - **PROJECT**: as saved on the card.

    Right after a project load or a save, ORIGINAL and PROJECT are the same. Copy, paste, clear and CLYPS' own
    loads never change the originals.
- **Put back, or bring in.** Aimed at the pattern you're on, a load puts back an earlier version in place
  (ORIGINAL or PROJECT), on the next step. Aimed anywhere else, it brings in something new: another slot's
  sequence, or another pattern, which CLYPS then changes to.
- **SEQ or FULL.** A track load changes only the sequence (SEQ), and the track keeps its sound. Add **[FUNC]**
  for FULL: the sequence together with the sound it was made with (machine, sample, FX and settings from the
  source pattern's Part).
- **It's all editing.** A load changes the pattern in memory, like editing trigs by hand. Save the project to
  keep it.

## Opening CLYPS

- **[PTN] + [BANK]** (in either order) opens CLYPS on the bank that's playing. **[NO]** closes it.
- The screen and the trig keys show the active track's sequence in each of the bank's 16 patterns: its **slots**.
  A slot shows the sequence's name, or a summary such as `A15 05 TR` (trigs on 5 steps) or `---` (empty).
- **[BANK]** + an arrow key pages through the banks. The **TRACK** keys change track, and **[MIDI]** switches
  between the audio and MIDI tracks.
- The **arrow keys** aim at a slot, and **[YES]** loads the slot they point at. Each track keeps its own aim.
- CLYPS does not open while the arranger is on.

![CLYPS on T1, the bass track. The playing pattern (5) is highlighted and the arrows aim at slot 8. Each slot shows its sequence's name, here mostly bass parts by song section with two borrowed from other parts (4 and 9), or a summary where it has none: 15 and 16 have trigs on 5 steps, and 13 is empty (---).](../../img/clyps/view.png)

## Track loads

| Version | Press | You get |
|---|---|---|
| **CURRENT** | another slot's trig, or aim at it and press **[YES]** | that slot's sequence as it is now, from any bank |
| **ORIGINAL** | the active pattern's trig, or aim at it and press **[YES]** | the track as originally loaded |
| **PROJECT** | **[PTN]** + TRACK | the track as saved on the card |

Add **[FUNC]** to a trig or **[YES]** for FULL. For PROJECT, **[BANK]** + TRACK reloads the sound too. Keep
[PTN] or [BANK] held and press more TRACK keys to reload several tracks.

The active pattern's slot then shows where the track's sequence came from, and a box marks that slot.

![Slot 2 loaded onto T1 with its trig: the playing pattern's slot now plays BASS VERS (x: changed from its original), the box marks where it came from, and the arrows stay on slot 8.](../../img/clyps/load.png)

## Pattern loads

Hold a pattern modifier, then press a trig, or **[YES]** for the pattern you're on:

| Hold | Version |
|---|---|
| **[PTN]** | CURRENT: the pattern as it is now |
| **[FUNC]** + **[PTN]** | ORIGINAL: as originally loaded |
| **[PTN]** + **[BANK]** | PROJECT: as saved on the card |

- **The pattern you're on**: ORIGINAL and PROJECT put the whole pattern back in place: every track's sequence and
  sound, the whole Part, and the pattern's length, scale, CHAIN AFTER and Part link. There is no pattern change.
- **Another pattern**: CLYPS loads that pattern, then changes to it. ORIGINAL first puts it back as originally
  loaded; PROJECT first reads it from the card. CURRENT is a plain pattern change.

![FUNC + PTN held: the header reads PTN LOAD: ORIGINAL. A trig puts that pattern back as originally loaded and changes to it, and YES puts the pattern you're on back in place.](../../img/clyps/pattern.png)

## Timing

- Direct Jump Kyoti comes with CLYPS. Turn it on and off with **[PTN]** + **[YES]**, inside or outside CLYPS; it is
  off at power-on.
- **Off (cued)**: a load of something new waits for your CHAIN AFTER point, or else the end of the pattern, like a
  stock pattern change.
- **On (legato)**: a load lands on the track's next step, where it would have been had it played all along. You
  can swap clips as fast as you can press trigs.
- Putting something back on the pattern you're on always lands on the next step. With the sequencer stopped,
  everything lands at once.
- A FULL load's sound arrives with the new sequence's first trig that plays, so the old sequence never plays the
  new sound.
- To cancel a waiting load, press the slot the track plays now, or **[FUNC]** + **[NO]**.

## Temp saves

- **TRACK** + **[YES]** saves the track as it is now, sequence and sound. **TRACK** + **[NO]** puts it back, on
  the next step. Until you have saved the track, it shows `SAVE FIRST!` and changes nothing.
- The header then says what happened, beside a message: `T1 SAVE: TEMP TRK` or `T1 LOAD: TEMP TRK`. A temp
  save put back keeps its name, if it has one. If not, the slot of the pattern you're on reads `TEMP TRK`.
- Each track has one temp save. Hold several TRACK keys to save or put back several tracks.
- Temp saves work inside and outside CLYPS. They take over stock's ARM / DISARM REC TRK shortcut, which still
  works while the Recording Setup menu is open.
- They live only in memory: loading, reloading or saving the project, a new project, and saving or reloading the
  bank you're on clear them.

![On pattern 7, TRACK + YES saved T1 while it played A15's sequence, which has no name. After another load, TRACK + NO held put that temp save back: the header reads T1 LOAD: TEMP TRK, the message T1 TEMP RELOADED, and the playing pattern's slot TEMP TRK.](../../img/clyps/temp.png)

## Undo and redo

- **[FUNC]** + **[NO]** takes back the last load. Press it again to redo the load, and so on. While a load is
  waiting, it cancels it instead.
- Every load counts: track loads, temp saves put back, Multi loads and pattern loads. Edits you make by hand after
  a load are never taken back.
- The history starts fresh when CLYPS opens, on any other pattern change, and after a stock paste or clear.

## Multi

A Multi loads several tracks with one press.

- **Build it**: hold **[CUE]** and press TRACK keys to add or remove tracks, audio or MIDI. The active track
  follows the last member you add.
- **Fire**: **[YES]** loads every member's own aimed slot. A trig loads that slot on the active track and every
  other member's own aimed slot. **[CUE]** + a trig loads that slot on every member.
- Temp saves and card reloads on a member's TRACK key act on every member.
- **Hide it** with a **[CUE]** tap or **[NO]**; tap **[CUE]** to show it again.

![A Multi of T1 to T4, on T4 (the guitar track): T4's tab is filled and T1 to T3 are outlined, the header reads MULTI LOAD, and T4's arrows aim at slot 10.](../../img/clyps/multi.png)

## Names

**[FUNC]** + **[BANK]** names the slot the arrows point at, up to 9 characters, with stock's name editor. The name
replaces the slot's summary, goes with the sequence when it's loaded, is saved with the project and follows stock's
copy, paste and clear. Name the variations of each part in a bank, and the view reads like a clip list.

## Machine limits

The machine modules limit how many of their tracks a Part can hold, and CLYPS keeps those limits:

- **BLACKPYRAMIDS_303**: one BLKPYRAMD on T1-4 and one on T5-8. Over the limit, the screen says ONE 303 PER CORE!.
- **OCTA303** and **WAVE CF**: two machines in a Part. Beside each other or CX OSC, every kind counts
  together. Over the limit, the screen says MACHINE LIMIT.
- **CX OSC**: six CX OSC tracks in a Part. Over the limit, the screen says MACHINE LIMIT.

Each limit applies to anything that brings a sound with it: a load with its sound, a temp save put
back and a reload from the card. A load that would break a limit is refused whole: nothing loads, not
even the sequence, and the screen shows the same message as the machine list. A load of the sequence
alone never brings a machine, so it always loads.

A reload from the card is checked once the card has been read, so its message comes just after the press. A
refused one shows only the limit's message.

A load with its sound that waits for the pattern change keeps its room. OCTA303's, WAVE CF's and CX OSC's
machine lists and paste guards count the Part as it is and as it will be once the waiting loads land, so a
machine picked or pasted meanwhile that would break a limit then is refused, with MACHINE LIMIT, and the
waiting load lands as planned. A pick on the very track a load waits for only has to fit the Part as it is:
the load replaces it when it lands.

Any other change to the Part while a load waits is checked too. If the waiting loads would now break a limit,
they are all refused at once and nothing of them lands. The screen says T3 LOAD CANCELLED (several: 2 LOADS
CANCELLED) over the limit's message.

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

Aiming and flipping between clips, peeking at a parameter page, the grid's LED colours, every message and best
practices are in the [CLYPS user manual](https://github.com/Zac-Kyoti/octatrack-kyoti-fw/blob/main/docs/clyps/MANUAL.md).
