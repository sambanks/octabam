# Changelog

One entry per image that reached a unit, newest first; `Unreleased` and the
files in `changelog.d/` are what main carries that no flashed image has yet.
A pull request adds its entry as a file in `changelog.d/` and does not edit
this file (`changelog.d/README.md`); `python3 tools/changelog.py fold` moves
the files under `Unreleased` when an image's entry is written. The version the panel shows is
`BUILD` (`make image BUILD=N`); git tags exist for images 28, 29, 38, 42
and 43 (`OCTABAM<N>`, the commit the image was built from). Image numbers
repeat: 43 has two entries (21 Sep `OCTABAM43`; 25 Sep `padfix`), 94 has two
(`OCTABAM94`, 26-27 Sep; `sos-capture` BUILD=94, 3 Oct), and 95 names
`sos-capture` BUILD=95 (3 Oct) and, in the image A0 entry, one of the
3-4 Oct bottleservice images 95-99. The 22-25 Sep diagnostic run wrapped
past 108 to 19, so its numbers (81-99, 100-108, 19-42, in the
"Images 55-108 and 19-42" entry) overlap the numbered entries around it,
including Image 90 (`usb-lean`). Other documents cite 94, 96 and 99 for
13 Sep builds that have no entry here (`docs/contributing/FAILURE_MODES.md`,
`modules/cc-map/manifest.py`). Each heading gives the date and remix.

The full text before this rewrite: `git show 666b6154:CHANGELOG.md`.

## OCTABAM R1, 28 Nov 2026, octabam remix

- Release candidate for 0.6, flashed on an MKII from the card (`OCTATRACK_OCTABAMR1.bin`). Built from main
  `5f9e1a1c` with `make image REMIX=octabam BUILD=R1`; `OCTABAM R1.RMX`, `OCTABAM BUS R1.RMX` and
  `OCTABAM-VRB R1.RMX` are the same commit.
- SHA-256: `OCTATRACK_OCTABAMR1.bin` `98d31164d3b2f9949862e289f1faaeb4102cce1877a0184ee64c385feb70405e`;
  `OCTABAM R1.RMX` `091d981b89ff864d96f88bf222fee49a56c090bf5b0aeee419d81614eb21e667`;
  `OCTABAM BUS R1.RMX` `70117857900d7bc6b1d858e0a1127ed6a4e792a27e038bf7205f0f5d28a581b4`;
  `OCTABAM-VRB R1.RMX` `413364004bbc3f47a04b7c5fb5b70c965960965318e23db19caaa9ea5be9009b`.
- On this image (`ot_v06.py`, `docs/contributing/HARDWARE_V06.md`): 12 REMIX SWITCH boots between `OCTABAM R1`,
  `OCTABAM-VRB R1` and `V06-RIG R1` all returned, MB_PARK 3 each time; the DISK MODE read of #1264 (551 blocks, 6 reads,
  0 differing); the `octabam` matrix (7 layouts) and `octabam-verbs` matrix (9 layouts) ran with no crash or freeze;
  DSP busy 61.5 % / 53.3 % with VERBERATION on 8 tracks; ColdFire 73 to 83 % across the matrices.

## OCTABAM 83, 25 Nov 2026, octabam remix

- Ilia confirmed on his MKII that the bundled SEQ changes work, including
  live audio/MIDI switching and the RAND/JUMP pitch changes.
- Built from `8a71eeda2a73e7721d6b306e23fc16c259e20608`.
- Artifact SHA-256:
  `a1a17cdef5e836c8ed02c90795ded2afe3fbf2333bcf4515764b5c586662d8b1`.

## OCTABAM 82, 25 Nov 2026, octabam remix

- SEQ switches the open window between audio and MIDI on the first **[MIDI]**
  press and stays in sync across repeated presses. RAND starts at a random
  in-scale pitch within **DPTH**; **JUMP** controls the maximum scale-degree
  move. FM, SY and CX PTCH fills now use up to 64 semitones around the Part
  pitch at **DPTH** 127, so saved non-zero settings sound wider.
- Ilia confirmed the switching and RAND/JUMP changes work on his MKII.
- Built as BUILD 82 from `fa3f3e01305fd972004eb6a30366050e4b961fcc`.
- Artifact SHA-256:
  `a3fb8da5b6bc50787989d1dfa65fc510ff0d20bb662e4181ae5439a89b6f288b`.

## OCTA S3, 16 Nov 2026, octabam remix

- The author confirmed the handoff checklist on his MKII: the image loads
  in BRAIN, SEQ PTCH opens Harmony, and THRU INAB has no RIGHT hint.
- Built from `854ea9c055d9dea89a91763ed43f065e3a24de10`, with upstream's
  REC_TRIG_MUTE pin `91a58e9` restored after the rebase. The source image
  predates the evidence and documentation updates. No audio or timing
  measurements were reported.
- Artifact SHA-256:
  `c5efe642cab1de0d71d5ba8f5abb619147c8ea13877cc506bf21ad6bf14e086b`.

## CX M8, 14 Nov 2026, CX remix

- SEQ edits MIDI note trigs and parameter locks with separate TRIG/PLOCK
  settings. NOTE, NOT2-4, velocity, length, LFO, ARP, pitch bend, channel
  pressure and CC destinations are available. Confirmation YES unlocks
  the preview; the next explicit YES writes the selected destination.
- MIDI FUNC+BANK offers CLEAR DEST, CLEAR ALL DEST and CLEAR ALL+TRIGS.
  Actions update the focused track and its battery mirror. Panel gates
  verify other destinations, tracks, steps beyond LEN and adjacent patterns.
- The author confirmed MIDI behavior on his MKII. USB MIDI captures showed
  channel-2 notes and note-offs. An initially fixed C3 was caused by an
  unwritten NOTE fill; the author confirmed variation after explicit YES.
  Artifact SHA-256: `b6722704137567abf1ac82a6d71e3d6faaf7de915c8b3357d837675ef330f3c3`.

## Unreleased

- **LOAD METER: one copy of its DSP code serves both cores** (`modules/load-meter`). Each hook has an entry per core that loads that core's figures block, so the build places one copy in the shared window instead of two (177 words, not 2 x 167). The figures and OTOP's costs are unchanged. The bridge stub for a hook whose entry differs per core is built per payload (`tools/build/build_bus.py`). Gates: `verify_load_meter`, `verify_dlhook`.
- **OCTA303: no stock FLEX call on a note's START frame** (`modules/octa303`). A latched 303 track already skipped the stock renderer, except on the last call of a frame with a START, where a neutralised call stayed because a track set back to FLEX played silent. The machine change now resets the track, so that call goes: on a project as heavy as FORSAM it was most of step 1's frame cost (its instruction-cache misses), and FRAME GUARD's skips there fell from about 33 to about 9 per 100 bars with one 303. A track changed from OCTA-303 to FLEX while playing plays its sample.
- **FRAME RECOVERY: a missed frame plays as one repeated frame, not a full-scale burst** (`modules/frame-recovery`, now in octabam, octabam-verbs and octabam-bus). On a frame FRAME GUARD skips, the ColdFire does not refill the DSP bank whose turn it is, so core A joined that bank's already-joined words a second time: a full-scale 16-sample burst in MAIN at every skip. The module now keeps each bank's sum after the CUE mix and, when a bank comes round with the same sum, skips its join, so the bank's earlier samples play again. The 512-word snapshot and the same-bank-twice test are gone (a skip never brought the same bank twice in a row). About 2,000 DSP instructions a frame on core A. In octabam its DSP half runs from the shared window, in the room LOAD METER's second copy left. Gate: `verify_frame_recovery`.
- **Added machines: a machine change starts the track fresh, as CX OSC's does** (`modules/machines`, `modules/octa303`, `modules/wavecf`, `modules/sawww`). A track set back to FLEX from OCTA-303, WAVE, SAWWW, DRUMMER or ANALOG BD read the machine's knobs as FLEX's (a 303's CUT as STRT, its DRIV as TSTR), and kept the AMP and LFO pages the machine had used. A change to or from an added machine now gives the track the new machine's knob defaults (FLEX's when it leaves for a stock machine) and the stock new-track AMP, AMP SETUP, LFO and LFO SETUP, in the Part, its battery copy and the live lane; FX1, FX2 and trig locks are kept, and choosing the same machine again keeps its patch. CX OSC: leaving it by a STATIC slot pick now resets too. One routine for the HOOKS machines (`modules/machines/trkinit.inc`), the same in C for MACHINES's clients. Gates: `modules/machines/verify.py`, `verify_octa303_ui`, `verify_wavecf_ui`.
- **STEM REC: the idle gain mirror skips a page that changes nothing** (`modules/stems`). IDLE while the sequencer plays, the mirror advanced every track's MAIN ramp state each frame (about 380 instructions). Once a page has left every slot's increment at 0 the same page again moves no gain, so the mirror compares the eight slots and returns (about 300 instructions a frame less on a playing project). A new MAIN level, an arm or a stopped sequencer takes the full path. Gate: `verify_stems_units` `mirror_settle`.
- **SAWWW** (`modules/sawww`, MaMarko; code by Claude): a super saw machine, a row of the track's machine list. Up to three notes of seven detuned saws each, after Adam Szabo's description of the JP-8000's Super Saw, with a filter that follows the note (high-pass or low-pass); the track's AMP page shapes the notes. PLAYBACK: TUNE DETN MIX CHRD FILT SPRD; SRC SETUP: GLID OCT VIB VSPD PENV FTYP. The voice runs on the DSP at the track's source seam (336 P words, 471 table words in the stock curve bank, so an image with it has no DJ EQ); the ColdFire writes one record a frame and does not call the stock FLEX renderer under a latched track, about 80 instructions a frame over a plain FLEX track. Counts in the two-machine limit; not with OCTA303 SEAM or MACHINES in one image (the same seam). Test remixes `sawww` and `sawww-octa303`. Gates: `test_sawww_cf`, `verify_sawww_port`.
- **OCTA303: the ColdFire-only render folds its OTA input gain into the level compensation** (`modules/octa303`). The sample loop's clamp, shift and OTA_IN multiply become one multiply by `S_GCI` (S_GCOMP x OTA_IN >> 12, at the control step); softclip's own clamp is the OTA's limit. About 1.3 us a call less on the unit, and the sound moves by 56-62 dB below the signal without dEVILish (FM through dEVILish diverges, as any change does there). OCTA303 SEAM is unchanged: its DSP half keeps the old path, and `ref303` models the lean path only for a ColdFire-only voice (`LEAN`, set by the module's harness). Gates: `test_octa303` (133), `test_seam_cf`.
- **BLACKPYRAMIDS_303: ties and slides no longer drop now and then** (`modules/blackpyramids-303`, pin `b9cdde7`). On the unit the note after a pattern's first could lose its ties and slide hold: at the pattern wrap a trig missed its queued note, or one note too many was queued, and the oldest-first pairing gave that note the gate of the note before it. Each trig now takes the note queued for the step the sequencer is playing (stale ones dropped), and a trig that arrives while the stepping word reads not-running still takes a note queued for that step within two steps. The ColdFire runtime only; the voice and the DSP are unchanged.
- **CX OSC: a chromatic key held past AMP HOLD ends when it is let go** (reported by yvez; `modules/cxosc`). A CHROMATIC key or MIDI note held longer than the AMP page's HOLD kept the note sounding, as it should, but nothing started the release once the key was up, so the note sounded until the next note or STOP. The engine now looks again every frame while the key is held and releases at REL once it is up. Sequencer trigs were not affected. Gate: `verify_cxosc_port` (a key held past HOLD, a tap shorter than HOLD).
- **WAVE CF: a note after a silence ends on time** (`modules/wavecf`). Since the silent-track saving, a WAVE note that followed a silence held until the next trig whatever the AMP page said, and that trig's note then ended at once: one trig on a 16-step pattern played for a whole pattern, then was silent for one. On the trig's frame the silent path wrote the DSP's held AMP (HOLD INF, REL INF) into the record before WAVE read the AMP page from it for the new note; every call of a frame with a START now takes the full path. Gate: `verify_wavecf_port` (each of three trigs' notes ends before the next).
- **DELAY REST**, **DLPUMP**, **CX OSC**: less ColdFire time every frame, output unchanged. A resting track runs only the dry half of stock's mix loop (two multiplies a sample instead of eight); DLPUMP skips its idle scan while the FX ids and its own state are those of its last pass that changed nothing; CX OSC's "is this track CX" test runs inline. On FORSAM's 303 kit on an MKI, CFIRE 85.3% → 83.3%, stopped 28.1% → 27.1%.
- **OCTA303 SEAM**: a dead note stops costing on the hybrid too. After 16,384 samples with the VCA closed (level 0, not rising) the voice sleeps: the ColdFire runs about 100 instructions a frame instead of about 1,400 and writes a sleep record, and the DSP repeats the chain's last word (about 12 cycles a sample instead of 485..826) and keeps the chain's state for the next note. The record's w1 bit 1 (HOLD) makes the samples before `start` repeat that word, on sleeping frames and on the frame that wakes the voice, so the sleep makes no step. A playing voice costs the DSP about 2 cycles a sample more (it keeps its last word). `ref303.py` models the hybrid (`Track.seam`: no P11, the sleep, the held word), which since v10.1's closing VCA it no longer matched after a dead note; `test_seam_cf.py` is now the module's gate, with the sleep and its wake.
- **acidtrack** (community, MaMarko): adds DELAY REST, PART SRAM and FRAME GUARD, as octabam, octabam-bus and octabam-verbs have them: less ColdFire time every frame (most of its tracks have no stock DELAY on), and a late frame interrupt at START waits out the DSP's stall window.
- **MU-SHRM** (`modules/mushrm`, MaMarko; code by Claude): a per-track FX1/FX2 envelope filter, mono: the Mu-Tron III's photocell (a fast attack, a slow release; SPD 127 is GATE, which also opens and closes the output) moves two TPT state-variable filters set up like the Sherman Filterbank 2's (F2 a HARM step from F1, in parallel or in series; MORF low-pass to band-pass to high-pass; each resonance through a soft clip), with the Sherman's dirt (noise, the switched-capacitor clock that holds the output and leaks into it, an asymmetric saturation). KEY T1–T8 lets another track move the filter through KEYBUS's peak words (MU-SHRM `requires` KEYBUS). On its own id (`0x0b` preferred). At most six on a DSP core, built in: every FX1 and the FX2 of T2, T4, T6, T8; an exact dry pass on the FX2 of T1, T3, T5, T7. `remixes/test/mushrm` gives up DJ EQ and LO-FI (its table in DJ EQ's curve bank). Gate `verify_mushrm` (image stage; dsp_host, bit-exact against its integer model `tools/mushrm/mushrm_ref.py`, which `tools/mushrm/gen_mushrm.py` writes the assembly from). On the owner's MKI in his own image ACIDV103 (26 Nov 2026), every knob doing its work, by ear; the six-per-core guard is not flashed.
- **ATOMIZER** (`modules/atomizer`, MaMarko; code by Claude): a granular delay for FX2 after the Red Panda Particle. Eight modes (delay with density, LFO, reverse, pitch jumps or a random start; pitch with detune, LFO or density), a freeze, and four feedback kinds (recycle, a post delay, ping-pong, slot repeats) with RSPD: a repeat at 1X, half or quarter time at the same pitch, or backwards. STOP lets a frozen sound die away and STOP STOP sets it dry (`stop.s`). Its own id (`0x1e` preferred), 15,779 words of the FX2 slot, 706 cycles a sample at worst, one per DSP core. Beside MODULATION, which detours the same stop-kill site, HOOKS's `stop_kill` bridge chains the two (AtoMizer first, then MODULATION's `mo_kill`). On `remixes/test/atomizer`, in the three stock reverbs' words. Gates: `verify_atomizer` (bit-exact against `atomizer_ref.py`), `verify_atomizer_stop`, and `verify_hooks` for the bridge.
- **REMIX SWITCH: a hang watchdog, a read-twice check, and 96 files in the list** (`modules/remix-switch`, `modules/brain`). After the hash the switcher reads the file again and compares it with the stage; a mismatch loads it again, up to three times, then refuses with `LAST SWITCH: CARD READ`. For a target whose gate carries the `OSWD` mark the chainloader arms the ColdFire watchdog, which the target disarms in its boot; after a watchdog reset the unit stays on the flashed image and BRAIN > REMIXES shows `LAST SWITCH: HUNG`. The list holds 96 `.RMX` files (was 32; a file past the cap went missing with no message). In every remix with REMIX SWITCH.
- **acidtrack: MaMarko's live acid rig, a community remix** (`remixes/community/acidtrack`). Two OCTA-303 tracks with OCTA303 SEAM, dEVILish, DISTORX, VCA160 with KEYBUS, FET76, MODULATION, MORPH, KITS, TRACK PATTERNS, LOAD METER, USB audio out of MASTER, DELAY and VERBERATION in place of the stock reverbs. Listed on the manual's Community Remixes page; the web builder offers it from the next release on, if it passes `make check` in that publish run.
- **CHORDS FACTORY: the keys' octave and CHROMATIC's octave column** (`modules/chords`, Djibdjib). On a MIDI track in trig mode CHORDS a key plays its chord at the keys' octave, 3 at power-up, and FUNC + LEFT / RIGHT steps it as in CHROMATIC. The trig mode box shows CHROMATIC's octave column and the chord's name. Chords on WAVE tracks are wired on the CHORDS side and wait for a WAVE CF that asks for them. The page's band text now fits `CHORDS 16/16`. In `octabam`, `octabam-verbs` and `octabam-bus`. Gate: `verify_chords`.
- **PAGES: a page key offers the press to each client in turn** (`modules/pages`, Djibdjib). A client whose page does not open on the track no longer stops the cycle, so a second client on the same key can open. With one client per key it behaves as before. In `octabam`, `octabam-verbs` and `octabam-bus`.
- **WAVE CF: the engine runs about half the instructions** (`modules/wavecf`). The engine renders a voice at a time, with the envelope and the frame mix at control rate; the oscillator is unchanged. In `octabam`. Gates: `test_wavecf`, `verify_wavecf_port`.
- **PART SRAM and DELAY REST: two ColdFire frame-time savings** (`modules/part-sram`, `modules/delay-rest`). PART SRAM reads the playing Part from fast on-chip memory sixteen times a frame. DELAY REST skips the stock DELAY's work on a track with no DELAY, or with SEND at 0 and echoes faded for 4 seconds; the sound does not change. DELAY REST conflicts with TAPE ECHO. In `octabam`, `octabam-verbs` and `octabam-bus`. Gates: `verify_part_sram`, `verify_delay_rest`.
- **Credits: every module's author** (`tools/site/gen_manual.py`). The manual's Credits page lists the authors of every contributed module, not only those in the release's remixes.
- **WAVE CF: a silent track no longer costs ColdFire time** (`modules/wavecf`). After STOP, once the AMP level had closed, a WAVE track still read its knobs, ran the AMP, the step clock, the engine and the output loop on every frame, about 3 points of the frame interrupt. It now goes silent as OCTA303 does and wakes at its next START. Gates: `test_wavecf`, `verify_wavecf_ui`.
- **OCTA303 and WAVE CF: a track whose note has died no longer costs ColdFire time** (reported by Arcdmd_; `modules/octa303`, `modules/wavecf`). An OCTA-303 note's level stalled about 40 dB down instead of closing, so the whole voice kept running after STOP and on empty patterns, and the idle load crept up with each machine track that had played. A level target below about −54 dB now closes the VCA; once the voice is at its fixed point the track writes that silence for almost nothing until the next note. WAVE no longer runs the stock sample renderer under itself on every frame (OCTA303 already skipped it); the last call of a frame with a START still runs it, so a track set back to FLEX plays. Gates: `test_octa303` (`dormant_after_the_note_dies`, `dormant_wakes_bit_exact`), `test_wavecf`, `verify_octa303_ui`, `verify_wavecf_ui`.
- **FRAME GUARD: a second band, 190 to 330 µs** (reported by Arcdmd_; `modules/frame-guard`). With OCTA-303 or CX OSC playing at START, `octabam-verbs`'s START frame interrupt runs 570 to 615 µs, the next one enters 210 to 250 µs late, past the guard's 190 µs, and the sequencer could hold step 1 until a power-cycle. An entry 190 to 330 µs late now waits until it is 330 µs late, as one 110 to 190 µs late waits until 190. `FG_LHI` and `FG_LHI2` move the two edges for a test build. In `octabam`, `octabam-verbs` and `octabam-bus`. Gate: `verify_frame_guard`.
- **RECORDER LOOP FIX: a recorder buffer recorded once plays on every trig** (#1394, found by repeat98; `modules/recorder-loop-fix`). The seek-bind caves continued the voice on every re-trig of the same recorder buffer, so a buffer recorded once and played again could stay silent once its voice had reached END. Trigs dropped at random under external MIDI clock, or every time on a steady one. Both caves now continue the voice only when the recorder has re-armed since the voice's last bind, as in the self-recording loop; every other re-trig runs stock's code. Gate: the module's reference bytes.
- **SEQ: ARE YOU SURE? asks only about trigs SEQ did not write** (reported by Arcdmd_; `modules/seq`). Every fill re-locked PULS, ROT and CUE, so building a sequence live brought the dialog back before each change. SEQ now remembers the trigs its last TRIG fill left on each audio and MIDI track; while a track's trigs are still exactly those, changing PULS, ROT or CUE and filling again needs no dialog. A trig placed or removed some other way brings the dialog back, and so does the first change after power-up, since the record is not saved. Gates: `verify_seq`, `verify_seq_scenarios`, `verify_seq_midi_edit`.
- **KITS: LOAD KIT and SAVE KIT have a title bar** (reported by newlowfrequency, Tapepusher and Arcdmd_; `modules/kits`). Each list showed its name, `LOAD KIT` or `SAVE KIT`, as a message for 0.8 s when it opened, covering the Kit names; without it the two lists looked the same. The name is now in a title bar above the list, as on the stock sample pool, and the message is gone. In `octabam`, `octabam-verbs` and `octabam-bus`. Gate: `verify_kits`.
- **OCTA303, WAVE CF and CX OSC: the machine limit can count CLYPS loads still waiting** (#1364, with Zac Kyoti; `modules/octa303`, `modules/wavecf`, `modules/cxosc`). A choice in the machine list, or a paste, is refused when the Part now or the Part once CLYPS' waiting loads land would go past a limit; a load waiting for the chosen track itself replaces the choice, so there the Part now alone decides. CLYPS answers through a weak entry, `cl_mc_after` (a0 = Part', d0 = a track → −1, 0 or the signature the track lands with), which its next pin provides; until then nothing changes. Gate: `verify_hooks` (`clyps_after`, each machine alone and all three).
- **KITS: a bank that could load no Kit again loads them** (reported by Arcdmd_; `modules/kits`). A pattern change needs a Part slot that KITS may overwrite. A slot KITS had lost track of, holding a Part no Kit matched, was never overwritten, so a bank where every slot was like that played whatever its slots held on every switch. Clearing a Kit made its slots like that, and so can reloading a bank from its file. Now, when no slot is free, KITS first recognises a slot that still holds a Kit; failing that it saves one slot's Part as a new Kit named `RESCUED` (its unsaved edits go to the edit pool) and loads the Kit asked for. Clearing a Kit keeps its Part in the record, out of the list, so a slot that still holds it unedited stays free. In `octabam`, `octabam-verbs` and `octabam-bus`. Gate: `verify_kits` adopt, rescue, clearfree.
- **KITS: a Kit saved under other parameter ranges is clamped before it plays** (reported by Arcdmd_; `modules/kits`). Stock's Part validator pulls every page byte of a loaded Part inside its parameter's range, but KITS copied a Kit from its library into a Part slot at a pattern change without it. A Kit saved on an older image (VERBERATION's knobs moved on 29 Nov) could reach the engine with a byte outside its range. Its resident slot, clamped at the load, also no longer equalled the Kit, so the slot never counted as free and a switch could play the Kit already there. KITS now runs every Kit through the validator after the project load, and each Kit or edit-pool entry again before it is copied into a slot. In `octabam`, `octabam-verbs` and `octabam-bus`. Gate: `verify_kits` clamp.
- **OCTA303, WAVE CF and CX OSC: a machine track's own tab letter, and a [TRACK] double-tap opens the machine list** (#1364, reported by Zac Kyoti; `modules/hooks`). A machine track is stored as FLEX, so the side columns showed F and a double-tap opened the FLEX slot list. HOOKS' new machine_ui bridge, on with any one of the three machines, draws O, W or C by the track's signature and sends the double-tap through the machines' type routines, so it opens the machine list on the track's machine. In `octabam`, `octabam-verbs`, `octabam-bus` and each machine's own remix. Gates: `verify_hooks` (machine_ui, alone and all three), `verify_wavecf_ui` (`doubletap`).
- **PATTERN MUTE is a BRAIN setting, off by default** (`modules/pattern-mute`). BRAIN > SETTINGS > PATTERN MUTE > ENABLED turns it on, kept on the card for every project. Off, a double press of FUNC does nothing and every mute edit is the project's one mute state, as on stock OS 1.40C; PATTERN-layer mutes stay in `pmute.work` and are not applied until it is turned on again. In `octabam`, `octabam-verbs` and `octabam-bus`. Gate: `verify_pattern_mute` off, hide, show.
- **OCTA303, WAVE CF and CX OSC: a paste keeps the machine limit, and every machine's limit says MACHINE LIMIT** (#1364, reported by Zac Kyoti; `modules/hooks`, `modules/octa303`, `modules/wavecf`, `modules/cxosc`). Copy and paste (and undo) of a whole track, a Part or a FLEX SRC page wrote the machine byte and signature without asking OCTA303 or WAVE CF, so a paste could put a third machine into a Part. HOOKS' new paste_guard bridge takes the five stock stores, on with OCTA303 or WAVE CF even alone, and asks each machine's admit routine (`o3_admit`, `wc_admit`, `fm_admit`) for every signed FLEX track the store would bring; a refusal pastes nothing, keeps the clipboard and shows the message. CX OSC's own guards do this when it is the only machine. Choosing or pasting past a limit now shows `MACHINE LIMIT` for every machine (was `MAX 2 OCTA-303`, `MAX 2 MACHINES` or `CX OSC: 6 MAX`); CLYPS keeps its own wording. In `octabam`, `octabam-verbs` and `octabam-bus`. Gates: `verify_paste_guard` (track, mixed, cx, part, page), `verify_hooks`, `verify_cxosc`.
- **KITS: the edit pool is kept on the card** (#1366, reported by repeat98; `modules/kits`). When all four Part slots of a bank held unsaved edits and a fifth Kit played, the edits KITS moved into its edit pool lived only in RAM and were lost at the next project load or power-up; their Kit came back as saved. The pool now goes to `kitsedit.work` beside `kits.work` (written with it when the pool changed, and on SAVE PROJECT, with a `kitsedit.strd` copy), is read back after an accepted `kits.work`, and RELOAD restores it as it was at the save. Only the entries in use are written. A file whose record size differs (MIDI SCENES in one remix and not the other) is refused and the pool starts empty. In `octabam`, `octabam-verbs` and `octabam-bus`. Gate: `verify_kits` poolsave, poolboot, poolpower.

- **SCALES: the Part scale** (`modules/scales`, `modules/quantizer`, `modules/kits`, `modules/octa303`). One scale and tonic per bank and Part, set with FUNC + encoder F pushed and released on any track (the chooser with an OFF row; F turns the tonic). Every track follows it: SCALE QUANTIZER's PTCH knob, locks and CHROMATIC keys (its `SCALE_AT` accessor answers the Part scale), WAVE, CX OSC and OCTA-303's CHROMATIC keys (OCTA-303's now snap, key 1 the root), the MIDI tracks and CHORDS FACTORY. A MIDI track's ARP SETUP KEY gives it a scale of its own; KEY reads PART while it follows, and the track chooser's FOLLOW PART row puts it back. Beside SCALES, PROJECT > CONTROL > SEQUENCER keeps GLIDE alone. A Kit carries its Part scale. `scales.work` version 3. A project saved before: a MIDI track with a KEY keeps it as its own scale, and every Part takes SCALE QUANTIZER's SCALE and ROOT. In `octabam`, `octabam-verbs` and `octabam-bus`. Gates: `verify_scales` (the Part scale, the chooser's extra rows, the migration from project.work, version 3), `verify_hooks` chrom_pitch.
- **Effect menus: one row order on FX1 and FX2, names in capitals** (`Remix.fx2`, `Remix.name_tag`; `remixes/octabam`, `remixes/octabam-verbs`, `remixes/octabam-bus`). In `octabam` and `octabam-verbs`, both menus list stock's FX1 effects first, then SPECTRUM, CHARACTER and MODULATION (and VIBRATO, TRANSIENT and RESONATOR in `octabam-verbs`, where RESONATOR is FX1 only and so FX1's last row). FX2 then adds its own effects, stock ones first: DELAY, PLATE REV, SPRING REV, DARK REV and SHATTER in `octabam`; DELAY, VERBERATION and SHATTER in `octabam-verbs`. An effect in both menus has the same row in each. `octabam-bus` keeps its rows (FX1: SPECTRUM, CHARACTER and MODULATION; FX2: SEND and DELAY) and changes names only. SPECTRUM, CHARACTER, MODULATION, VERBERATION, SEND, BUSVERB, BUSDELAY and the VERB rows are named in capitals, as stock's effects are, and the three remixes drop the build number from the names (`Spectrum63` is `SPECTRUM`); a build with `NAMETAG=1` puts it back. `Remix.fx2` moves only the rows: every effect keeps its id and its code's place, so saved Parts open with the same effects. Flashed as a local `octabam` build (`OCTABAM F1`): both menus and the names show as described.
- **Seven ColdFire modules in `octabam`, `octabam-verbs` and `octabam-bus`** (`remixes/octabam`, `remixes/octabam-verbs`, `remixes/octabam-bus`): LAZY CHOP with LAZY CHOP TEMPO, LOCK EDIT, ZOOM KEEP and SRC3 KEY (the audio editor), TRACK TRIG MODE (a trig mode per track), and XF CURVE (the crossfader's curve in BRAIN). Each builds beside the rest of each remix with no shared claim; the sample memory the arena leaves is unchanged (11,529 pages); the ROM cave left is 500 B in `octabam`, 104 B in `octabam-verbs` and 668 B in `octabam-bus`. Their module gates now run on all three. TRIG MUTE is not in them: its trig + FUNC takes the trig-held FUNC + knob turn that removes a lock, PLOCKS P2's page-2 locks included (`verify_plocks_p2`). PAGE LOOP is not in them: a TRACK PATTERNS change of a looping track to a shorter pattern leaves the looped page past the pattern's end. `verify_page_loop` gains `tp_other`, `tp_self` and `dj` (PAGE LOOP with TRACK PATTERNS and DIRECT_JUMP_KYOTI), run on `test/page-loop`, which now carries both. The manual gains their pages (`tools/site/gen_manual.py`; `docs/site/mkdocs.yml` nav). Not flashed.
- **KITS: SAVE KIT opens on SAVE ALL KITS** (`modules/kits`; a tester on 0.6.3 found only `001 …` at the top of FUNC+PART and did not know to press UP). SAVE KIT now always opens with the cursor on its top row, SAVE ALL KITS, so FUNC+PART, YES saves every Kit of the bank. To save a single Kit, move DOWN to it; the quick save (FUNC+YES on a Kit) is FUNC+PART, DOWN to the Kit, FUNC+YES. The list no longer opens on the current Part's Kit. In `octabam`, `octabam-verbs` and `octabam-bus`. Gate: `verify_kits` saveopen, save, quick, lclear, lclundo, mkisave, mkiedit, k256save, newproj.
- **VARISPEED: pin `3cec1cf`** (#1337, the follow-up to Zac-Kyoti/octatrack-kyoti-fw#6; `modules/varispeed`). VARI's gate keeps off only the machines the remix carries: `rp_bpm` reads HOOKS' `mc_all_sigs` through a weak symbol, so a track signed by a machine the remix lacks plays as FLEX and can take VARI. `rp_sig` still guards every write, so no signature is written over. Adds the VARISPEED_EMUS reference and puts `rp_bpm` in the frame-path guard. On an image with VARISPEED and without WAVE or OCTA-303, a track of that machine with COMP or DRIV at 4 opens on VARI and its TUNE is set to 64; the WAVE, OCTA-303 and VARISPEED pages say so. In `octabam`, `octabam-verbs` and `octabam-bus`.
- **STEM REC in `octabam`, `octabam-verbs` and `octabam-bus`** (`remixes/octabam`, `remixes/octabam-verbs`, `remixes/octabam-bus`; `modules/stems`). UP + REC opens STEMS in all three published remixes: each track after its fader, MAIN, CUE and the inputs to the card as separate WAV files. STEM REC was left out after the 1 Nov 2026 loader soak, where images with it, MIDI SCALES and RND NAME left 2 to 5 of 32 program changes unapplied; its author, yvesrosius, reports it stable on his MKII after his ColdFire changes, including a long jam recorded with it (a new UNIT evidence entry in `modules/stems/manifest.py`). MIDI SCALES stays out of `octabam` and `octabam-verbs`. STEM REC's 8 MiB ring and its buffers come out of the sample memory the arena leaves (the build report's MEMORY table). Its gates (`verify_card_reader`, `verify_stems`, `verify_stems_menu`) now run on all three. Not flashed.
- **CX OSC in `octabam`, `octabam-verbs` and `octabam-bus`** (`modules/cxosc`). Back in the shipping remixes after #1276 halved the mono renderer under MOD/CAR morph and PWM. PLACE=DRAM so the PLAYBACK page chains beside OCTA303 and leaves the stock DELAY Keep alone. The 1 Nov 2026 USB-audio + continuous clock + program-change stall recipe has not been re-run on this tip (`docs/contributing/FAILURE_MODES.md`). Not flashed.
- **VARISPEED: pin `56e5816`** (#1337, Zac-Kyoti/octatrack-kyoti-fw#6; `modules/varispeed`). The v0.6.2 VARISPEED is back (QUAN at 1/1 on entering VARI, QUAN per Part and in a saved project, a held VARI note's speed through a Part switch, VARI kept through BLKPYRAMD in `test/bp-varispeed`) with the fix: `rp_sig` matches a machine's signature by its shape (two capital letters, the first not `P`, then 1) on any machine type, and VARISPEED neither migrates over nor engages on such a track, so WAVE and the other machines stay chosen. Signing a machine no longer writes VARISPEED's PTCH into the machine's first knob. In `octabam`, `octabam-verbs` and `octabam-bus`.
- **WAVE: STOP STOP ends a note played while stopped** (#1327; `modules/wavecf`). WAVE ended its notes only when the transport went from playing to stopped, so a note played from a trig key with the sequencer stopped (HOLD INF and REL INF) kept sounding through STOP and STOP STOP. `wc_amp` now calls `wcf_kill` while the track's bit is set in stock's kill mask `0x8000184b`, the mask stock's kill pass uses: stop-and-rewind (STOP STOP, `0x400a10fc`) sets it for all eight tracks and a trig of the track clears it. Gate: `verify_wavecf_port.py` `stopstop` (a note from trig 1 while stopped, STOP STOP, a second note; the previous code fails it). In `octabam`.
- **Site and builder version v0.6.3** (`tools/site/release.py`): the tag the web builder's patches are built from. The notes are `.github/releases/v0.6.3.md`.
- **VARISPEED: pin `9b2e35a` again** (#1337, PR #1336; `modules/varispeed`). `e525f92`'s `rp_migrate` (`varispeed_emus.s`) took a machine's signature byte (NEIGHBOR page 1 byte 0, `Part' + 0x2a + 30 * track + 18`) for an older build's park and wrote `0x50` over it; it knew BLACKPYRAMIDS_303's `'O','T',1` only. A WAVE track's `'W','V',1` became `'P','V',1` at the end of the pattern's first cycle and the Part validator showed the track as FLEX. Gone with the revert: QUAN at 1/1 on entering VARI, QUAN per Part and in a saved project, a held VARI note's speed through a Part switch, and VARI kept through BLKPYRAMD in `test/bp-varispeed`. The upstream fix is Zac-Kyoti/octatrack-kyoti-fw#6. In `octabam`, `octabam-verbs` and `octabam-bus`.
- **MODULATION: COMB no longer runs away with LOFI, and STOP, STOP cuts its tail** (#1328; `modules/modulation`; reported by a tester on 0.6.1). LOFI's sample hold sat inside COMB's ring; the Hermite read overshoots a held stair, so the loop's gain passed 1 and COMB's own view (PTCH 64, DCAY +18, BRIT 100) with LOFI 16 to 48 self-oscillated at full scale and never decayed. COMB now applies LOFI to the wet after the line write, as PHSR does: the ring rings exactly as at LOFI 0 and LOFI still crushes what you hear. Every MODE view now sets LOFI to 0, so a MODE change no longer carries LOFI into the next mode. **Stop kill:** `kill.s` detours the stock kill pass's mask test at `0x40004d04` and marks MODE's field 127 on MODULATION's id; the DSP goes dry and clears its lines, 256 words a block, while the mark holds. The site is the 8 bytes before BBD's and VERBERATION's (`0x40004d0c`), so MODULATION shares a remix with either. A saved Part that used COMB with LOFI sounds different (no runaway ring). Gate `verify_modulation` gains COMB LOFI decay checks, a COMB LOFI 24 reference case and `kill` checks. Not flashed.
- **Site and builder version v0.6.2** (`tools/site/release.py`): the tag the web builder's patches are built from. The notes are `.github/releases/v0.6.2.md`.
- **KITS: SAVE ALL KITS and faster list scrolling** (#1330, #1331, PR #1332; `modules/kits`). SAVE KIT's top row is SAVE ALL KITS: the stock Part Save on the current bank's four slots, each into the Kit it holds, then every edit pool entry into its Kit, so no unsaved edit is left to lose at the next project load. The list opens on that row again after it is used, so FUNC+PART, YES is a checkpoint, as stock's Part menu keeps SAVE ALL. In LOAD KIT and SAVE KIT, LEVEL moves 7 rows a detent with FUNC held or LEVEL pushed (stock's sample slot list turns 7 a detent with its encoder pushed); FUNC+UP/DOWN page 4 rows, as before. In `octabam`, `octabam-verbs` and `octabam-bus`. Gate: `verify_kits` saveall, saveallq, saveallre, savepool, fpage, flvl, plvl. Not flashed.
- **KITS: a repeated PTN+FUNC+TRIG paste or clear does it again** (#1315; `modules/kits`). Repeating the paste or clear on the same inactive pattern used to undo it from stock's undo buffer (`0x460bf218`). A stock copy, paste or clear in between refills that buffer, so the "undo" wrote another pattern's trigs and Part into the target. KITS no longer undoes these: a repeat pastes or clears again. The Kit list's own paste and clear undo (FUNC+STOP / FUNC+PLAY with LOAD KIT or SAVE KIT open) keeps its own record and is unchanged. Gate: `verify_kits`'s `inagain` case (was `inundo`). Not flashed.
- **VERBERATION: the stock reverbs' layout** (`modules/verberation`; layout proposed by machinista). The knobs sit where PLATE, SPRING and DARK REV put theirs: page 1 TIME DIFF GATE over HP LP MIX, page 2 TYPE SIZE PRE over MOD RATE GAIN (was AMNT GAIN TIME / DIFF TONE GATE, then MODE LCUT MOD / RATE SIZE PRE). Renamed: AMNT is MIX, TONE is LP, LCUT is HP, MODE is TYPE (not to be read as MOD beside it). GAIN moves to page 2, where MIX sits on page 1. The sound at the same knob values is unchanged; the asm reads each knob from its new slot, and `verify_verberation` lays its knob vectors out in the new order. A Part saved with VERBERATION before this opens with its values on the wrong knobs: re-pick the effect or turn TYPE. VERB PARTS' conversions follow the new defaults. `interlock_scan` treats TYPE as a mode select with views, as MODE.
- **MORPH: AED stops following track changes** (`modules/morph`, PR #1305): the long press's timer cancelled itself with stock's `UNTIMER` from inside its own callback. The tick dispatcher (`0x4003197a`) reads the node's next pointer after the callback returns, `UNTIMER` had cleared it, and the timer list's head became 0: every other pending soft timer was lost. In AED a track key left the page on the previous track's sample and the panel stopped redrawing while the encoders still changed parameters. `lp_untimer` now clears only the slot's callback field. Gate: `tools/morph/test_morph.py` `no_untimer_in_callback` (the previous code fails it). In `octabam`. Port: 10 to 12 missed AED title redraws in 20 track changes with MORPH, 0 without it and with this change. Unit (MKII): about 50 track changes with no freeze on `OCTABAM MFIX`.
- **Site and builder version v0.6.1** (`tools/site/release.py`): the tag the web builder's patches are built from. The notes are `.github/releases/v0.6.1.md`.
- **Site and builder version v0.6** (`tools/site/release.py`): the tag the web builder's patches are built from. The three published remixes are `octabam`, `octabam-verbs` and `octabam-bus`, as at v0.5. The notes are `.github/releases/v0.6.md`; the release candidate `OCTABAM R1` (flashed, main `5f9e1a1c`) is the entry above.
- **USB: USB and DIN MIDI input together** (#1248; `modules/usb`). A USB message arriving between a DIN sender's running-status bytes replaced DIN's running status in the one stock framer both inputs share: after a USB program change, every later DIN data byte parsed as a program change, each a pattern change (the reporter's DAW program changes over USB, with the Octatrack's own MIDI out looped into DIN). The decoder now frames DIN's bytes first, saves the framer's state, parses the USB channel or system common message and puts DIN's state back, half-received message included. Realtime bytes and USB SysEx are unchanged. Gate: `verify_usb_midi_din_mix` (v0.5 fails all four checks); `verify_usbmidi_isr` stubs the framer, whose `rte` unicorn does not run. Not flashed.
- **BROWSE PATH GUARD** (#1258; `modules/browse-path-guard`, new): the sample browser no longer locks up on a file whose full path passes 259 characters. Stock 1.40C built each file's path into 260-byte buffers with an unbounded `strcat` and `sprintf`; a longer path wrote over the browser's LOADING... flag (`0x460e49f4`), so the footer read LOADING... and the browser would not open again until a power cycle, and over its current folder (`0x460e4c00`). Three stock address operands now point at bounded copies; the file shows ERR. The card's 259-character limit itself is unchanged (a slot past it loads as ERROR): a `PATH=` can be at most 260 minus the set name's length. In `octabam`, `octabam-verbs` and `octabam-bus`, and `remixes/test/browse-path-guard`. Gate: `verify_browse_path_guard` (stock fails 14 of its 36 checks). Not flashed.
- **ARR ROW CAP** (#1257; `modules/arr-row-cap`, new): adding a row at END OF ARR. stops at 256 rows with ROW LIMIT REACHED, as an insert anywhere else in the list already does. In stock 1.40C that append had no check: the 257th row was written past the arrangement's 5652-byte working state, over the next arrangement's name, row count and first row, and the next save wrote it into that arrangement's files. A 6-byte detour at `0x4009e50c`. In `octabam`, `octabam-verbs` and `octabam-bus`, and `remixes/test/arr-row-cap`. Gate: `verify_arr_row_cap` (under the port, stock's insert called at 100, 255 and 256 rows; stock fails 3 of its 7 checks). Not flashed.
- **MIDI LOOPBACK in `octabam` and `octabam-verbs`, with MIDI SCENES** (`modules/midi-loopback`, `modules/midi-loopback-scenes`; radiohagen). Press CHAN on a MIDI track's NOTE SETUP for its per-Part DEST: EXT, INT (the Octatrack's own receiver) or BOTH. MIDI SCENES replaces stock's CC loop with its own sender, so with both selected a track's scene CCs went out DIN/USB whatever its DEST. radiohagen's bridge MIDI LOOPBACK SCENES now routes them by the DEST of the Part the scenes are mixing. Its manifest pins `modules/midi-scenes/scenes.s`. New `Module.joins`: the ledger refuses MIDI LOOPBACK with MIDI SCENES unless the bridge is there, and `registry.remix` adds it. `verify_midi_loopback` expects scene CCs before the note-on when MIDI SCENES is linked. Gate: `verify_midi_loopback_scenes`. Not flashed.
- **USB: MIDI pauses in DISK MODE** (#1256; `modules/usb`). With CLOCK SEND on, files copied off the card in USB DISK MODE could come back with their first 4 bytes at a 64 KB boundary replaced by a USB-MIDI clock packet (`0f f8 00 00`), on about 2 % of blocks. Stock's dormant USB-MIDI buffers sit inside the mass-storage read buffer (packets at `0x4ecc8000`, receive at `0x4ecc9000`; the read buffer runs from `0x4ecb8000`), and the module had brought them into use. While the medium is the host's (`0x460bb422`), USB MIDI now queues, encodes and receives nothing; entry flushes EP2 and exit re-primes it. A detour on the medium setter `0x4001eb44`. DIN MIDI is unaffected. Gate: `verify_usb_midi_disk`. Not flashed.
- **SEQ RAND avoids a repeated pitch at a reflected DEPTH edge** (`modules/seq`). If a reflected random step lands on its starting scale degree, it moves one degree toward that edge. The scenario gate checks that RAND moves do not repeat consecutive pitches. The MKI scenario also exercises the `[MIDI]` key-table handler while SEQ is open.
- **FRAME GUARD's lower edge is 110 µs again** (#1173, #1255; `modules/frame-guard`). A late frame interrupt waits when it enters 110 to 190 µs late, as before #1255 moved the edge to 140. Read over USB on a stalled MKII (27 Nov 2026), the stalling entry was 135.6 µs late, below 140, and the 140 µs edge did not hold it. The cost is the one #1255 removed: on an MKI with 8 recorders and 8 voices, each bar start's next entry is 127 to 134 µs late and the guard waits on it, an audible click.
- **VERBERATION: tester feedback** (#1231; `modules/verberation`). **Stop kill:** STOP, STOP now cuts the tail on VERBERATION and on the VERB PLATE, ROOM and HALL rows, as on the stock reverbs. `kill.s` detours the stock kill pass at `0x40004d0c` and marks MODE's field 127 on VERBERATION's ids, and the DSP goes dry and clears its tank and state while the mark holds. It detours the same site as BBD's `kill.s`, so the two cannot share a remix. **AMNT** keeps the dry at unity while the wet rises to full (0 to 64), then fades the dry out (64 to 127); it was Clouds' crossfade. The mode defaults move to keep each mode's balance: AMNT 45 → 35 (ROOM, PLATE), 50 → 41 (HALL), 64 (80S). **PRE** works at every SIZE: 24 samples a step (0 to 69 ms, was 32 a step clamped to the room SIZE leaves, so nothing at SIZE 127), smoothed. Past what SIZE leaves free it takes its room from the long delay. 80S's PRE is 27 (14.7 ms). **MOD and RATE** reach about four times the original at 127 (was twice); 0 to 64 is unchanged. **MODE is the algorithm**, as on SPECTRUM, MODULATION and CHARACTER, not only a preset: ROOM feeds the input diffuser's output into the wet as early reflections (8 to 10 dB more in the first 20 ms than PLATE), HALL swings delay 1 against the long delay, and 80S (was GATED) keys the gate on transients, so it shuts between hits on an input that never goes quiet. Cost 247 → 255 counted cycles a sample, the same in every mode (about 9.1 % a slot; four on a core's FX2 slots beside four MODULATIONs on FX1 is about 94.6 %); 822 words a payload (was 644). A saved Part's AMNT and PRE values now sound different (more dry, shorter predelay). Gate `verify_verberation` gains `amnt`, `kill` and `mode` checks and the new PRE checks. **`octabam-verbs` has one reverb row:** VERB PLATE, ROOM and HALL leave the chooser (`Remix.hidden`; their ids still run VERBERATION's code), and VERB PARTS rewrites a Part's stock reverb id to VERBERATION's with the matching mode's defaults (PLATE REV in PLATE, SPRING REV in ROOM, DARK REV in HALL); the id is the sign, so the page-2 slots 9-and-10 test is gone. `verify_verb_parts` checks the id and all three conversions under the port. The manual leaves out a hidden alias row. Not flashed.
- **TEMPO BUS: scene locks on the bus engines' knobs** (#1221; `modules/tempo-bus`, `modules/scenes-p2`). With scene A or B held, A or B in the TEMPO window sets that scene's lock on the selected delay or reverb parameter, and a push released with no turn removes it; the rows show the held scene's locks. Page 1 is stock's lock byte, written as stock's scene-lock knob handlers write it; page 2 is a SCENES P2 cell, through its new `p2s_op`. Before, the host pages drew only DEL and REV, so no other bus knob could be scene-locked. Fixed with it: SCENE pressed with the window open pushed the scene's input layer over the window's, so a turn wrote a lock on knob A of the hidden page (T1 flat 0) and a push could remove one (`docs/contributing/TRAPS.md#trap-scene-layer`). Gate: `verify_tempo_bus`'s `scenes` boot. Not flashed.
- **SCENES P2: page-2 scene locks from scene B** (`modules/scenes-p2`). With SCENE B held, a turn on an FX1 or FX2 SETUP page 2 wrote no lock: scene B's input layer installs its own knob handler, `0x40052e98`, and only scene A's `0x40053498` was detoured. Both are now. A page-2 lock edit also sets the lock view to the held scene (1 A, 2 B) as stock's editors do; it set A for both. Gate: `verify_scenes_p2`'s `panel` scenario turns a knob with each scene held. Not flashed.

- **KEYBUS publishes each track's block mean square; VCA160's KEY reads it** (`modules/keybus`, `modules/vca160`). KEYBUS's tap takes a second pass over the track's 16 frames and stores the mean of (L² + R²)/2 at X:$37F68 + track, beside the peak at X:$37F60 + track (claims X:$37F60..$37F6F; 17 → 27 words; about 11 cycles a sample a core more). VCA160 drops its own dispatcher tap and its BEAT/COUNT/LAST/LEVEL records at the top of each core's window half, reads KEYBUS's word for KEY T1–T8 and `requires` KEYBUS: it has no hook any more, so it no longer conflicts with SIDECHAIN_COMPRESSOR, KEYBUS or DELAY SERVER (326 → 265 words a payload; the KEY word is bit-identical to the old tap's). In `octabam` and `octabam-verbs` KEYBUS moves to `0x33e55` (the 9 free words after DLCOPY) and the loader to `0x33e70`. `docs/firmware/CHIP.md` gains a row for `mac x0,x0,a x:(r0)+,x0`, the form VCA160's tap ran on the author's unit. Gates: `verify_keybus` checks the mean-square word bit for bit against `vca160_ref.tap()` on every track and both payloads; `verify_vca160` plants KEYBUS's X words (`-xword`).

- **FET76** (`modules/fet76`, MaMarko; code by Claude): a per-track FX1/FX2 insert modelled on the UREI 1176LN FET limiting amplifier: feedback FET gain cell, a fixed threshold driven by INPT, the 4/8/12/20:1 buttons and ALL, 20 to 800 µs attack, a programme-dependent two-capacitor release, LN or BLUE. On its own id (`0x1d` preferred). `remixes/test/fet76` gives up CHORUS, SPATIALIZER, PLATE REV and SPRING REV. Gate `verify_fet76` (dsp_host, bit-exact against its fixed-point model). On the owner's MKI in his own images since 2 Nov 2026 (ACIDV82), mainly on the master track, by ear; the DSP audit's T31, T34 and T11 changes (406 → 401 words, bit-identical in the emulator) are not flashed.
- **Site and builder version v0.5** (`tools/site/release.py`): the tag the web builder's patches are built from. The site and the builder publish three remixes, `octabam`, `octabam-verbs` and `octabam-bus`, each with its own overview page and manual; the builder page has a **Remix** picker. `octabam-verbs` names its image `OCTABAM-VRB <tag>`: `OCTABAM-VERBS` with a two-character tag is 16 characters, one past REMIX SWITCH's 15, so the tag was cut. `octabam` at v0.5 is the `main` composition at the release commit; against v0.4 it gains SCOPE, SCALES, WAVE (ColdFire), CHORDS FACTORY with PAGES, SCREEN, SLOW LFO, BAR LED, REC CS1 SKIP, KEYBUS with SC KEYBUS BRIDGE, FRAME GUARD and REMOTE; EUCLID FILL is renamed SEQ; PATTERN MUTE keeps its state in CS1 and `pmute.work` (#1143), and BRAIN's switch copy is fixed (#1134). Hardware (Sam's MKII, 22 Nov 2026, the three images built from `main` at `382a478b` plus the release commit, booted by REMIX SWITCH from the flashed image, none flashed): `pre-meter`, `pre-transport`, `pre-usb` and `dsp-watch` pass on all three; the 32-program-change soak left 3 of 32 unapplied on `octabam`, 0 on `octabam-verbs` (32 bad DSP records, 1 per transition at the `dear` layouts' load) and 0 on `octabam-bus`. Longer phases ran on the earlier BUILD 05 (`5b991c85`): `octabam` fx01 to fx03, the loader phases, kits, scenes and DIRECT_JUMP; `octabam-verbs` fx01 to fx04, the loader phases, kits, scenes and `djump-off`; `octabam-bus` fx01, kits, scenes and `djump-off`. `mix-soak` did not complete on any. **Known fault in `octabam`:** with MODULATION loaded in T3's block, a program change that puts DARK REV on all 8 tracks, then START, stops the DSP frame count (a power-cycle clears it). Cause not known; the entry is in `docs/contributing/FAILURE_MODES.md` with the frame log, the diagnostic builds and the controls. `octabam-verbs` carries no stock DARK REV and `octabam-bus` no loader; neither was run against it. Module changes that reached `main` after the tested commit (`382a478b`) are in the release without a unit run. In all three remixes: `batch-bugfixes` pin `2cd3109` ([BANK] lights trigless locks that carry a locked parameter), `erase-empty-trigless-locks` pin `2cd3109` (a second `jsr` on the erase store, so MIDI tracks too) and SEQ (RAND is the default phrase; JUMP spacing applies to RAND; RAND spacing is kept at DEPTH edges). In `octabam` and `octabam-verbs`: SHATTER (seven constants load as one-word short immediates; the BRR depth's +1 is a 6-bit immediate). In `octabam-verbs`: TRANSIENT and VIBRATO (the same short-immediate change), and RESONATOR (its default scale is 1).

- **VCA160** (`modules/vca160`, MaMarko; code by Claude): a per-track FX1/FX2 insert modelled on the dbx 160 compressor: the true-RMS detector's single time constant (programme-dependent attack and release), THRS, a ratio from 1:1 through 120:1 to −1:1, OUT, MIX, a HARD or OVER (soft) knee, and KEY: the detector from any track's block mean square, which KEYBUS publishes (VCA160 `requires` KEYBUS). On its own id (`0x1b` preferred). Called dB666 in the author's own images; its BRAIN store id stays `octabam.db666`, so the defaults and templates saved under that name keep applying. `remixes/test/vca160` gives up PLATE REV; `remixes/test/vca160-meter` is the image for its slot cost. Gate `verify_vca160` (dsp_host, bit-exact against its fixed-point model). As dB666 on the owner's MKI in his own images: on EQUALIZER's id from 11 Oct 2026, and on its own id with its own side-chain tap (usually T5 and T6 keyed from T1), by ear, no defect noticed; the DSP audit's T34, T31 and T11 changes and the move of KEY to KEYBUS are not flashed.

- **CX OSC: C28 remix handoff** (`cxosc-core`, built from `f4b11964`, 17 Nov 2026). On an MKII, Ilia reports CX OSC sounds good. The image contains the DEC envelope and startup waveform fixes. The ColdFire emulator booted the image to the RTOS handoff; `verify_cxosc.py` could not run because Unicorn raised an illegal instruction while initializing its M68K engine.

- **Demand loader: one copy a load, a shorter copy loop, a simpler pump** (`modules/dlcopy`, `modules/dlpump`;
  `docs/contributing/DEMAND_LOADER.md`). DLPUMP still sends every load three times. DLCOPY now consumes a repeat
  of the block an entry already holds (BOUND set, the same first word) without copying it again. A load costs one
  copy when its first send arrives whole, and a damaged repeat can no longer unbind resident code. The entry's
  counters still read three received and three published a load. The copy loop is 9 instructions a code word
  instead of 11, and DLCOPY is 138 words instead of 147. The pump reads the ping word once, has one id scan and
  one reverb test, and no longer keeps a core word that was always core B. The build reuses its own helpers;
  that commit alone builds `octabam` and `test/dlspike` byte-identical. Gates: `verify_dlstub` (three new repeat
  checks; the copier before the change fails the damaged-repeat check), `verify_dlwrap`, `verify_dlhook`, and
  `verify_dlload` under the port. `verify_dlload` fails the same 12 checks on `main` with a real project, and
  CI skips it. The first three changes ran on a unit as `OCTABAMS5` (below).
- **New modules in the octabam remixes.** `octabam`, `octabam-bus` and `octabam-verbs` gain CHORDS FACTORY (with PAGES), SCREEN, SLOW LFO, BAR LED and REC CS1 SKIP; `octabam-bus` and `octabam-verbs` gain SCALES, and `octabam-bus` VARISPEED, as `octabam` has them. `octabam-verbs` also gains VIBRATO, TRANSIENT and RESONATOR, resident in the stock reverbs' harvested words beside VERBERATION (559 words left on payload A, 588 on B); FX1 lists 17 rows. octabam has no harvested words (all 14 stock effects stay) and octabam-bus's internal P is 584 words short of VIBRATO alone, so the three are in neither. Each module's own proof is in its README; none has run on a unit in these compositions, and the loader soak has not been run on them. Not flashed.
- **WAVE is a ColdFire machine; the DSP WAVE effect is removed** (#1062; `modules/wavecf`, key `WAVE CF`). A row of the track's machine list: 4 voices over 8 generated frames, no filter. PLAYBACK TUNE FRAM CHRD VOIC SPRD GLID; SETUP VIBR VRAT OCT DETN COMP MODE (CHORD or POLY); notes follow SCALE QUANTIZER's scale; a new track starts as a MAJ chord on 3 voices. The track's AMP page is applied in the engine with the DSP's measured laws, the DSP being held at ATK 0 / HOLD INF / REL INF (its AMP restarts from zero at every START: a click on every note otherwise). A Part holds at most two machines of any kind, OCTA-303 and WAVE together (`MAX 2 MACHINES`; HOOKS `MC_LIMIT`). OCTA303's page resolver, beside another machine, handed nothing on for a track with an empty FLEX slot and clobbered `a1`: fixed. The FX2 effect `wave` (Wave Synth, FX2 id `0x0b`, played by a sine carrier; image 93 on the unit, 3 Oct 2026), its test remix `wave`, `verify_wave` and the manual page are removed (`git show 755a02ac:modules/wave/README.md`). On the unit: builds W1 to W6, 7 Nov 2026 (W5: clicks gone).
- **CHARACTER's KEY reads T1–T8 from KEYBUS** (SELF / T1–T8, `WIDE_STEPPED`; a stored T1 is unchanged). New module KEYBUS (`modules/keybus`, 17 words, one copy for both cores): a hook at the dispatcher's per-track site publishes every track's block peak of |(L + R) / 2| at X:$37F60 + track in the shared window. CHARACTER reads that word, the same read on both cores, so its one window copy in `octabam` serves both. SC KEYBUS BRIDGE (`modules/sc-keybus-bridge`) shares the site with SIDECHAIN_COMPRESSOR's `sctap` while SC is demand-loaded: SC's resident stub runs sctap when SC is loaded, then KEYBUS. The build now plants one bridged stub for both payloads when the bridged module has one window copy. `octabam` and `octabam-verbs` carry KEYBUS and the bridge; in their window KEYBUS takes `0x33e5e` and the loader moves to `0x33e6f`, so block 0's resident words end at `0x33ffe`. `octabam-bus` does not (its payload A region has 5 words free): there T1 comes from the BusDelay host as before and T2–T8 are SELF. Also: `stations.variant` merges its live-on-FX2 flag into a station's own `subst` instead of replacing it. Gates: `verify_keybus` (the tap under dsp_host, both payloads, every track, through SC's bridged stub on `octabam`), `verify_char_keybus` (the read, words planted). `CHARACTER TXTR` is unchanged. Not flashed.
- **VERBERATION replaces GATE VERB** (named STUDIO VERB in #1056; `modules/verberation`, id `0x1a`, so a Part that used GATE VERB opens VERBERATION; `modules/gateverb` is in git history). Fixes carried over from GATE VERB: the smear LFO was bipolar where Clouds' is 0..1, so its reads fed the far end of the tank back into the input (under `dsp_host` one impulse at TIME 120 grew from −56 dB to −11 dB in 11 s; every tail ran long, TIME 64 RT60 4.84 s, now 2.80 s); the gate's 3 ms close is a desk gate's release (−60 dB in about 320 ms, chosen by ear) and a shut gate empties the tank. New: page 2, SIZE (the tank's read taps), LCUT (a high-pass in the tank), MOD and RATE (the modulation), PRE (a predelay in the room SIZE leaves, none at SIZE 127); at their defaults the sound is GATE VERB's after the fixes, exactly. `verify_verberation` gains `runaway`, release, empty-tank, page-2 and predelay checks. Cost 219 → 247 counted cycles a sample, an estimated 8.8 % a slot; GATE VERB's unit reading is out of `slot_costs.json`. New: `tools/harness/verberation_voice.py`, the float voicing sandbox. Not flashed.
- **`octabam-verbs`: octabam with VERBERATION in place of the stock reverbs** (`remixes/octabam-verbs`). VERBERATION gains MODE (ROOM, PLATE, HALL, GATED; MODE DEFAULTS lands the knobs on each voicing, chosen by ear from renders) and its tank is shortened by 0.9 so its ring (14,366 words) ends below `octabam`'s demand-loaded window code at slot offset `0x3820`. PLATE, SPRING and DARK REV leave both choosers and their ids become VERB PLATE, VERB ROOM and VERB HALL: rows that run VERBERATION's one copy of code (new `MenuEntry.dsp_of`) starting in their mode. [VERB PARTS](modules/verb-parts/README.md) converts a Part saved with a stock reverb to its row's defaults as the firmware applies it (`verify_verb_parts`, under the port). No reverb guard is built; DLPUMP's reverb mask leaves out a reverb a carried module replaces; `verify_dlload` checks a guardless remix's case and `OCTABAM_GATE_JOBS` caps its emulators. Not flashed.
- **USB with MIDI OFF: DISK MODE mounts on Windows again** (#1039, reported by yvesrosius). The MSC interface declared one endpoint and two followed, so Windows' USBSTOR failed with Code 10; it now declares two, as stock does. A build-time check over every generated configuration (`descriptors.check_config`) found the audio configurations with MIDI off declaring one interface too few; fixed too, and `verify_usb` expects the corrected counts. Not flashed.

- **Site and builder version v0.4** (`tools/site/release.py`): the tag the web builder's patch is built from. `octabam` v0.4 is the `main` composition at the release commit. Against v0.3 it gains SHATTER and SIDECHAIN_COMPRESSOR (#1021, #1026) and the changes to modules it carries: stock DELAY table read to entry 1023 (#1023), USB MIDI in fix and TX ring (#1029, #1036), OCTA303 two-machine limit (#1008), RECORDER LOOP FIX memo (#1014), PLOCKS P2 empty-file fix (#1010), MUTE_MODES pin bb9bead (#1022), BRAIN UI changes (#993). `remixes/octabam` is `Proof.CHECK`: this composition has not run on a unit.
- **REMIX SWITCH: remixes whose names share their first 12 characters no longer share a `.RMX` file** (#888). `Remix.image_name` (at most 12 characters) sets the name the image and its file carry before the build tag; the Makefile, the build and `tools/web/publish.py` use one rule (`brain.image_name`). 12 remixes had a collision at BUILD 79 and now have their own names (`HOOKS-ALL`, `IO-MC-AB`, `IO-TRK-AB`, `IO-TMC-AB`, `OUT-TRK-MC`, ...); the other 112 names are unchanged. `selftest` refuses two remixes with the same name. `verify_remix_switch` now runs every scenario with a 19-character file name.
- **`octabam`: SHATTER in, demand-loaded** (`remixes/octabam`): FX2 only, 378 words, the fifth demand entry. Its first address is `0x37c10`, in the second block behind CHARACTER's 1,008 words, so no other demand effect starts there. Its other homes are `0x33820`, `0x3b820`, then `0x3f820`, SIDECHAIN_COMPRESSOR's only home, last. DLCOPY moves to `0x33dcb`; the loader stays at `0x33e66`. `verify_dlstub` now looks each stub up by the remix's bound id (`registry.bound`), not the manifest's: with two effects preferring one id (SHATTER and TRANSIENT, both `0x0a`) the one moved off it was rendered through the other's stub, which is why TRANSIENT seemed to fail beside other demand effects. Not run on a unit or under the port.
- **USB MIDI in: a completion between the two ENDPTCOMPLETE reads is decoded** (#1017, reported by xynta). A transfer that completed after `usbmidi_rx.s`'s ISR shim read ENDPTCOMPLETE was cleared undecoded by `usbmidi.s`'s second read, and the next transfer replayed an older one's tail (reporter's paced bench: 500 of 1,000 short transfers lost, 55,888 stale events). A detour at `usb_midi_rx_prime` (`0x4001d184`) decodes it and re-primes the 512-byte dTD; `usbmidi.s` is unchanged. Gate: `verify_usbmidi_late`. Not flashed in this form; the reporter's module form has run on their MKI since 2 Nov.
- **USB MIDI in: ENDPTCOMPLETE is read once** (#1017 follow-up). `usbmidi_rx_isr_shim` handles EP2 OUT and EP2 IN from one read and one write of the bits seen. The hand-over shim, the 64-byte decoder, the `usb_midi_rx_prime` detour and `usbmidi_rx_late` are removed. `verify_usbmidi_isr` replaces `verify_usbmidi_late`. Not run on a unit.
- **USB MIDI out: a burst past 256 bytes is no longer cut** (#1016, reported by xynta, design his). A 4 KB ring of whole messages sits behind the accumulator; `usbmidi_tx_reset` empties both at bus reset, session end and SET_CONFIGURATION. Under the port, 283 CCs sent back to back: 283 arrive in order, `usbmidi_tx_drops` +0 (86 arrived before). `usbmidi.s` and `usbmidi_rx.s` are one unit, `usbmidi.s`, and carry no reference pin. Not run on a unit.

- **`octabam`: SIDECHAIN_COMPRESSOR back** (with SC LOAD METER BRIDGE; out since `433e22e`, 1 Nov). COMPRESSOR's row is the side-chain compressor again, its DSP loaded on demand into the top of T4's FX2 block (the fourth demand entry; DLCOPY moves to `0x33DC3`), `FORM = SHARED`, `PLACE = DRAM`. While its code is not loaded, page 2's KEY reads `--` (DLPUMP's `dl_keyfmt` over sc_cf's `key_fmt`, issue #934) beside the `SC KEY OFF` toasts. The remix's proof is CHECK again: OCTABAMR3's suite ran without SC. Not flashed.

- `octabam-bus` carries OCTA303, MORPH, REC THRESHOLD, BUFFER SAVER, COPY PROJECT, EUCLID FILL and TRACK PATTERNS (FX2 LOCK was in it). `make bus` builds: 52 → 60 DRAM units, runtime append 84,368 → 119,867 B, platform reserve unchanged at 1,707 pages (12,895 left for samples and recorders). FX1 lists only SPECTRUM, CHARACTER and MODULATION: the ten stock effects are given up and the stations' DSP code runs from internal P, so `remixes/octabam-bus` no longer pins window addresses. Port gates not yet run on the new layout; not on a unit.
- `tools/hw/ot_suite.py --lean`: the pre-flight checks and the effect layouts only (no SSCN, SDJ, loader, KITS, scenes, DIRECT_JUMP or soak phases).
- **OCTA303: at most two machines in a Part.** Choosing OCTA-303 for a third shows `MAX 2 OCTA-303` and leaves the track FLEX; a Part loaded with more keeps its first two machines and the Part validator unsigns the rest (they become FLEX). Measured on Sam's MKII, 2 Nov 2026 (meter only, fresh start, ColdFire frame-interrupt share): nothing playing 25.3 %, 2 machines 65.5 %, 4 machines 83.2 %. At about 98 % the panel stops answering while the audio plays. Port: `verify_octa303_ui` select, unsign, validate and the new limit, limit-control and limit-validate scenarios pass; a 4-machine layout renders the 303 code at the 2-machine level (323,648 samples against 317,775, baseline 663,225). Not flashed.
- **Site and builder version v0.3** (`tools/site/release.py`): `octabam` v0.3 is v0.2 plus the KITS list change below (PR #1004).
- **KITS: each list names itself; FUNC+YES in LOAD KIT no longer arms the tracks** (PR #1004, a field report). LOAD KIT and SAVE KIT are both the stock list, which has no title: each now shows `LOAD KIT` / `SAVE KIT` as a message when it opens (drawn over the list's middle row, gone by ~1.9 s under the port). FUNC+YES stays SAVE KIT's quick save; in LOAD KIT it fell through to stock's FUNC+YES (ARM ALL) and now shows `LOAD KIT: NO SAVE` and does nothing else. FUNC+YES now takes a KITS list by its callbacks, not by the last-opened flag, which outlived a close by NO. Under the port only (`verify_kits` lfyes/lfyes0 against the module before, on a fresh project; CI skipped `verify_kits` for want of a project); not flashed.
- **Site and builder version v0.2** (`tools/site/release.py`): the tag the web builder's patches are built from, and the version the site pages and `gen_pages.py` print. `octabam` v0.2 is v0.1 plus VARISPEED, minus FX2 LOCK (PR #1000).
- **`octabam`: VARISPEED in, FX2 LOCK out.** FX2 LOCK made the FX2 chooser's YES close without selecting (it was written for bottleservice's fixed engines); picking an effect on FX2 did nothing. It stays in `octabam-bus`. VARISPEED returns: in the 32-transition loader soak of 2 Nov 2026 on Sam's MKII, `octabam` without it left 3 unapplied (`C0`), with it 4 (`V1`), with VARISPEED, SCOPE, MIDI SCALES and RND NAME 5 (`V4`); `bad 0` throughout; one run per image. STEM REC, SCOPE, MIDI SCALES stays out of `octabam` and `octabam-verbs`. Image `OCTABAMV5` on Sam's MKII, 2 Nov 2026: FX2 picks take effect; loader soak, VARISPEED and the other gates not run on it.
- **Site for v0.1** (`tools/site/release.py`): only `octabam` v0.1 is published. The manual is `Octabam Remix Manual`: one page per module in sections (effects, machines, sequencer, Parts and scenes, MIDI and USB, utilities, fixes, behind the scenes), BRAIN as its own section with a page per part, the controls on each effect's page, no test status and no command lines; the bus and CX OSC Core manuals, the remix chooser and the screenshot-coverage page are gone from the site (the remixes stay in the repository); the module reference is the Feature Directory under More: what is in v0.1 by the manual's sections, then every other module by category. Stock effects read `stock` in the author column. The web builder offers `octabam` only, locked to the `v0.1` tag (patch built at `c02fec6c`, `BUILD=01`, reads `OCTABAM01`); `tools/web/publish.py` builds at a release tag and `--tree` names the checkout.
- **`octabam` 0.1 scope:** TRANSIENT, DISTORX and SIDECHAIN_COMPRESSOR (with SC LOAD METER BRIDGE) are out of `remixes/octabam`; the demand loader carries SPECTRUM, CHARACTER and MODULATION, and COMPRESSOR is stock. CX OSC is out as well: with a host reading the unit's USB audio, a continuous MIDI clock and a program change before START, every image that had it stopped the DSP frame loop within 5 cycles (`OCTABAMS1`, `T3`, `P1`, `Q1`, `Q2` on Sam's MKII, 1 Nov 2026) and none of the images without it did in 20 cycles (`F1`, `L1`, `H1`, `Q3`, `X1`, `Y1`); the mechanism is not established. STEM REC, VARISPEED, SCOPE, MIDI SCALES and RND NAME are out as well: in a loader soak (32 program-change transitions between MODULATION, PLATE REV and BASE) the images with them left 2 to 5 of 32 program changes unapplied (`H1`, `B1`, `C1`, `R2`) and `R1`, with all of them, stopped answering within 3 and 10 transitions, while the images without them applied all 32 (`F1`, `L1`, `A1`, `H2`, `K1`); which of the five do it individually is only known for STEM REC. DLCOPY moves to `0x33DBB` (three demand entries). The modules stay in the repository.
- **CC MAP / CC FEEDBACK** (issue #981): page 2 moves off the pedal CCs. FX2 page 2 is CC 102–107 (was 62–67), FX1 page 2 CC 108–111, 14, 15 (was 68–73). The old range held CC 64 (sustain) to 69 (hold 2): CC FEEDBACK's sweep at every project load sent CC 64 = 127 on channels 1–8, and a Tonverk on that MIDI out held every note, and a keyboard's sustain pedal moved an FX2 knob. Controller presets for page 2 (the BCR2000's, `tools/hw/bcr2000.py`) need the new numbers. `tools/remix/midi_cc.py` lists the CCs no module may map or send. Not flashed: the decode at CC MAP's entry is new; its write paths are image 96's.
- `octabam` carries DISTORX, demand-loaded like SPECTRUM, CHARACTER, MODULATION and TRANSIENT: window `0x3b820` (1,629 words, v10), second home `0x3f820`, on FX1 and FX2. DISTORX moves from `0x05` (`replaces="SPATIALIZER"`) to the free id `0x1b`; stock SPATIALIZER stays in `octabam`. DLCOPY moves to `0x33dd3` and the loader to `0x33e66` (six demand entries of eight words). Builds under `make bus REMIX=octabam`. Not on a unit; slot cost of v10 not read (COSTS.md: v9 9.45 % against a 9.07 % core 0 ceiling).
- DISTORX v10 (`modules/distorx`): the RAT and SD-1 sample loops split into settled (MIX 127, the wet alone), calm (d = 0, the MIX blend) and fading, with a leaner stage; bit for bit v9 in the emulator, static cost 291 → 223 (RAT, settled) and 227 → 181 (SD-1). Not flashed: v9's 9.45 % of core 0 at its dearest is the only unit figure, and `dear` is now MIX 126.
- **USB** (`modules/usb`): less ColdFire time per frame. USB IN writes the
  DSP's block to on-chip SRAM (`0x80007880`) instead of SDRAM through the
  uncached alias, one long load a sample; USB OUT's dTDs are in on-chip
  SRAM (`0x800079c0`), and the producer writes each frame in the stream's
  wire layout straight into the ring (through the alias), the packets sent
  from there: no copy. On Bryan T's MKII (IN ABCD, OUT MAIN CUE, images
  with a frame profiler, 27 Oct 2026): USB's share of the frame interrupt
  about 34 -> 24 us a frame; two 20-minute round-trip soaks, idle and with
  three recorder loops, every click at one latency and every IN/OUT
  counter +0 (on images that also carried the profiler's timer reads,
  which this change does not).
- **USB**: TRACKS with MASTER is refused (build, SETTINGS, cfgsel), at
  Sam's request: the 22-channel combination is gone, and every combination
  polls at 250 us. With TRACKS on, MASTER's channels had never carried
  track 8 (the old producer stored the pair into the next frame's track 8
  field).
- SIDECHAIN_COMPRESSOR (`modules/sidechain-compressor`, `b0d49bf`): on the author's MKI as OCTABAM33 (`remixes/test/sidechain-compressor`, mainos `6cfe4121…`, 26 Oct 2026): KBAS and KWID across their range with MON on and off, MON's switch and its OFF on a project saved with an earlier version, KEY's pressed turn, the MON and KEY fades, all good. The module's proof is now hardware.
- STORE: optional native Part access replaces MIDI PART STATE. Registered clients share edited/playing context lookup, bounded native field writes with dirty/CS1 updates, outgoing snapshots during native replacement and per-Part replacement counters. MIDI Follow, Loopback and Scales integrations use the service; saved bytes are unchanged. Existing STORE selections without these clients gain no Part hooks or snapshot storage. Emulator qualification and limited MKII Part save/reload and power-cycle checks (MFOL29U/FA); broader hardware coverage remains unverified.
- MIDI Follow: per-track RFOL source, FIXED/GRAV/SOURCE register and TRIG/LIVE
  updates. Followers inherit the source's native N1–4 notes and KEY/scale,
  keeping their own rhythm, velocity, note lengths and TRAN. Inherited KEY
  correction follows TRAN, matching stock; KEY is read-only while following.
  Settings belong to the Part. Requires STORE native Part access and EVENTS;
  test remixes only, no standard remix gains it. Linked-code and full-firmware
  emulator checks; on MKII USB MIDI (MFOL30U/FB), seven four-note GRAV LIVE
  followers at 200 BPM / 1× passed ten minutes each in direct and chained
  routing, plus five minutes with eight audio tracks and responsive controls.
  STOP released held notes. Earlier MFOL29U/FA Part save/reload and power-cycle
  checks passed; MKI, DIN output/timing and maximum load remain unverified.
- SIDECHAIN_COMPRESSOR (`modules/sidechain-compressor`, submodule `554ca1c` → `b0d49bf`): KBAS and KWID work in this form. The key-filter table's base came from `lua (r1+$10),r1` after the gain store had already moved r1, so the filters read their coefficients from unrelated P memory: silence, level jumps and squeals on the author's MKI (OCTABAM31, 24 Oct 2026). The table is now the module's `ptable2`, loaded by its own literal as in the standalone image; the image changes in two DSP words per core. MON shows OFF on the left and ON on the right (it stores 2 / 3; `sc_norm` turns any other value OFF, so a COMPRESSOR saved with an earlier version comes up with MON OFF); KEY gets its own step handler (`word_12a`), so a pressed turn moves one position per detent instead of stock's 7; switching MON, or changing KEY while MON is on, fades over 256 samples (was 64). `sc_cf` grows to 698 B. On the author's MKI: the table fix as OCTABAM32 (25 Oct 2026); MON, KEY and the fades in the author's standalone image `140C_SCKD3` (25 Oct 2026), not yet in this form.
- **EVENTS** replaces SEQUENCER EVENTS with separate transport,
  MIDI notification and editor contracts. EUCLID and PLOCKS P2 register as
  consumers. Unused events install no hooks or code; active events use generated
  direct calls. PLOCKS mirrors native trig-undo snapshots so page-two locks
  restore with page one. [Tests on radiohagen's MKII](remixes/test/events-clients/README.md#hardware-results)
  cover controlled trig undo, CONTINUE and sustained audio.

- OCTA303 v7.1 (`modules/octa303`, MaMarko; code by Claude): on an OCTA-303 track, held trig + UP / DOWN moves each held step's TUNE an octave, as the TB-303's UP and DOWN (stock opens the sample-lock list, which a machine without samples has no use for; every other track is unchanged), with a toast naming the note (`C4 +OCT`); a new trigless trig or trigless lock gets the TUNE lock of the note it slides from at once (the previous step with a trig or a slide, else the Part's TUNE), so a slide ties into that note until another is chosen; LFO SETUP names the PLAYBACK destinations TUNE CUT RES ENV DEC ACC (was FLEX's PTCH STRT LEN RATE RTRG RTIM: the modulation was right, the names were not). Five new detours, read from the user's 1.40C: `0x400434d8` (the held-trig layer's UP / DOWN), `0x40060b58` / `0x40060b3e` (the trig keys' press and the release handler's tail), `0x4003bff0` (the LFO PMTR formatter, the site BLACKPYRAMIDS_303 also uses). `test_octa303` 108/108; `tools/octa303/port_o3keys.py` drives the panel under the port. On the owner's MKI as image O3V71 (BUILD A0, `remixes/test/octa303`, 23 Oct 2026): every step of the checklist.
- MORPH (`modules/morph`, MaMarko; code by Claude): a track's scene morph played by itself, A → B → A once every STEPS × x sequencer steps (16 × 8 by default; STEPS 1..64 or the track's length, x 1..16), counted on the sequencer's step word, starting on A; the other tracks keep the crossfader. [TRACK] + [UP] opens a window (STEPS, x, MODE SMOOTH / TRIG HOLD on A, B, C) and arms the held tracks, which start on the step after the track keys are released; [TRACK] + [DOWN] finishes the cycle on A and parks the track there until the crossfader reaches A. The settings and which tracks morph are saved in `morph.work` beside the bank files (`.strd` at SAVE PROJECT, back at RELOAD); MORPH is STORE's client 4, a bad file is listed and never written over. Inspired by the Korg Electribe's Motion Sequence. Conflicts with REC_TRIG_MUTE (both rewrite the [TRACK]-layer table). `remixes/test/morph`; gates `test_morph` (source simulator) and `port_morph` (port). On the owner's MKI as image MRPPR1 (BUILD 98, `remixes/test/morph`, 23 Oct 2026): the window, the start on the release, x to 16 and 41.625, the settings and the morphing tracks kept through SAVE PROJECT and a power cycle, RELOAD back to the saved copy, another project on the defaults; before, inside aCiDtRacK (ACIDV74MP, 22 Oct): several tracks at once, SMOOTH and TRIG HOLD.
- `octabam-core`: USB IN is selectable (default OFF), no longer pinned. The 29-word inject goes above payload A's code through `DspSection.tail`. The platform reserve is unchanged at 1,707 pages (12,895 left for samples); the tail's 167,318 B pre-boot region fits inside it. Two build fixes it needed: the pre-boot table's entries now precede the runtime's blob in the loader (a 79,748 B runtime put `pretable` out of the 16-bit PC-relative reach of `lea`), and the first platform link assembles the loader with the pre-boot code (REMIX SWITCH's `osw_resume` and `osw_chain` sit after it, and moved between the two links). Under the port only; not on a unit in this remix.
- DSP tail placement (`DspSection.tail`): where a remix keeps all fourteen stock effects, so nothing is harvested, a tail section goes above the payload's code (payload A `P:$1fdf..$1fff`, 33 words) in a load record of its own. The build splices the record into a copy of the payload, ships the copy as a pre-boot payload of octabam's loader into a DRAM region (167,318 B for payload A, 28 sample pages), and pokes the DSP boot's upload pointer at it, ANALOG BD's route (Sam B, #854); stock bytes and payload B do not move. A remix with a donor region places the section there as before, so no remix that built before changes. USB's RX inject is the one user: `remixes/test/usb-io-stock14` carries USB IN on all fourteen effects, and `verify_usb_in` passes under the port. On Bryan T's MKII (OCTABAM4, 22 Oct 2026) `tools/hw/usb_in_tones.py` reads the same as with the inject in a donor region, so the chip runs code at `P:$1fdf..$1fff`. Refhash: 24 configurations bit-identical.
- USB IN: the DSP inject (`modules/usb/rx_inject.asm`) is 29 words on payload A, was 39, and runs 9 instructions a sample in its loop, was 15 (ABCD: 304 a frame, was 496). Each sample is joined from its two host-port halfwords with one `insert` instead of shift, mask and add, the stores walk `(r1)+` instead of a displaced store, and one outer `do #2` runs both passes over the same loop (no `bsr`, `X:$202` read once). Bit-exact against the previous inject in the emulator over every IN value, both banks and all nine RX blocks (5,000 random frame-head states, stale bytes included), and `verify_usb_in` passes. On Bryan T's MKII (`usb-io-main-cue-abcd`, OCTABAM1 against OCTABAM2 from main, 21 Oct 2026) the new `tools/hw/usb_in_tones.py` reads the same for both: each input at unity on its own side, the rest within rounding. It also found a DC offset on MAIN R (about -410 LSB) with either inject while the host sends zeros; its source is not read.
- DISTORX (`modules/distorx`, MaMarko; code by Claude): the BOSS SD-1, the Pro Co RAT and the Turbo RAT in one FX1/FX2 insert, each modelled from its part values; MODE picks the pedal (OFF, the default, runs nothing) with a 2.9 ms fade through the dry signal at every change. On SPATIALIZER's id `0x05` (`replaces="SPATIALIZER"`); a conflict with SHATTER (both per-track dirt inserts). `remixes/test/distorx` gives up SPATIALIZER, CHORUS, PLATE REV and SPRING REV (its 1,586 words in one run; DARK REV stays). Gate `verify_distorx` (dsp_host, bit-exact against its model). On the owner's MKI as image DTXPR3 (BUILD 96, on `0x05`, 22 Oct 2026): T1 for more than four minutes with four DISTORX at once over both cores, no clicks; before, as DTXPR1 (on `0x0a`, 21 Oct): every knob in every MODE, an LFO, a scene, save and reload.
- DEVILISH (`modules/devilish`, MaMarko; code by Claude): Robin Whittle's Devil Fish mods for OCTA-303 tracks, an FX on PHASER's id `0x10` (`replaces="PHASER"`) whose twelve knobs the OCTA303 voice reads; its DSP half is a pass-through. OCTA303 now reads dEVILish's page 1 from the DSP voice record (locks, scenes and LFOs applied), so an LFO on a dEVILish knob reaches the 303 (before, the voice morphed the lane bytes itself and no LFO reached it). `remixes/test/devilish` gives up PHASER. The build: a remix whose descriptor clones' bytes pack past the sized platform reserve is built again a page bigger (OCTA303 + DEVILISH ended 74 B over; every other build unchanged, refhash 24/24). On the owner's MKI as image DEVPR2 (BUILD 93, 22 Oct 2026): every knob, an LFO, a scene, a lock, save and reload.
- BLACKPYRAMIDS_303 (`modules/blackpyramids-303`, submodule `5af46f8` → `b0530d3`): the voice recalibrated on the TB-303's own circuit (Roland's service notes, the x0xb0x schematics, Robin Whittle's notes) and fitted against Din Sync's recordings of a real TB-303, every behaviour chosen by the author's ear. The couplings around the filter where the circuit has them (0.7 Hz in, 55 Hz in the resonance loop, 110 Hz out); the filter closes to 70 Hz; the 303's accent sweep capacitor (accents in a row stack into its rising sweep); the 303's accent and VCA decays; CUT on the real 303's range on 0–100 and one octave beyond on 101–127 (the top of RES eased there); RES and ACC on the real 303's range, spaced so every step does as much; GATE and SLID default to the 303's; loudness steadier across CUT; 3 dB more into the VOL drive, ramped from VOL 65, and a click-free VOL 64 / 65 crossing. Data and ColdFire words only: the DSP code and its cycles are unchanged, its constant (X) words carry the new couplings and cutoff table. The runtime grows from 32,364 B to 39,736 B; detours and pokes are unchanged. On the author's MKI, 21 Oct 2026: the standalone image and this octabam form (`remixes/test/blackpyramids-303`), all good.
- SYNTH MACHINE: a `PLACE` setting (`timhastie.synth`; DRAM, the default, links the page into the platform runtime; CAVE is the author's bytes). The cave at `0x400d24d0` sits where the stock DELAY reads past its coefficient table, so a remix with SYNTH MACHINE computes a different DELAY at slow tempo and long TIME (issue #771: `verify_tapeecho_cpu` failed in `octabam-experimental`). The stock DELAY now keeps `0x400d24d0..0x400d24df` (`stock.py`): a remix that lists DELAY refuses a module writing there, so SYNTH MACHINE with CAVE is refused beside it. With DRAM the TAPE ECHO + SYNTH MACHINE remix passes, and the synth pages render pixel for pixel as the cave form's (port). No shipping remix carries SYNTH MACHINE; `octatrick` and the `cfmeter` test remixes now build with the DRAM page. Not on a unit.
- BUFFER SAVER: PROJECT > SAVE TO NEW asks SAVE SAMPLES? too (it saved without the takes; found on Chupitnik's MKII, 17 Oct); stock's copy then carries them into the new project (port: PROJ DIR and AUD POOL). The take hook moved from `0x400069d6` to `0x400069e4`, so REC THRESHOLD's gate passes in a remix with both. `verify_buffer_saver` is six short boots. README: after a power cycle nothing is offered (the buffers do not survive it); how RELOAD (port), SYNC TO CARD and EXPORT TO SET (read) behave; the merged head as flashed.
- BLACKPYRAMIDS_303 (`modules/blackpyramids-303`, submodule `7d9e121` → `5af46f8`): BLKPYRAMD keeps its knobs when the track switches to another machine and back, as every stock machine does; before, coming back reset them to the defaults. The knobs live in FLEX's bytes while the track is the machine, so on leaving they are now kept in NEIGHBOR's unused bytes (FLEX's own values go back as before). SRC SETUP's BLKPYRAMD row on another machine's track shows and edits those kept values; it used to write FLEX's SETUP bytes. The runtime grows from 31,512 B to 32,364 B. This octabam form was flashed on the author's MKI (19 Oct 2026): every check passes.
- BRAIN: USB's IN refusal ("IN NEEDS AN OUTPUT STREAM") works. `usb_pair_ok` compared the settings' keys with 1-5 where `modules/usb/manifest.py` numbers them 7-11, found none, and allowed every change; IN went to AB with TRACKS, MAIN, CUE and MASTER all OFF (emulator, 19 Oct 2026). `verify_brain` now drives the sequence from the panel. Port only, not flashed.
- PLOCKS: releasing a held trig after editing an FX page-two lock keeps the new lock; a later bare trig tap still clears it. The editor now mirrors the native edited flag and pending-tap reset. Hardware tested by radiohagen on an Octatrack MKII (Core, 17 Oct 2026; source `b6a9d17`, local build label `OCTABAMP4`): hold/edit/release/rehold, FX SETUP display and stock-like hold timing checks passed. Numeric timing and Bus/Inserts checks remain emulator evidence.
- BUFFER SAVER (`modules/buffer-saver`, Chupitnik): SAVE PROJECT (PROJECT > SAVE and FUNC + PROJ) asks SAVE SAMPLES? when a recorder buffer holds a take not yet saved. YES saves each such buffer under stock's name `R<n>-YYMMDD-HHMM` (`-2`, `-3` … when taken, never an overwrite), assigned to itself through stock's own save-and-assign (SAVE ALL RECORDINGS' mode 2), then saves the project; NO saves as stock. `remixes/test/buffer-saver`; gate `verify_buffer_saver` (port). On a unit, images AUTOSAVE1 and AUTOSAVE2 below.
- VOCODER 0.2 (`modules/vocoder`, Ignorato, #784): page 1 NOTE, BEND, GEND, WHSP, DRY, CONS; page 2 MODE, SCAL, GLDE, RANG, KEY; LEVL removed (the track's AMP sets the level). BEND is ±12 semitones on NOTE (RANG: 6, 12 or 24); GEND scales the formants; WHSP blends the carrier to white noise; SCAL and KEY snap NOTE to a scale; GLDE glides; GEND, WHSP, DRY and CONS follow their knobs over about 8 ms. Value 0 of each new select renders bit for bit as 0.1. VOCODER now runs on FX2 of T2, T4, T6 and T8 (0.1: T2, T3, T6, T7); on T3 and T7 it passes dry. A Part saved under 0.1 needs `tools/hw/ot_project.py stamp-defaults <project> vocoder` before it plays. `remixes/test/vocoder-usb` added. Heard on Ignorato's MKII (OCTABAM27, 18 Oct 2026).
- Arena: PURGE SAMPLES froze the unit in every remix with a DRAM reservation. `tools/remix/arena.py` moved `cmpal #0x40a955e0` at `0x400254f8` with the arena base, but it ends PURGE's walk over the 16 banks (their end is the stock base only by layout), so the walk ran off the end of RAM. That site stays stock now (27 words rewritten, was 28), and `pokes()` asserts it is never listed. Seen on Chupitnik's MKII (image AUTOSAVE1); the port: stock and the fixed image leave the walk at `0x40025502`, the old image ran on to `0x69f72010`; fixed on the unit (AUTOSAVE2, PURGE finishes, 16 Oct).
- BLACKPYRAMIDS_303 (`modules/blackpyramids-303`, Zac Kyoti, submodule at `7d9e121`): BLKPYRAMD, a TB-303 voice (Robin Schmidt's Open303 on the DSP56300) as a track machine, one per DSP core, played by the sequencer (notes, accents, slides, ties), the chromatic keys and MIDI. One DRAM unit (the author's runtime, `reference` byte for byte), 44 detours, 7 pokes, the FLEX renderer slot, and its DSP voice over SPRING REV's words. Its remix gives up SPRING REV and carries no other DSP module (`remixes/test/blackpyramids-303`). The author's standalone images run on their MKI (14–16 Oct); this form is not flashed.
- Build: `Module.dsp_source` names a module's DSP integrate step, called last in `build_bus.py` where the ANALOG BD hook was hard-wired. ANALOG BD declares `tools/build/ab_image.py` through it and builds identical (`remixes/test/analog-bassdrum`: `ece7075f` before and after). The build refuses two source machines in one remix.

- Removed REPITCH_REPEAT98_KYOTI (`modules/repitch-repeat98-kyoti/`, its submodule mount and `remixes/test/repitch-repeat98-kyoti/`) at its author's request; `octabam-inserts` no longer carries it. Its ColdFire core started from repeat98's REPITCH, and its author is rewriting it without that code.
- GATE VERB (`modules/gateverb`): a gated plate reverb for FX2 on PLATE REV's id, built on the reverb stage of Mutable Instruments Clouds (Emilie Gillet), ported to fixed point. Six knobs: AMNT GAIN TIME DIFF TONE GATE (the gate is new: hold 52 to 784 ms after the input falls quiet, then a 3 ms close; the tank keeps ringing). One FX2 slot per instance; in `octabam-inserts`. Under `dsp_host` only: a float model agrees to 58 dB (63 dB with the gate), the gate closes to exact silence, no write outside its 16,120-word ring. Not heard, not on a unit.
- Stations: a `SLOTS` build setting on SPECTRUM, CHARACTER and MODULATION (`FX1`, the default, or `FX1+FX2`); `FX1+FX2` runs an FX2 instance live and lists the FX2 row. `tools/verify/verify_stations_fx2.py` (remix `stations-fx2`) renders FX2 against FX1, bit for bit. CHARACTER is a bus reader (`Harness.bus_reader`), not a client: a remix with CHARACTER and no server uses fallback NONE with no SEND, and the build turns its KEY = T1 into SELF there. `octabam-inserts`: stations on both menus, the stock DELAY, no SEND.
- Removed `remixes/test/brain` and the example image templates `templates/amp-short.json` and `templates/midi-drums.json`. `verify_brain` and `verify_loadmeter` default to `octabam-bus`; `verify_brain` skips its image-template checks on a remix with no `templates`.
- Remixes: `octabam-bus` and `octabam-inserts` (the core ColdFire modules with the bus, and with the inserts; port gates only, not flashed). `bottleservice` and `ok-ms` retired. `octatrick`, `analog-bassdrum` and `wave` moved to `remixes/test/` with their selections.
- Ledger: LOAD METER (declared range `X:0x37F10..0x37F2F`, no FX2 buffers) no longer refuses the FX2 rows of the buffered stock effects. Measured under the port, none writes at or above `0x37F00` (highest in the slot: DARK REV `0x37DA2`; `docs/firmware/DSP.md` section 5, `stock.SLOT_EXTENT`). A module with no declared range (SEND) still refuses them.
- Removed repeat98's REPITCH module (`modules/repitch/`) and `remixes/test/repitch/`; REPITCH_REPEAT98_KYOTI is the repitch. `remixes/test/mods` no longer carries a repitch. `docs/firmware/REPITCH.md` (stock facts) and the `verify_repitch*` fixtures stay.
- Build: a selected module whose menu entry is `stock_dsp` keeps the stock effect it replaces out of the harvest (`stock.harvested`). SIDECHAIN_COMPRESSOR with COMPRESSOR on neither chooser wrote over its own `scdet` hook and the build refused. No existing remix changes (refhash 24/24; `sidechain-compressor` and `kyoti-mute-sidechain` list COMPRESSOR and build identical).
- BRAIN: TOOLS > MIDI MONITOR (the last three messages, live) and TOOLS > LOAD (the frame interrupt's share, live; FUNC + LEVEL push on an MKII); LOAD METER (new) measures it (11 Oct, port: `verify_brain`).
- BRAIN: SETTINGS list (PROJ, BRAIN, SETTINGS) with card-stored settings, a run-time value table and `remix.brain.read_macro` for modules; MIDI LOG and DEFAULTS are BRAIN's first two settings. Measured under the port only.
- BRAIN: project pair (`brain.work`/`brain.strd` in the project folder), the project record written at SAVE PROJECT and compared at each load, TOOLS > PROJECT CHECK. Measured under the port only.
- Analog BD: engine selection now lives only in the pool-style browser; the
  former SRC SETUP MODEL control and its encoder editing path are removed.
  Both source outputs are 12.04 dB louder than the 29 September revision,
  with matching default hit energy (within 0.03 dB over 500 ms) and default
  peaks of −7.31/−1.59 dBFS for 808/909. The post-desk gains preserve every
  internal state; 909 overloads limit at full scale. The 808 uses the same
  three output instructions; the 909 adds four instructions per sample.

Remixes
- `remixes/test/rec-threshold`: REC THRESHOLD on the stock effects (11-14 Oct, THR1 to THR9 above).
- `remixes/test/brain`: bottleservice + BRAIN (7 Oct, port only).
- Every remix that carried a USB AUDIO OUT or IN variant selects USB AUDIO OUT / USB AUDIO IN and pins LAYOUT / INPUTS; each image byte-identical to before (6 Oct, `make identity`).
- KITS replaces OCTAKIT, SCENES KITS, SCENES P2 KITS and KITS RELOAD in bottleservice, ok-ms, mods and character-txtr; mods also carries DIRECT_JUMP_KYOTI and RELOAD_FROM_PROJECT; `remixes/test/octakit` removed, `remixes/test/kits` added (6 Oct, port only).
- `usb-out-tracks-post`: stock + USB MIDI + USB AUDIO OUT TRACKS POST (5 Oct).
- bottleservice takes the computer's stereo output onto inputs C/D (USB AUDIO IN CD + USB CROSSBAR); USB AUDIO OUT MASTER polls every 250 µs (28 Sep). Both IN modules out again on 4 Oct (#575, image A0 below).
- bottleservice keeps the stock DELAY's FX2 chooser row; `BUILD` tags past 99 are a letter and a digit (`A0` = 100) (4 Oct, #576).
- `stems`: STEM REC on the stock effects; STEMS1 listed STEM REC alone and drew a one-row FX2 chooser (1 Oct).
- Twelve `usb-io-<out>-<in>` test remixes and `usb-out-main`; USB remixes named by direction (`usb-full` → `usb-out-tracks`, `usb-lean` → `usb-out-tracks-main-cue`, `usb-master` → `usb-out-master`, `usb-mc` → `usb-out-main-cue`) (28 Sep).
- `remixes/test/` holds the one-module carriers; `mods` moved there, `restock` removed (28–30 Sep).
- `octatrick` carries SYNTH MACHINE, SCALE QUANTIZER, DIRECT JUMP, TUNER, USB MIDI, USB AUDIO OUT TRACKS MAIN CUE and USB AUDIO IN ABCD + USB CROSSBAR on the stock effects less SPATIALIZER (its payload-A words hold the IN inject); `octatrick-usb` folded into it and removed (Tim Hastie, 29 Sep, #526).
- `remixes/test/scenes-midisc`: MIDI SCENES + KITS + SCENES P2 + PLOCKS P2 on the stock effects (10 Oct, port only).
- bottleservice carries PLOCKS P2 (3 Oct, #555).
- Removed: `bamsep26` (bottleservice is its superset), `mutables`, `nimbus`, `hello`, `hello-dram` (27 Sep).

Modules
- SCENES P2: page-2 scene locks move from the 144-byte pool at Part `+0x17a2` (stock's LFO designs of MIDI tracks 2–8) to bytes 30 and 31 of the stock scene block, eight a scene; stock scene copy, paste, undo and clear carry them; builds beside MIDI SCENES. Locks saved by earlier images are not read (10 Oct, port only).
- STEM REC: MAIN MENU > STEMS records every track to the card while the sequencer plays, one 16-bit stereo file per track, streamed, up to 60 min (Yves Rosius, 26-30 Sep).
- STEM REC, piece 5: every track after its fader (its share of MAIN, from core 0's own gain arithmetic redone in the frame hook), MAIN, CUE and the inputs AB/CD as sources (stereo or mono), 24-bit files, an 8 MiB ring; the menu's labels keep moving when the card falls behind (Yves Rosius, 1-4 Oct).
- BRAIN (new): the settings store on the unit (`docs/specs/BRAIN.md`): card-wide knob defaults from `BRAIN/card.work` at each project load (MODE views through MODE DEFAULTS), SAVE AS DEFAULT and CLEAR DEFAULT in a BRAIN MAIN MENU category as engine-task jobs, `card.strd` at SAVE PROJECT (6-7 Oct, port: `verify_brain`).
- USB AUDIO OUT (LAYOUT) and USB AUDIO IN (INPUTS) replace the five `usb-audio-out-*` and three `usb-audio-in-*` modules: a build-time setting chooses the code (`Module.variant`) (6 Oct); USB AUDIO OUT TRACKS POST became its sixth LAYOUT (8 Oct).
- BRAIN: WRITE DEBUG LOG writes the last 256 MIDI messages, each with the sync flags and the playing and next pattern after its handler ran, to `/BRAIN/debug.txt` (7 Oct, image B1).
- REMIX SWITCH (sanderlegit's OS SWITCH, PR #542, renamed): MAIN MENU > BRAIN > REMIXES lists the `.RMX` images in `/BRAIN/REMIXES/`, each named `<REMIX> <BUILD>`, and boots one without writing the flash; every remix with BRAIN carries it; PR #542's power-on picker is left out. Its DSP park sits in stock's dead interrupt vectors (`DspSection.pins`, `verify_dspvectors`), its chainloader in octabam's loader (`Linked.loader`). BOOT TRACE (sanderlegit) is its boot-stage probe. `make rmx`, `make rmx-stock`; `make image` writes the `.RMX` (8 Oct, port: `verify_remixswitch`; on an MKII as OS SWITCH, its own category, 29-30 Sep; under BRAIN as image B2, a switch on an MKII, 8 Oct).
- BRAIN: the page shortcut (hold a page key + FUNC: SAVE AS DEFAULT, CLEAR DEFAULT, SAVE/LOAD/DELETE TEMPLATE over the page), FX templates as records in `card.work` applied through the stock writers, and a boot screen (a brain over OCTABAM, PIRATE FLAG's frame hook) (10 Oct, port: `verify_brain`).
- BRAIN's pane: DEFAULTS, REMIXES and TOOLS sub-lists, each a row array BRAIN's list descriptor is repointed at (the stock menu engine has two levels) (8 Oct).
- KITS (new): 256 Kits per project through the stock Part slots: each pattern's Kit is copied into a slot nothing plays before the pattern is scheduled; LOAD/SAVE KIT on the stock list menu with Octakit's key map, UNDO KIT, list copy/paste/clear/undo, AUTOSAVE and KEEP LEVELS, the pattern clipboard carrying the Kit, FUNC+PASTE+PART, PTN+FUNC+RIGHT, PTN+FUNC+TRIG; kits.work/kits.strd, migration of the stock Parts, import of Octakit's kits3a/b.work; no `illegal` (6 Oct, port: `verify_kits`, 89 checks; on the unit in image A6).
- OCTAKIT, SCENES KITS, SCENES P2 KITS, KITS RELOAD removed, with the build's Runtime/ArenaReserve machinery (every other remix's image and report bit-identical; refhash 24/24); TEMPO BUS and MODE DEFAULTS no longer push Octakit's token (6 Oct).
- USB AUDIO OUT TRACKS POST: the sixteen track channels after each track's own MAIN gain (LEVEL, mute, solo, XLV, core 0's 16-sample ramp; MAIN_LEVEL left out), `USB_LAYOUT = 5` of the shared source; every other layout byte-identical (5 Oct; on a MKII as P3, below; streaming cost +2.8 µs a frame over OUT TRACKS on the unit, the no-host cost not measured; MASTER TRACK checked under the port only).
- OCTAKIT: patch 0002, a track button within ~250 ms of a queued pattern change ran her Part-refresh writer into its context fatal (BUSY during the handoff; ems-octakit#5's setting); on BUSY the writer now runs stock unwrapped (5 Oct, port-measured).
- USB AUDIO OUT (every layout): the producer runs only while the host asks for the stream, with the 64-slot start cushion zeroed at the first produced block (5 Oct, port only); Bryan T measured the always-on producer at 13–25 µs of frame interrupt per frame with no host.
- USB AUDIO IN (AB, CD, ABCD): the per-frame transfer to core 0 stops once a block with word 0 = 0 has landed while the stream is closed (5 Oct, port only).
- USB AUDIO IN AB / CD / ABCD: host channels onto the inputs, the inject a placed DSP section behind a ledger-checked hook (`schema.DspHook`) (28 Sep).
- USB CROSSBAR: the SCM/XBS setting that cured lost packet tails, written at USB controller init (28 Sep).
- USB AUDIO OUT MAIN: MAIN L/R alone every 250 µs (28 Sep).
- USB AUDIO OUT TRACKS MAIN CUE writes MAIN/CUE one block behind the tracks' slot; `verify_usb_align` reads 0 lag under the port (28 Sep).
- USB AUDIO OUT: consumer anchored at the host's first EP3 IN poll (28 Sep, #514); proportional servo, targets 64/96 frames, ~3.6 ms round trip (Bryan T, 30 Sep, #518).
- USB AUDIO OUT TRACKS MAIN CUE / OUT MAIN CUE: CUE written two blocks later while MASTER TRACK is on, where the mixdown's master path had it 32 samples ahead of MAIN (Bryan T, 29 Sep, #533).
- CC FEEDBACK: the OT transmits a CC for every live knob byte that changes, page 1 as CC 16-45, page 2 as 62-73 (28 Sep).
- SCENES P2: the page-2 editor-entry detours displace eight bytes; at twelve every page-2 turn under Octakit halted (28 Sep, port).
- Character: KEY (SELF / T1) and KLVL on page 2, the compressor keyed from T1's level (29 Sep, #521); 355 → 241 static cycles/sample, bit-identical (27 Sep).
- Spectrum: MODE is LADR SEM ISO VOWL; SEM's SHPE sweeps LP → BP → HP; saved parts: `ot_project.py remap-slot <project> SPECTRUM MODE 2:1,3:2,4:3` (27 Sep).
- BusVerb: tank loop stores each line's output into its Hadamard slot through r4, 1,090 → 1,064 static cycles/sample, bit-identical (commit `7e0a236a`, `modules/busverb/README.md`; 5 Oct).
- FX2 LOCK: the FX2 chooser cannot change a track's effect; YES's key-table entry points at NO's handler (bottleservice; 4 Oct, #579; image A1).
- Character, Spectrum: the per-block decode is skipped for inactive modes; the static per-sample cycle count is unchanged (5 Oct, #607).
- BusVerb: wet feedback limiter at −2 dBFS (0 railed samples at a 0 dBFS send, was 7,463 / 11,762); slot pass and parallel-move folding, 1,166 → 1,090 static cycles/sample (27 Sep).
- Modulation: LINE 404 → 354, PHSR 394 → 298, COMB 339 → 329 words/sample; four beside the reverb priced inside the budget (27 Sep).
- PLOCKS P2: parameter locks on FX1/FX2 page 2, held trigs + a knob on the SETUP page; trig and pattern operations carry them, `p2lkNN.work` / `.strd` save them, a sparse copy in CS1 keeps the current bank's over a power-off (2–3 Oct, #549, #550, port-gated). `ot_emu --cs1-in` / `--no-post` model a power cycle (#550).
- CF METER: ColdFire frame-interrupt and idle time read out as audio on T8 (probe, 27 Sep).
- Removed: WarpFold, Ripple, Rungs, Streamz, BodeShift, NIMBUS, HELLO WORLD, HELLO DRAM; their FX2 ids return to stock's entries (27 Sep).
- Octatrick 2.9: `timhastie/octatrick-modules` `v9.1` → `v2.9` (`525f4b1`): MIDI IN, chord recording with inversions, LEG modes, sample-track glide, step transpose, SCALE / GLIDE in battery RAM (2.8); ROOT, the quantizer as a DRAM unit (ROM 3,319 → 243 B), FINE 0c on a new synth track, no limiter, the engine owns the AMP envelope, `po_retrig`, the index ramp (2.9). TUNER added: UP + TEMPO, one DRAM unit, three detours (Tim Hastie, 29 Sep, #526).
- RECORDER LOOP FIX: FLEX SEEK BIND, FLEX SEEK BIND CTR, RECORDER SPACING and RECORDER HOLD merged into one module, every cave's bytes and placement unchanged (`mods` and `sos-capture` images byte-identical) (4 Oct).
- RECORDER HOLD: two caves on the copies' cap at END, the zero after a second transport start or a recorder reallocation (4 Oct, #564; on Bryan T's unit, sos-capture BUILD=95).
- Not in any flashed remix: RLEN PLEN (26 Sep, port-gated); MIDI SCENES re-pinned to 1.40MIDISC8.2 (25 Sep).

Gates and tools
- `make check` is `check-shared` + `check-remix`; manifests name their gates (`schema.Gate`) and dear settings (`Module.dear`); no default remix (27 Sep).
- `make accept REMIXES=...` runs the shared half once; `JOBS=n` over shard worktrees (`check_shards.py`); `pressure.py render --jobs` (28 Sep).
- `make reach` places a change by its dependency graph (28 Sep), is quick by default with `FULL=1` manual (29 Sep), and leaves out `remixes/test/` unless `TESTS=1` (30 Sep).
- Build memo under `out/cache/` keyed by input sha256; bottleservice 9 s cold, 1.7 s warm, byte-identical (28 Sep).
- Port: LOAD PROJECT runs until the engine is idle, ATA latency 8 samples (28 Sep); follows a detoured idle park (28 Sep); `--step`, `--live-script`, `--midi-out` (28 Sep); `--scenario` forks one child per run from one load, DSP memory unshared per child (29 Sep).
- Shards: image-stage gates on their own shard, long-pole remixes split into gate jobs; the cover 681 s → 530 s (29 Sep).
- Tape Echo probe: glibc `random()` vectors on every host, oracle built `-fwrapv` (27 Sep).
- `tools/verify/verify_usb_post.py` (USB AUDIO OUT TRACKS POST's stems against core 0's MAIN under the port, on the tone project) and `tools/harness/usb_post_model.py` (5 Oct).
- `tools/hw/bcr2000.py` (28 Sep), `tools/hw/usb_probe.py` (Bryan T, 28 Sep), `tools/harness/usb_align.py` (28 Sep), `tools/ghidra` (roblg, #483, 28 Sep).
- `verify_docs` exempts the dated plans and specs under `docs/superpowers/`, records like this file (1 Oct).
- `verify_docs` checks every relative Markdown link; the remixer TUI draws again (30 Sep).
- `Formatter.PLAIN` zeroes a clone's formatter words on any module, not only one with a stepped slot (5 Oct); refhash 24/24 bit-identical, no shipping module changed.

Docs
- `docs/guide/` (BUILDING, REMIXER) and `docs/contributing/` (MODULES, PLACEMENT, TESTING, TOOLING, FAILURE_MODES cut to Seen / Cause / Fix / Check); tool docs beside the tools (30 Sep).
- `docs/contributing/TESTING.md`: every gate, how to write one, what it costs (29 Sep).
- ColdFire load on a unit: Bryan T's CF METER takes (4 Oct; `docs/firmware/ARCHITECTURE.md` section 6): ~16.5 µs per playing voice at CPI ~4.4 against the port, no first-voice premium (the morning's +37 µs retracted the same evening), the USB stack ~14 µs idle / ~25 µs playing, no crossbar contention; OUT TRACKS MAIN CUE costs 27–50 µs of frame interrupt over OUT MAIN CUE, most of it with no host connected; TSTR and the stock DELAY not measurable; interrupt levels from the ICR writes in `KERNEL.md`.
- Removed: `PLAN.md`, `docs/TIMESTRETCH_PIPELINE.md` (27 Sep).
- Demand loader (`modules/dlpump`, `modules/dlcopy`, `modules/dlprobe`; `docs/contributing/DEMAND_LOADER.md`): `octabam` copies SPECTRUM, CHARACTER, MODULATION and TRANSIENT into the DSP's shared window while a track uses them and withdraws them 10 s after the last use. All 14 stock effects stay; the stock reverbs run behind a guard that keeps them off loaded code. A block is held by whoever has it first: the FX1 and FX2 choosers refuse an effect whose block is under PLATE, DARK or SPRING REV, and a reverb on the block of a loaded effect a track uses, each with a toast (`NEEDS Tn FX2 FREE`, `Tn HOLDS <effect>`); other routes toast at the next page key. `octabam` lists the stations on FX1 (it offered SPECTRUM and CHARACTER on FX2 only, where they render dry). GATE VERB is not in `octabam`. New builder fields `Remix.window_demand`, `window_guard`, `window_loader`; the build refuses an uploaded window record above `0x37f00`. DLPROBE and `tools/hw/dl_state.py` (USB `0xc0/0x57` block 3) read the counters on a unit. Gates `verify_dlstub`, `verify_dlwrap`, `verify_dlload`, `verify_dlprobe`.

## 22 Nov 2026 -- `test/usb-midi-tracks-hw` with `tools/hw/framelog.patch` (UMT-FL 2, UMT-FLO 2), MKII

USB MIDI TRACKS' frame-entry lateness, SEND NOTES+CC against SEND OFF, by REMIX
SWITCH (no flash; the patch is a test edit). 8 STARTs and 8 part changes each with
INF retrig on two tracks: no stall, the longest gap between two frame entries 367.1
and 367.9 us against the 362.8 us grid, and no entry 20 us late or back-to-back on
either. No USB audio was streaming. `modules/usb-midi-tracks/README.md` has the table.

## 16 Nov 2026 -- `test/usb-midi-tracks-hw` (UMT-HW 1, UMT-OLD 1, UMT-OFF 1), MKII

USB MIDI TRACKS' unit test, by REMIX SWITCH (no flash): `tools/hw/ot_usbtracks.py`
switched the three images over USB and ran each on one project (INF retrig on two
tracks, trigs on four, a part change). The reviewed build follows TRIG CHANNEL,
closes the note a part change strands (the first push leaves it open), is silent
with SEND OFF, and drops nothing while the Mac reads; neither build stalled in 60 s,
and the longest frame interrupt was about 310 us on both. Frame-entry lateness was
not measured. `modules/usb-midi-tracks/README.md` has the table.

## OCTABAMS5 — 9 Nov 2026 (local remix `o4-stems`, branch `o4s-dl`)

`OCTABAMS4`'s code (`00a23502`: v0.4 plus STEMS13) with the demand loader's copy-loop, repeat and pump
changes, and `o4-stems` (v0.4's `octabam` plus STEM REC). It differs from `OCTABAMS4` only in the loader. The
counter fix is not in it, so the copier's entry counters read one a load. On Yves's MKII, the loader soak
(`docs/contributing/FAILURE_MODES.md`, "Program changes left unapplied in a loader soak"), seven runs. At the
8 Nov runs' poll rate (384 to 430 a second), one stop in 118 switches over four runs, where `OCTABAMS4` stopped
the DSP 3 times in 19. The stop (`s5-full2`, transition 22) froze the whole unit: the panel, the audio and USB;
a power-cycle cleared it. At about 224 polls a second, no stop in 96 switches. 8 of 213 changes landed one cycle
late. Not a fix: the stop is rarer, and its cause is open.

## STEMS13 — 5 Nov 2026 (local remix `lm-stems`, branch `stems-gainflat`)


On the unit (Yves's MKII, flash M): three takes at 24 bits, every WAV
whole. Eleven files recorded for 24 s without `RING FULL`, the card
writing at 212 µs a KB. On the same Static samples STEMS12's ten files
wrote at 387, and on lighter ones its eleven at 423 before `RING FULL`
(`docs/firmware/STEM_REC.md` 20.11). At eleven files the
hook took 30 µs against 33: `mirror` 4.1 µs against 6.9, `gains` 0.78
against 1.39 (20.10). Thirteen files, the inputs as four mono files,
recorded too, at 261 µs a KB. `lm-stems` is STEMS12's 48 modules on main
`c9cadc82`, with SHATTER for TRANSIENT (flash M).
- STEM REC: a resting fader's gain slot holds one gain, and the track loops multiply by it without a ramp.
- STEM REC: while a take records, each file writes whole clusters only, so the card never goes back to a cluster it left half written.

## STEMS12 — 4 Nov 2026 (local remix `lm-stems`, branch `stems-hookparts`)

On the unit (Yves's MKII, flash L): five takes at 24 bits, every WAV
whole. STATS.TXT's new hook parts add up to the hook's mean; at eleven
files they read mirror 6.9 µs, buses 9.0, gains 1.4 and tracks 16.6. The
gain probe shows the gain queue missing the cache in part (about 40% of its
lines at seven tracks), and the mirror runs 3 to 4.5 µs over its
instruction count, so the queue is to go (`docs/firmware/STEM_REC.md`
20.9). Eleven files filled the ring in 10 s (`RING FULL`) with the card
writing at 423 µs a KB, against 255 on STEMS11's eleven-file take; why
isn't established (flash L). With the same ten
files, other samples on the Static machines slowed the card from 252 to
387 µs a KB. `lm-stems` as for STEMS11.
- STEM REC: STATS.TXT splits the hook into four parts and probes the gain queue's cache lines; the mirror writes only the gains of the tracks a take records.

## STEMS11 — 28 Oct 2026 (local remix `lm-stems`, branch `stems-next`, PR #965)

On the unit (Yves's MKII, flash K): each take wrote its own folder.
Eleven files at 24 bits, every track a Static machine with every trig
filled, ran 49 s with the ring at most 34% full, and no take reached 100%
(his report). The logs hold one eleven-file take, so the peak from take
to take isn't measured on the unit yet. The `.ot`
files hold the take's tempo and +12 dB. `lm-stems` is `octabam` plus STEM
REC and MEMORY, with LOAD METER's refusal of STEM REC lifted in that build
only; it isn't committed (flash K).
- STEM REC: a folder for each take, `<set>/AUDIO/!STEMS/<take>/<take>-<source>.wav`; T1 alone at 24 bits at boot.

## STEMS10 — 27 Oct 2026 (local remix `lm-stems`, branch `stems-next`)

On the unit (flash J): twelve takes, "everything looking good". The double
tap armed (`yes gap` 160 to 171 ms), and split pairs wrote `A.wav` to
`D.wav`. With every take's files in one `!STEMS` folder, each take's start
slowed as it filled: eleven files at 24 bits peaked at 36%, 37%, 60% and
89%, then `RING FULL` after 2.9 s with 88 files there.
- STEM REC: STEMS drawn as SYSTEM > PERSONAL SETTINGS (15 rows, a row for each input pair, LEFT and RIGHT pick a checkbox), the folder `!STEMS` (it sorts first), no flicker, the double tap within 0.5 s and the `yes gap` log line (flash I's fixes; STEMS9 never went on the unit).

## STEMS8 — 27 Oct 2026 (`stems`, branch `stems-next`)

On the unit (flash H): the `.ot` files' tempo and gain, and the naming,
were right. Four faults, fixed in STEMS10: `_STEMS` sorted after the
letter folders, a column of pixels flickered each second, BRAIN was
missing (`stems` doesn't carry it), and the double tap of YES didn't arm.
- STEM REC, Yves's six notes of 26 Oct: a `.ot` beside each WAV (the take's tempo, +12 dB), the log in `/BRAIN/STEMS/<take>.TXT`, a flatter folder, a window that redraws itself and no reset on open, a double tap of YES on the main page to arm.

## Images DLPROBEJ1..K1 (26 Oct 2026, `remixes/test/dl-probe` and `dl-probe-any`)

Sam's MKII, one image after another with the project `MXDLPR01` / `MXDLPR02` (DLPROBE on T1's FX1; MODULATION, SPECTRUM, CHARACTER on FX1 or FX2 of other tracks, TRANSIENT on T6's FX2), read over USB (`modules/dlprobe/decode.py`, `tools/hw/dl_state.py`, `tools/hw/load_meter.py`):

- `DLPROBEJ1`: all four effects unbound, received 0.
- `DLPROBEJ3`: the pump ran (the ping word alternated 0 and 1; 4 loads, 180 chunks, 8 doorbells sent); the doorbell word read `0x40a55a` and stayed non-zero (~77,000 frames): the byte above a host word's 16 bits is stale on the unit, and the copier compared the full word. The unit froze once on this image (13:27, cause not found).
- `DLPROBEJ5`: with the doorbell and header masked, all four effects BOUND, every block's sum matched, published equal to received. SPECTRUM and CHARACTER on FX2 cost a dry slot's 116..119 counts (`fx1_only`).
- `DLPROBEJ7`: the stations on FX1. CHARACTER (core A) 5,147 counts a frame, SPECTRUM (core B) 4,062, TRANSIENT (core A, FX2) 3,616, MODULATION (core B) 323, a dry slot 89..147: the code runs, on core A as written by core B.
- `DLPANYJ9` (the pump sends on every frame): blocks refused for their sum (MODULATION received 4, refused 3, published 1; SPECTRUM 2, 2, 0; TRANSIENT 2, 1, 1; CHARACTER received nothing). The ping-0 rule holds on the unit.
- `DLPROBEK0`: with a 2 s grace, a project load withdrew and reloaded all four effects: the ids sit at their defaults for 3.8 s.
- `DLPROBEK1`: the 10 s grace; 4 loads, 0 withdrawals, received 2, refused 0, published 2 per effect, all four running.

## AUTOSAVE1 and AUTOSAVE2 — 15-16 Oct 2026 (`rec-buffer-autosave`, now `buffer-saver`, Chupitnik's builds)

On Chupitnik's MKII, each flashed from the card, under the module's first
name REC BUFFER AUTOSAVE (`make image REMIX=rec-buffer-autosave BUILD=N
VERSION=AUTOSAVEN`). The code is BUFFER SAVER's; the rename changed no
byte of behaviour.
- AUTOSAVE1 (BUILD 1): after a take, FUNC + PROJ asks SAVE SAMPLES?; YES saved the take with the real date and time and assigned it to its buffer; PROJECT > SAVE with two buffers saved both; an immediate re-save did not ask; a reload brought the takes back; NO saved as stock. Fault: PURGE SAMPLES froze the unit. It was not this module: the build moved the purge's end-of-banks compare (`0x400254f8`) with the arena base, in every remix with a DRAM reservation (fixed separately, `tools/remix/arena.py`).
- AUTOSAVE2 (BUILD 2): AUTOSAVE1 plus that arena fix. PURGE SAMPLES finishes ("REMOVED 0 SAMPLES" in that project: PURGE clears unused slots and deletes no card file, as stock); the autosave checks again, all fine (16 Oct).

## THR1 to THR9 — 11-14 Oct 2026 (`rec-threshold`, Chupitnik's builds)

On Chupitnik's MKII, each flashed from the card; the first boot of THR1 ran
1.40C's own BOOTSTRAP UPGRADE. Built from his branch before it was squashed
into this module's commit (`make image REMIX=rec-threshold BUILD=N
VERSION=THRN`, the remix then named `rec-threshold-fixed` for THR1 to THR4).
THR5 is the module's commit; THR6 to THR9 led to the armed indicator and
the faster IN fall.
- THR1: REC THRESHOLD at a fixed −30 dB. THR shows on RECORDING SETUP; armed with TRACK 1 + REC AB, silence never records, the input starts the take, a second press cancels, a drum hit's attack is whole by ear.
- THR2: LEV (−40 to −6 dB) and IN on RECORDING SETUP 2. Both work; the floor too high for quiet sources, IN too jittery.
- THR3: LEV −58 to −7 dB, −40 when TRIG becomes THR; IN holds ~0.5 s and falls ~12 dB/s. The meter right; the range wanted −60 to 0.
- THR4: LEV −60 to 0 dB (4 dB steps to −8, then 2 dB). Working. (Its "armed from inside a recording page it starts only sometimes" is retracted below: GRID RECORDING was on.)
- THR5: after review, a crossing fires at or over LEV and only for a track still on THR with its recorder idle. The THR4 checks again; LEV 0 dB, an ordinary source does not start it; TRIG moved from THR to ONE while armed, the input then records nothing, and the next press records at once as ONE. With RECORDING SETUP 1 or 2 open, TRIG ONE and THR record (12 Oct), as stock 1.40C does on the same unit: the THR1 to THR4 reading that the REC keys record nothing with a page open is retracted (`docs/contributing/FAILURE_MODES.md`); its cause, found 13 Oct, was GRID RECORDING.
- THR6: an armed track's status icon blinks. Armed in silence, track 1's icon blinks; a second press, or the take starting, stops it. Fault: TRIG moved from THR to ONE while armed, the icon keeps blinking. From inside RECORDING SETUP 1 and 2 every TRIG records (12 Oct, retested).
- THR7: the TRIG edit itself drops the arm. From inside RECORDING SETUP 1 the REC keys recorded nothing, TRIG ONE or THR (12 Oct). ❌ Not THR7's code: GRID RECORDING was on. Stock's REC keys do nothing inside RECORDING SETUP while GRID RECORDING is on (`0x460d1736`, with `0x460d5db4 == 3`; `0x400836e4`, `0x40030ed0`); RECORD off, they record (13 Oct, on THR8).
- THR8: the icon renderer drops an arm whose TRIG is no longer THR (THR7's editor hook removed). Recording from inside RECORDING SETUP works with GRID RECORDING off (13 Oct).
- THR9: IN falls ~29 dB/s (was ~12). On the unit, 13 Oct: IN reaches `---` in under 2 s; armed, the icon blinks; TRIG moved to ONE while armed stops the blink and the input records nothing; a take, a cancel, and THR armed inside RECORDING SETUP 1 all as expected.
  14 Oct, THR9's code: several tracks armed at once each start their own take, into their own buffer with their own RLEN.

## STEMS7 — 8 Oct 2026 (`stems` at `92959832`, PR #644)

On the unit (Yves's MKII, flash G): T1 to T8 at 24 bits on a project of
eight Static tracks ran 61 s with `DONE`, the ring at most 21% full;
twelve files at 24 bits stopped with RING FULL after 4.3 s. Every file
whole: MAIN minus the stems' sum is 0 to 7 at every sample
(`docs/firmware/STEM_REC.md` 17.6).
- STEM REC, zero copy: the frame hook writes each file's bytes into the file's own ring through the uncached alias, and the writer hands the card whole sectors straight from the rings; `STATS.TXT` gives the card's time while recording and while saving.

## STEMS5 — 8 Oct 2026 (`stems` at `19a3a113`)

On the unit (flash E): the same eight tracks at 24 bits ran 18 s before
RING FULL; six tracks and fewer at 24 bits, and eight at 16 bits, held.
`STATS.TXT` showed the writer waiting for the processor (STEM_REC.md 17.5).
- STEM REC: every sample in its file's byte order, the writer's copy in whole longs; `STATS.TXT` adds the copy's fastest frame and the card's fastest write.

## STEMS4 — 8 Oct 2026 (`stems` at `ad73ee89`)

On the unit (flash D): T1 to T8 at 24 bits on a project of eight Static
tracks stopped with RING FULL after 6.75 s, every file whole; the first
`STATS.TXT` put the limit in the writer's copy (STEM_REC.md 17.4).
- STEM REC, the perf round: a lighter frame hook (staged a frame early, no limit where it can't act, the mirror's EMAC only on a multiply), `STATS.TXT` in each take's folder, T8 shown as `T8 MASTER` and left out of a take while MASTER TRACK is on.

## L1, C1 and C2 — 7 Oct 2026 (`usb-out-tracks-main-cue`, `cfmeter-tracks`, `cfmeter-post`, allmyfriendsaresynths's builds for #625)

On allmyfriendsaresynths's (@clickysteve) MKII, built on main `6f9e5bc9`.
- L1 (`usb-out-tracks-main-cue`): MAIN against T1 by `tools/hw/usb_offset.py`, three takes with the USB cable replugged between them: 0 samples on all 30 clicks, both sides.
- C1 (`cfmeter-tracks`) and C2 (`cfmeter-post`), the same project loaded fresh on each, three 8 s streaming takes: frame interrupt 238.2 µs and 241.0 µs (balanced means), POST +2.8 µs; TUE/ROE 0. No-host takes not run.

## STEMS3 — 6 Oct 2026 (`stems` at `fc7baad`)

On the unit (Yves's MKII, reported 6 Oct): T1 to T8 record from Static and
THRU machines, and so do MAIN and AB in stereo. A stem follows its track's
LEVEL, AMP VOL, and BAL. On a light project, eleven stereo files peaked the
ring at 10% at 16 bits and 13 to 16% at 24 bits. On a busy project at 24
bits the ring filled: RING FULL, and the files saved, cut where it filled
(open; `docs/firmware/STEM_REC.md` section 17.3).
- STEM REC, piece 5: every track after its fader, MAIN, CUE and the inputs, 24 bits, the 8 MiB ring.

## Image A6 (106) — 6 Oct 2026 (`bottleservice` at `e2e1d60f`)

On the unit (Sam's MKII): KITS in place of Octakit, main `36a056c5` (#627)
plus gate-only changes. No halt in the import of Bottleservice 2026's
Octakit Kits, ems-octakit #5's chain and track-button sequence, STOP /
PTN+TRIG / PLAY with the Rytm as master (A5's halt), PROJECT STRAND's
rejected bank file (A4's halt), power cycles saved and unsaved, SAVE
PROJECT, SAVE KIT, quick save, UNDO KIT, FUNC+CUE (`modules/kits/README.md`
"On the unit"). Not run: an unattended BCR2000 run.
## P3 and P2 — 5 Oct 2026 (`usb-out-tracks-post`, allmyfriendsaresynths's builds)

On allmyfriendsaresynths's (@clickysteve) MKII.
- P3 (`usb-out-tracks-post` from this change's source; `OCTATRACK_OCTABAMP3.bin`
  SHA-256 `85333db1…09a4`): smoke test. Boots and runs normally; the host
  sees sixteen channels, each track on its own pair; LEVEL, mute/unmute,
  solo and the scene/crossfader level follow in the stems; no instability
  or audio fault heard.
- P2 (a 20-channel diagnostic build, not in the tree: these sixteen stems
  plus MAIN and CUE): a 196 s take nulled the stems against MAIN, 99.995%
  of ~17.3 M samples within 0..7 LSB, no gain/block misalignment at
  ~16,700 level edges (`modules/usb-audio-out/README.md`, TRACKS POST).
- Not run on a unit: MASTER TRACK, CF METER, a soak.

## sos-capture BUILD=94 and BUILD=95 — 3 Oct 2026 (Bryan T's builds)

On Bryan T's MKII, the sound-on-sound loop (SOSCAP: T1 FLEX on R1, PLAY +
REC1 + REC3 with SRC3 = T1 on step 1, 128 BPM, RLEN 16, 24-bit recorders)
captured sample-exact over USB AUDIO OUT TRACKS.
- BUILD=94 (`f6ce41d6`, three hold caves): in steady state every long-pass
  wrap is an exact repeat; after a recorder reallocation every long-pass
  wrap is one sample of zero, for the whole take (two reallocations).
- BUILD=95 (`cd017851`, PR #564, five hold caves): no zero in any take
  (16 → 24-bit reallocation, 24-bit off/on + reload, STOP/PLAY three times,
  steady state, RLEN 4 trigs 1/5/9/13 after a reallocation); 120 BPM has no
  event at any wrap. Every 128 / RLEN 16 wrap is a repeat (lag 82,687 →
  82,688) or a skip (82,688 → 82,687). Real audio at 128 / RLEN 16 and
  224 / RLEN 4: no audible loop point.
- Not run: STOP/PLAY on BUILD=94. The repeated sample is recorded into the
  buffer and replays until the next pair (RLEN 4: 35.2 % of tone rms at the
  stored seam, 18.8 % at the skip).

## Image A4 (104) — 5 Oct 2026

Entry built from the citing documents; the commit the image was built
from is not recorded in the tree. On the unit (Sam's MKII), per
`modules/octakit/README.md` ("Patches on her runtime") and
`docs/contributing/FAILURE_MODES.md` (the Octakit stranded-session entry):
the rejected `bank01.work` staged as `PROJECT STRAND`; the load reports
PARSE ERROR, then PLAY halts at
`gk_stock_audio_pattern_primary_begin_report_fatal` (VEC:04, D0 = −1). The
patch `modules/octakit/patches/0001-banks-load-error-applies-current-bank.patch`
(#595, merged 5 Oct) is the one those two documents describe on the unit;
the other contents of A4 are not stated.

## Image A3 (103) — 4 Oct 2026

Entry built from `modules/cc-feedback/README.md` ("On the unit") and
`docs/contributing/FAILURE_MODES.md` (the BCR2000 entry). CC FEEDBACK
paced to one message per UI tick (#584, commit `41765855`); the cc-feedback
README names A3 as the image that carried it. The BCR2000 dark/deaf cases
(A02, B1) were seen on images A0-A3 and attributed to the OT's Program
Change on pattern change (PROG CH SEND), not to this module.

## Image A2 (102) — 4 Oct 2026

Entry built from `modules/cc-feedback/README.md` and
`modules/cc-feedback/cc_feedback.s`. CC FEEDBACK sweeping the Part's knob
bytes, unpaced (#583, commit `f87bc580`). On Sam's MKII with a BCR2000: no
stream while B1 played untouched (a Midihub export held only the knob
turns, CC 22 and CC 46); the BCR2000 locked up the moment the bank changed,
on a dump of up to 336 messages in about a second.

## Image A1 (101) — 4 Oct 2026

Entry built from `remixes/bottleservice/remix.py` and
`modules/cc-feedback/cc_feedback.s`. bottleservice with FX2 LOCK (#579,
commit `dc1d2938`, 18:16 on 4 Oct) and CC FEEDBACK's lane-watching sweep.
On Sam's MKII, with a Midihub capture of the OT's output: the sweep
streamed 60 CCs a second on a pattern with locks on two of T1's knobs until
the BCR2000 locked up, each CC went out twice (AMP and LFO blocks swapped
in the map), and the lane rewrites overwrote incoming CCs
(`modules/cc-feedback/README.md`, "On the unit"). FX2 LOCK itself: the
cited documents record no hardware result for it.

## Image A0 (100) — 4 Oct 2026 (`bottleservice` at `feb52f5f`)

On the unit (Sam's MKII): boots into a re-hosted project, pattern paste
works. bottleservice less USB AUDIO IN CD and USB CROSSBAR; the stock
DELAY in the FX2 chooser (SEND, DELAY); PLOCKS P2, Octakit, the rig.
- Images 95–99 (3–4 Oct, same remix with the two USB IN modules): PLAY
  halted with a computer on USB (image 97); on image 99 the unit wrote a
  bank file short one 64-byte burst with the card's MBR in its place, the
  firmware rejected it on every later boot, and Octakit stayed stranded
  QUIESCED for the session (silent songs, a halt on pattern paste) --
  `docs/contributing/FAILURE_MODES.md`, the two Octakit entries.
- The stranded-load path in Octakit is open (a failed stock bank load has
  no recovery); the bad project stays off the unit.

## Image 93 — 3 Oct 2026 (`wave` at `e90912d9`)

On the unit (Sam's MKII): WAVE, a 4-voice wavetable synth on FX2 (ported
from CHOMPI Club's WAVE firmware, MIT), played by WAVCAR.wav on a FLEX track with loop
on. It plays; PTCH and the CHROMATIC keys move the pitch; with AMP REL at
INF the note holds until the AMP envelope ends it. DSP headroom not
measured.
- The remix: WAVE + SCALE QUANTIZER + CC MAP + SCENES P2 + PLOCKS P2 + USB MIDI + USB AUDIO OUT TRACKS MAIN CUE; the stock effects less DARK REV and SPRING REV.
- The carrier goes in the set's audio pool (`<set>/AUDIO/`), not the card root's `AUDIO`.

## Image 92 — 3 Oct 2026 (`waveload` at `d99fa690`)

On the unit (Sam's MKII), CF METER's first readings; T8 FX2 = CF Meter,
read over USB channels 15/16, a fresh project with samples on tracks 1–4:

| state | idle | frame interrupt mean | longest | period |
|---|---|---|---|---|
| stopped, BURN 0 | 49.6 % | 123.1 µs | 208.2 µs | 362.8 µs |
| playing, BURN 0 | 28.0 % | 213.5 µs | 272.7 µs | 362.8 µs |
| playing, BURN 1 (one 4-voice WAVE LOAD engine) | 10.9 % | 282.7 µs | 329.5 µs | 362.8 µs |

One 4-voice engine: +69.2 µs a frame; tracks 1–4 played clean at
BURN 1. BURN 2 not tried (predicted mean ~352 µs, longest ~400 µs).
Sam's bottleservice project squealed on PLAY on this image before CF Meter was
selected; a fresh project did not (cause not measured).
- The remix: stock effects + USB MIDI + USB AUDIO OUT TRACKS MAIN CUE + CF METER + CF METER IDLE + WAVE LOAD.

## STEMS2 — 1 Oct 2026 (`stems` at `d646e83`)

On the unit (Yves's MKII): it flashed, and FX2's page shows the stock
effects again. The first boot played audio. A stem doesn't follow its
track's LEVEL, as designed so far (`docs/firmware/STEM_REC.md` section 17.2).
- The remix: STEM REC on the 14 stock effects; STEM REC's code is STEMS1's.

## STEMS1 — 30 Sep 2026 (`stems` at `4ec1276`)

On the unit (Yves's MKII): T1 alone, then T1-T8 for about two minutes, every
take whole; stopping the sequencer ended the take; every file plays. The first
boot had no audio until a power cycle (open). FX2's chooser had one row. The
stems sit about 12 dB under normal playback, by ear
(`docs/firmware/STEM_REC.md` section 17.1).
- The remix: STEM REC alone. MAIN MENU > STEMS: REC, a status row, T1-T8, PEAK.

## Image 88 — 27 Sep 2026 (`bottleservice` at `d6867bd`)

On the unit (Sam's MKII): load, play; a fourth MODULATION beside the
reverb overran the DSP, three fit. Which of TEMPO BUS, SCENES P2, CC MAP,
RIG HOSTS, the tokened Octakit writer and USB AUDIO were exercised is not
recorded.
- The remix: the delay and reverb bus (BusDelay on T1's FX2, BusVerb on T5's FX2, SEND on every other track's FX2, the stock DELAY on T8) + SPECTRUM, CHARACTER and MODULATION on FX1 + USB MIDI + USB AUDIO OUT MASTER (1 ms poll) + Octakit; TEMPO BUS and MODE DEFAULTS push Octakit's page-1 writer token.
- SEND is two knobs, DEL (slot 0) and REV (slot 1); BusVerb's DLY (page-2 slot 10) sets the delay→reverb chain.
- The host pages draw DEL / REV only (T1 BusDelay, T5 BusVerb); TIME on page-2 slot 11; every other engine knob is on the TEMPO window. Older projects: `ot_project.py migrate-hosts`, then stamp.
- Per-sample ramps on every continuous DSP knob (`make verify-knobs`: 55 of 134 cases stepped per block, 0 after); BusVerb SHFT six intervals (−12, +5, +7, +12, +19, +24).
- The DSP loops pointer-addressed (Spectrum, Character, Modulation, BusVerb, BusDelay, 22–23 Sep); Spectrum SEM with SHPE; Character DRV +12 dB of drive at 127; LADR RES makeup.
- SCENES P2 (twelve-byte detours), CC MAP, RIG HOSTS in its image-53 form.

## usbin-test builds 12–16 and OCTABAM94 — 26–27 Sep 2026 (Bryan T's PR #495 branch)

On the unit: Bryan T's MKII, about 5 million packets, underruns and
overruns 0 after the crossbar setting, DISK MODE in and out with the stream
back. nordseele's MKI (`OCTABAM94`, the same build): enumerated, lit input A
from host channel 1; CoreAudio restarted the IO context hundreds of times,
playback at about half speed.
- USB AUDIO OUT / IN: four host channels into inputs A-D, the inject poked into SPATIALIZER's words; the SCM/XBS crossbar setting at stream-up.

## OCTATRICK9 — 26 Sep 2026 (`octatrick-usb`, Tim Hastie's build)

On the unit (Tim's MKI): the synth, the quantizer and direct jump work; USB
audio on all 20 channels, the first MKI run of the stream. MAIN/CUE silent
until a full power-off after the OS upgrade.
- SYNTH MACHINE, SCALE QUANTIZER, DIRECT JUMP (timhastie/octatrick-modules v9) + USB MIDI + USB AUDIO.

## Image 90 — 25 Sep 2026 (`usb-lean`, Bryan T's build)

On the unit (Bryan T's MKII): MAIN on channels 17-18, CUE on 19-20, levels
follow. MAIN lags the tracks (heard; one block under the port).
- USB AUDIO: 20 channels at high speed, the 16 tracks then MAIN L/R and CUE L/R; 80-byte ring slot.

## Image 69 — 25 Sep 2026 (`usb-audio`)

On the unit (Sam's MKII): 16 channels at 24 bits, every channel its track's
tone; 3 minutes (USBSIG 60 s, USBLOAD 120 s) without a discontinuity after
0.76 s; 0 underruns, 0 overruns. The start-of-stream reorder is still
present, right channel only (`docs/contributing/FAILURE_MODES.md`).
- USB AUDIO: 24-bit samples in 4-byte subslots, 250 µs poll, four packets queued, DMA structures through the uncached alias.

## Image 64 — 25 Sep 2026 (`usb-audio`)

On the unit (Sam's MKII): enumerates as a 16-channel 44.1 kHz input and a
MIDI port at high speed; every channel carries its track; 9.6 minutes over
four takes with zero discontinuities after the first 1.6 s; a 180 s take
on the USBLOAD project (locks every step at 200 BPM, 7,950 USB-MIDI msg/s
in) clean; counters 0 underruns, 0 overruns. Open: reordered samples in the
first 1.5 s of most streams. octemu's own image (65) never installed its
audio function on this MKII.
- USB MIDI (class-compliant, mirroring DIN) and USB AUDIO (UAC2, 16 channels post-FX pre-fader), markandrus/octemu's work on the DRAM platform.
- USB AUDIO's counters over a vendor control request (`tools/hw/usb_counters.py`).

## Image 43, second (BUILD=43) — 25 Sep 2026 (branch `padfix`, PR #408)

On the unit: a 10-minute take, 0 frames of junk on main R (baseline 5).
- BusDelay: 8,192 NOPs after the sample loop, before the rts (two samples, 11 % of core 1's frame), so the ColdFire's pull of core 1's read-back finishes before the dispatcher's copy.

## Images 55–108 and 19–42 — 22–25 Sep 2026 (probe and diagnostic builds)

On the unit, by series:
- 55–63 (22 Sep, PROBE builds, branch `probe55`): DSP core clock 199.9 MHz, 4,532 cycles a sample; a register or pointer move 2.00 cycles, a one-word displaced move 3.98, a two-word 6.01.
- 58–66 (22–23 Sep): a click once per block while a level knob moved; the per-sample level ramps of 23 Sep are the fix.
- 81–99 (23–24 Sep, branches `diag91`..`diag98`, `core1scratch99`, `nolock94`, `fix97`): the reverb host's bursts need the delay's DSP code past its preamble (95 and 96 read 0 in 12 minutes); cause open (`docs/contributing/FAILURE_MODES.md`).
- 100–108 (BUILD=10..18) and 19–42 (24–25 Sep): the junk on main R bisected to the read-back pull; 37 and 38 (DMA guards) and 39–42 (a frame-end detour; 39 wedged) did not fix it.

## Image 52 — 22 Sep 2026 (`bamsep26`)

On the unit: a new project hosts BusDelay on T1, BusVerb on T5, the stock
DELAY on T8. Spectrum (FILTER's id) came up with FILTER's page bytes, muted,
quiet and modulated until re-selected; the engines had the stock DELAY's
page bytes (image 53 fixes both, measured under the port, not flashed).
- BusVerb and BusDelay hidden from the FX2 chooser (one row, SEND).
- RIG HOSTS: a detour at `0x40005688` writes the FX2 id by track; `ot_project.py host <project>` for older projects.
- From image 51 (not recorded on the unit): the engines locked to T1 and T5 (a dry pass elsewhere), the stock DELAY row out of the chooser; Character's TXTR removed after a squeal on the master, WDTH in its slot.

## Image 50 — 22 Sep 2026 (probe, branch `probe50`)

On the unit: the dispatcher's call pattern matches stock's on a fresh
project; every tested configuration clean on a fresh project. The THRU-host
wash of images 40–49 reproduced only in project OCTABAM91.

## Image 49 — 22 Sep 2026 (`bamsep26`)

On the unit: the THRU-host wash in project OCTABAM91, as on 40–48.
- Eight accumulator buffers (`Y:0x901..0x980`) and eight chain buffers (`Y:0x9d8..0xa57`); a server reads three back, the housekeeper clears two on; a core-1 client counts its own blocks from a seed read at init.
- Bus latency 48 samples (32 before); BusVerb's SEND field `0x941` → `0x981`.

## Image 48 — 21 Sep 2026 (`bamsep26`)

On the unit: the THRU-host wash in project OCTABAM91, as on 40–47.
- SEND returns at proc entry on an FX1 r7 (`0x6100/0x6400/0x6700/0x6a00`): FX1 NONE is id 0 = SEND, which had run on every empty FX1 slot.
- The tracker's self-check of images 44–46 removed.

## Image 47 — 21 Sep 2026 (probe, branch `probe47`)

On the unit: a marker tone on a wiped stamp sounded on every block of plain
play: the core-1 tracker one step ahead.

## Image 46 — 21 Sep 2026 (`bamsep26`)

On the unit: played; static and the wash on a T2 THRU host; audio in the bus
with every SEND at 0.
- The tracker's check masks the client's last write offset (`and #>$30`) before it becomes an address.

## Image 45 — 21 Sep 2026 (`bamsep26`)

On the unit: sequencer stuck on step 1 at the first play.
- The stamp clear with post-increment stores (`move a,y:(r3)+`).

## Image 44 — 21 Sep 2026 (`bamsep26`)

On the unit: sequencer stuck on step 1 at the first play (one-word displaced
Y stores, a form no stock site runs; inferred).
- The core-1 rotation tracker heals a lead of one within a frame (stamps in the cleared buffers, a hold flag).

## Analog BD1 — MK1 audition reported 28 Sep 2026

- `OCTATRACK_ANALOGBD1.bin`, SHA256
  `3672634dedb8ce0138d7cf4216bd051a47afac6601dcd2a3c1830def24f39704`.
  mathgonzlez reported that every parameter worked and tweaking caused no
  glitches or unexpected sounds; parameter labels were close to the area edge.
- This is the earlier standalone Analog BD image. The later engine browser,
  horizontal navigation and eight-track admission were not in this report.
  Save/reload, eight simultaneous voices and every FX combination remain
  outside its reported coverage. See `modules/analog-bassdrum/README.md`.


## Image 43 — 21 Sep 2026 (`OCTABAM43`, bamsep26 at `b3f6471`)

On the unit: the sample-host wash gone (T3 STATIC, a trig every step, eight
loops and a reload clean; the FX2 change on T1 clean). Still washing: a THRU
host past position 0 with a trig on every step.
- The bus participants (SEND, BusDelay, BusVerb) take a split block's frame offset from `r0` instead of a stash in `$65/$66`.

## Image 42 — 21 Sep 2026 (`OCTABAM42`, bamsep26 at `d3fceaf`)

On the unit: the delay on a trig host clean (T2 THRU and T3 STATIC with a
trig every step, two loops, project OCTABAM91). Before play:
`stamp-defaults <project> bamsep26 --all --keep-mode`.
- BusDelay: the four init stores of PR #344 removed (38 clean, 39/40/41 wash, 42 = 41 minus the stores clean).

## Image 41 — 21 Sep 2026 (`bamsep26`)

On the unit: the white-noise wash on a trig host, as 39 and 40.
- BusDelay: nothing at `r7+$84` or above; five words moved to raw `$0c $20 $2a $6d $83` (PR #346).

## Image 40 — 21 Sep 2026 (`bamsep26`)

On the unit: BusDelay on T3 STATIC with a trig every step washes from the
second pass; LEVEL kills it, FDBK does not touch it, STOP does not end it.
- BusDelay: the glides run once per block (the a=0 call only); a minimum TIME step of 1/16 sample per block; the glide state guarded against boot garbage (PR #345).

## Image 39 — 21 Sep 2026 (`bamsep26`)

On the unit: the same wash as 40.
- BusDelay: the TIME glide ramps within the block (spikes per 1,000 samples in REVERSE 24 → 6 under the port); init zeroes the glided coefficients (PR #344).
- Names per mode (SIZE draws GLEN / SLEN, FREQ draws VOWL, TONE draws BRIT); every knob a mode never reads is named `---`.
- Character: TONE back on page-1 slot 4, WDTH page-2 slot 7.

## Image 38 — 20 Sep 2026 (`OCTABAM38`, bamsep26 at `60f41b0`)

On the unit: the reverb on T5 clean (Sam: "verb sounds clean on t5 now").
TIME or FDBK moves crackle; reverting does not clear it (fixed in 39).
Before play: `stamp-defaults <project> bamsep26 --all --keep-mode`.
- The bus returns on its hosts: T1-4's BusDelay prints the repeats, T5-8's BusVerb the tail; the T8 return and Character's RET removed; SEND still refused on T8.
- Character RET draws `---` off the master.
- Payload A FREE 706 → 918, B 1,240 → 1,519; static cycles reverb 1,159 → 1,135, delay 1,129 → 1,109.

## Image 35 — 20 Sep 2026 (`bamsep26`)

On the unit: the return on T8 duller and grainier than the dry, worse after
knob presses (removed in 38).
- Character RET defaults to 127; its name blank off the master.

## Image 34 — 20 Sep 2026 (`bamsep26`)

On the unit: flashed; Sam: "wow back freeze gone".
- BusDelay: the tape wow on page-2 slot 11 (0 .. ±254 samples, 0.8 Hz + 7.3 Hz); the freeze removed; CC 67 is WOW.
- BusDelay: the glide's fraction and lag moved to `$2b/$2c` (image 33 read GRAIN's window as its fraction); the TIME glide snaps onto its target within one step.

## Image 33 — 20 Sep 2026 (`bamsep26`)

On the unit: the knob-turn crackles gone (Sam).
- Knob glides: BusDelay reads its tap between samples at the glide's fraction and glides FDBK/TONE/PING/WET; BusVerb glides SIZE and TONE/DIFF/SHMR/WET.

## Image 32 — 16 Sep 2026 (`bamsep26`)

On the unit: T5 and T7 loud through BusDelay at SEND 0 on project OCTABAM89
until CLEAR PATTERN (16 Sep); on a clean project (20 Sep) the reverb,
Character and four Spectrums clean, the delay clean at rest, TIME and FDBK
moves crackle. Image 32B (the first burn image) held the sequencer on step 1
on two projects with every stored page byte zero.
- BusVerb +6 dB on the wet (WET 127 = ×2).
- MODE top left on page 2 of every effect; Modulation MIX on page-1 slot 5.

## Image 31 — 16 Sep 2026 (`bamsep26`)

On the unit: Sam, "reverb is still too quiet".

## Image 29 — 16 Sep 2026 (`OCTABAM29`, bamsep26 at `ed27afe`)

On the unit: the link brackets draw, SHFT draws its words on page 1, the
`---` names draw. Before play: `stamp-defaults <project> bamsep26 --all
--keep-mode`.
- The knob pass: every effect's page 1 and page 2 re-laid, links (`Param(link=True)`) on BusDelay and Spectrum, the first stepped select on a page 1 (SHFT).
- Modulation: ENS removed, MODE = JUNO DIM FLNG COMB PHSR, per-mode output trims, LOFI on page-2 slot 8.
- BusDelay: the tape wow knobs removed. BusVerb: MOD / RATE removed, SHMR on page-1 slot 2.
- `make check`: the ColdFire-port gates run unmasked; `make image` requires `BUILD=N`.

## Image 28 — 15 Sep 2026 (`OCTABAM28`, bamsep26 at `7b5da98`)

On the unit: the 32K delay lines, TAME gone and MODE over CC confirmed
(Sam: "sounds fantastic now").
- BusDelay: two 32K lines, TIME to 741 ms; a stored TIME byte means twice the time.
- Spectrum: TAME removed.
- MODE set over CC 62/68 re-defaults the mode's knobs, as the panel does.

## Image 27 — 15 Sep 2026

On the unit: select names confirmed.
- Only the MODE select names itself (SIZE / FRZE / SHFT keep their names).

## Image 26 — 15 Sep 2026

On the unit: MODE DEFAULTS confirmed. Static after some knob moves with the
reverb host's SEND and both WETs up, cleared by a transport restart
(project OCTABAM89 C02).
- MODE DEFAULTS: a MODE turned on the panel re-defaults its knobs.

## Image 25 — 15 Sep 2026

On the unit: flashed with image 24.
- The bus engines are add-only pedals with WET knobs; SEND on every track; host print only while no return.

## Image 24 — 15 Sep 2026

On the unit: flashed.
- The tempo cave no longer clobbers an FX1 station's page 2 on a bus host (note-only cave; the DSP reads tempo from stock).

Earlier images (the 13 Sep 96–100 series, flash 7 = `OCTABAM21`, and before)
are in `docs/contributing/FAILURE_MODES.md`, the module READMEs and the git log
(`git show 3ceba41:docs/history/VOICING.md` for the ear rounds up to 16 Sep 2026).
