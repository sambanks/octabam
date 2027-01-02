KITS adds a library of 255 Kits per project. A Kit is a named, saved Part, and
each pattern plays the Kit assigned to it. Loading a Kit loads its Part.

[Turn one pattern into a set with Kits](../../howto/kits-set.md) goes through it step by step.

A Kit stores the Part's machines, FX1 and FX2 selections and parameter pages,
LFO and AMP pages, track levels and cue levels, all 16 scenes' locks, LFO
designer shapes, MIDI track parameters, the scale, 16 saved chords, and each
track's chord and arp.

Like a stock Part, a Kit does not store samples (it only references slot
numbers, while the files and slot settings belong to the project) or pattern
data such as trigs, parameter locks, track lengths, and scales (the length
settings, not the notes). Tempo,
arrangements, track recorders, and project settings are also stored outside the
Kit.

## The keys

| Action | MKII | MKI |
|---|---|---|
| LOAD KIT | PART | FUNC+MIDI |
| EDIT KIT (save a Kit, set its scale and chords) | FUNC+PART | FUNC+MIDI, then FUNC+BANK |
| Quick save the Kit under the cursor (keeps its name) | FUNC+PART, DOWN to the Kit, then FUNC+YES | FUNC+MIDI, FUNC+BANK, DOWN to the Kit, then FUNC+YES |
| Save every Kit in the current bank's Parts (`SAVE ALL`, the list's top row) | FUNC+PART, YES | FUNC+MIDI, FUNC+BANK, YES |
| Reload the current Kit from the library (`KIT RELOADED`) | FUNC+CUE | FUNC+CUE |
| Paste a pattern with a copy of its Kit in the next empty slot | FUNC+PASTE, then PART while STOP is held | FUNC+PASTE+MIDI |
| Save the Kit, copy it and the pattern to the next empty slots, and switch to the copy | PTN+FUNC+RIGHT | PTN+FUNC+RIGHT |
| Copy, paste, or clear an inactive pattern in the current bank (repeating a paste or clear does it again) | Hold PTN and FUNC, press the pattern's TRIG, then REC / STOP / PLAY | Same as MKII |

## The lists

- **LOAD KIT** lists `UNDO KIT` (the Kit assigned to the current pattern before
  the last load), followed by the 255 Kits formatted as `NNN name`. A `*` marks
  any Kit not used by any pattern, and empty slots appear as `NNN ---`.
  Pressing YES loads the highlighted Kit immediately for the current pattern.
- **EDIT KIT** lists `SAVE ALL`, followed by the 255 Kits, and opens
  with the cursor on `SAVE ALL`. YES on a Kit
  opens the 7-character name editor (defaulting to `NEW KIT` for an empty
  slot), saves the current Part into that Kit, and assigns it to the current
  pattern.
- **SAVE ALL** saves each of the current bank's four Parts into the Kit
  it holds, with its name, and shows `ALL KITS SAVED`. A Part that holds no
  Kit gets a plain Part save, as with stock SAVE ALL. It also saves the
  unsaved edits KITS set aside for Kits whose Part slot another Kit took.
  Those edits are kept with the project like any unsaved Part edit: they
  come back after a project load or a power cycle, and RELOAD returns them
  to how they were at the last SAVE PROJECT. Because EDIT KIT opens on this
  row, FUNC+PART, YES saves a checkpoint.
- PTN+FUNC+RIGHT gives the copy the next number when the Kit's name ends in
  one: `KICK1` becomes `KICK2`, and `KICK09` becomes `KICK10`. A number another
  Kit already has is skipped. Any number at the end counts, so the copy of
  `TR909` is `TR910`. A name without a number is kept, and so is one with no
  room for another digit, such as `KICKS99`.
- Each list shows its name, `LOAD KIT` or `EDIT KIT`, in a title bar above
  the Kits.
- FUNC+YES performs a quick save in EDIT KIT; in LOAD KIT it saves nothing and
  shows `LOAD KIT: NO SAVE`.
- In either list, turning LEVEL moves the cursor one row per detent, and
  seven rows per detent with FUNC held or with LEVEL pushed. UP and DOWN move
  one row, and FUNC+UP or FUNC+DOWN a page of four.
- In either list, FUNC+REC copies the Kit under the cursor, FUNC+STOP pastes
  onto it, and FUNC+PLAY clears it. Repeating the paste or clear on the same
  Kit undoes the operation. Copying takes a snapshot of the Part including any
  unsaved live edits, and pasting, clearing, or undoing the current pattern's
  Kit takes effect immediately.
- If the pattern changes while a list is open, the cursor moves to the new
  pattern's Kit. The top rows, `UNDO KIT` and `SAVE ALL`, are not Kits:
  copy, paste and clear do nothing there.
- The Part field on the status line displays the current pattern's Kit as
  `NNN name`, `NNN ---` if that Kit was cleared, or the stock Part number if no
  Kit is assigned.

## The Kit's scale and chords

EDIT KIT also sets the scale and the chords of the Kit you are on. The scale
shows beside the list.

![EDIT KIT with the Kit's scale.](../../img/kits/scale.png)

- **A** (KEY) and **B** (SCAL) set the [scale](scales.md#the-kits-scale) all the
  Kit's tracks share. Push B for the list of scales.
- **RIGHT** opens the Kit's 16 chords, [CHORD
  FACTORY](chords.md#the-kits-16-chords). **LEFT** goes back.

These always belong to the Kit the current pattern plays, whichever row the
cursor is on. YES saves from the list only: in CHORD FACTORY it fills empty
chords and never saves a Kit.

The other keys work as before. Like any other edit, a change is part of the
Kit once you save it.

## Notes

- Kits are stored per project in the project directory. When COPY PROJECT is
  installed, SAVE TO NEW copies the Kits file into the new project.
- When MIDI SCENES is installed, each Kit also includes the Part's MIDI scene
  locks.
- A pattern change needs a Part slot in its bank that KITS may load the Kit
  into. If every slot holds a Part that no Kit matches (after Kits were
  cleared, or the bank was reloaded from its file), KITS saves one of those
  Parts as a new Kit named `RESCUED` and then loads the Kit you asked for.
  Nothing is lost. Delete a `RESCUED` Kit you do not need with FUNC+PLAY in
  either list.
- A Kit saved on another image or remix can hold a setting outside the range
  its effect has now. KITS brings it inside the range when the Kit loads, as
  the OS does for a Part.
- Kits move between Octabam, Octabam Bus and Octabam Verbs. The bus settings in
  a Kit are kept on the remixes without the bus and are there again on Octabam
  Bus. An Octabam or Octabam Verbs image from v0.7.2 or earlier cannot read a
  `kits.work` that holds bus settings: it shows no Kits and leaves the file as
  it is. The same goes for any image from v0.7.4 or earlier and a `kits.work`
  that holds chord or arp settings. A project made new on this image has them
  from the start.
