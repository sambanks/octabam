# v0.7 unit checks: what changed since v0.6 and has not run on a unit

Every change merged since the `v0.6` tag that a shipped remix (`octabam`, `octabam-verbs`, `octabam-bus`) carries and
that no one has run on a unit yet, one section each. The two open PRs at the top are not on main: build them from
their branches, or wait for the merge. The expected results are the ones the PRs and release notes state. A key
sequence they do not give is not invented here: see the module's usage page (`docs/site/usage/<module>.md`).
Cable-driven phases use `tools/hw/ot_suite.py` and `ot_v06.py` ([HARDWARE_SUITE.md](HARDWARE_SUITE.md)); the manual
plan is [HARDWARE_MANUAL.md](HARDWARE_MANUAL.md).

Tick a row when it passes; write the image, the unit (MKI or MKII) and the result beside it. Move a section to the
bottom list once every row is ticked.

## Soak first: three modules back in the shipped remixes

CX OSC (#1346, #1351), STEM REC (#1348) and RND NAME (#1345) are back in all three remixes. Each was taken out after a
soak on a unit; none of today's images has had those soaks.

- [ ] `dsp-watch` (`ot_dspwatch.py --audio --continuous-clock --programs 0,1`, 20 cycles) on each of the three
  images: the DSP record count keeps advancing. This is the recipe that stopped the DSP with CX OSC in the image
  ([FAILURE_MODES.md](FAILURE_MODES.md), "CX OSC in the image"); its entry closes when this is clean.
- [ ] `pc-soak` (32 program changes between MODULATION, PLATE REV and BASE) on `octabam`: count the unapplied ones
  against the open entry "Program changes left unapplied in a loader soak". STEM REC and RND NAME each raised that
  count before; with STEM REC, a BASE to MODULATION switch during play once stopped the DSP's frame count.
- [ ] Four CX OSC tracks with every knob engaged (MOD/CAR morph, PWM): no panel lock, LOAD METER's ColdFire share
  below the 98 % where the panel stops answering.
- [ ] STEM REC: a stem recording through a long jam on each image (its author's MKII report covers their own builds
  only).
- [ ] RND NAME: FUNC+CUE gives a random project name; the longest names (pools of 128 × 128 words) fit the name
  editor.

## #1355 USB: the audio function before the MIDI function (open PR; build from its branch)

The USB configuration now lists the audio interfaces first (AudioControl 1, AudioStreaming 2, IN 3) and MIDI after
them, so Linux kernels before 6.12 find the audio streams. MIDI ON, settings MAIN ON and IN AB unless a row says
otherwise.

- [ ] macOS, more than one version: USB audio in and out, and USB MIDI both ways. The old order was chosen as one macOS
  accepts, so this is the row that decides the merge.
- [ ] Windows: USB audio in and out, and USB MIDI both ways.
- [ ] Linux before 6.12 (the reporter's case: a Raspberry Pi image): `cat /proc/asound/cards` lists the card with
  `stream0`; `arecord -D hw:CARD=DPS1 -f S32_LE -r 44100 -c 2` captures the main mix; dmesg has no
  `bogus bTerminalLink`.
- [ ] MIDI OFF: audio still works on each host above (the audio interface numbers no longer change with MIDI).

## #1356 USB RESET FIX (open PR; build from its branch)

A host resetting the unit with a mass-storage reply unread no longer hangs it eleven transfers later.

- [ ] A Mac with the unit on USB outside DISK MODE and a project playing (a STATIC track and a DIN clock to another
  box): sleep and wake the Mac six times. The unit keeps answering keys, STATIC keeps playing cleanly, the DIN clock
  keeps running. The image without the fix hung on 3 of 6 wakes on macOS 11.
- [ ] USB DISK MODE afterwards: the card mounts and reads as before.

## #1305 MORPH: the long press (v0.6.1)

The fix ran on a unit (about 50 AED track changes, no freeze, `octabam`). Not run:

- [ ] On an armed track, [TRACK] held about 1 s starts the morph from A on the next step (toast `Tn MORPH ON`); held
  again while morphing, it finishes its cycle on A and stops (`Tn MORPH OFF`).
- [ ] `octabam-verbs` and `octabam-bus`: about 50 track changes in AED with no freeze.

## #1332 and #1320 KITS (v0.6.2)

- [ ] SAVE KIT (FUNC+PART) opens on `SAVE ALL KITS`; YES saves each of the bank's four Parts into the Kit it holds.
- [ ] Edits KITS set aside for a Kit whose Part slot another Kit took survive SAVE ALL KITS and a project reload.
- [ ] In LOAD KIT and SAVE KIT, LEVEL moves 7 rows a detent with FUNC held or LEVEL pushed; FUNC+UP and FUNC+DOWN move 4.
- [ ] PTN+FUNC+TRIG paste, then the same again: the second paste pastes again; it does not write another pattern's
  trigs and Part into the target. The same for clear.

## #1308 VERBERATION knob layout (v0.6.2, `octabam-verbs`)

- [ ] Page 1 is TIME DIFF GATE over HP LP MIX; page 2 is TYPE SIZE PRE over MOD RATE GAIN; each knob does what its
  label says.
- [ ] A Part saved with VERBERATION before v0.6.2 opens with its values on the wrong knobs; picking the effect again,
  or turning TYPE, puts them right.

## #1238 to #1245 ColdFire speed-ups (v0.6.2)

STORE, DLPUMP, LOAD METER, SCENES P2, REMOTE, WAVE CF and USB: the same output in fewer cycles.

- [ ] The `pre-meter`, `pre-transport` and `pre-usb` phases on `octabam`: no new flag against the v0.6 results.
- [ ] LOAD METER's ColdFire share on the v0.6 matrix layouts: equal or lower than v0.6's 75 to 83 %.
- [ ] USB with TRACKS PRE at high speed: the 16 track channels and MAIN sound as before; the first moments after the
  stream opens carry no click.
- [ ] USB POST: measure the frame time again (the README's "+2.8 µs a frame over OUT TRACKS" predates the change).

## #1329 MODULATION: COMB with LOFI (v0.6.3)

- [ ] COMB with its own settings and LOFI between 16 and 48: the ring decays, never runs at full level.
- [ ] STOP, STOP cuts COMB's tail.
- [ ] Every MODE change sets LOFI to 0.

## #1352 VARISPEED at `3cec1cf` (since v0.6.3)

The pin that turned WAVE tracks into FLEX after 16 steps (#1337) is replaced; this one reads the remix's machine list
(#1343) before writing a track.

- [ ] A WAVE track (and an OCTA-303 and a CX OSC track) stays its machine past the pattern's first cycle, in a Part
  with a VARI track beside it, on each of the three images.
- [ ] TSTR to VARI on a FLEX track: QUAN starts at 1/1; leave VARI at another QUAN and come back: that QUAN returns.
  Each Part keeps its own QUAN, and so does a saved project.
- [ ] A held VARI note keeps its speed through a Part switch until its next trig.

## #1349 MUTE_MODES at `d72b49c` (since v0.6.3)

Its author ran this source on an MKI in their own firmware build, not in an Octabam image.

- [ ] In `octabam`: every mute mode, NEIGHBOR chains (with a COMPRESSOR keyed from the chain on T4 or T7), THRU and
  PICKUP tracks, a DT-T tail holding its pitch.
- [ ] A muted trig's parameter locks are not applied, and do not stick after the unmute.
- [ ] A mute and an unmute in the sixteenth before a trig.

## Left from v0.6

The panel checks of [HARDWARE_V06.md](HARDWARE_V06.md) "Check by hand" that are still unticked: OCTA303 v10.0,
VERBERATION's stop and PRE, KEYBUS, MIDI LOOPBACK INT, KIT templates, TEMPO BUS, the AED freeze of a browser build,
REMIX SWITCH on an MKI and with a stalled DSP.

## Already run on a unit since v0.6

Not repeated here: #1283 SEQ per-machine pitch, #1318 CHORDS FACTORY's power cycle, #1285 VIBRATO's stops (MKII);
#1342 WAVE STOP STOP (MKII, `OCTABAM SSK`); #1304 RELOAD FROM PROJECT's toast (its author's MKI, their own build).
VOID (#1311, #1324), DELAY PINGPONG (#1323) and TUNED COMB (#1299) changed too, but no shipped remix carries them.
