# `lfo-phase-smooth-locks` — LFO PHASE SMOOTH LOCKS

Step locks and scene locks for PHS and SMT of
[LFO PHASE SMOOTH](../lfo-phase-smooth/README.md), on the audio tracks.

## What it does

- **Step locks.** A trig can carry its own PHS and SMT for each of the
  track's three LFOs. They play from that trig to the track's next trig, as
  a stock parameter lock does.
- **Scene locks.** A scene can carry its own PHS and SMT. They play on the
  crossfader between the Part's scene A and scene B, as a stock scene lock
  does.

## How to use it

Open LFO PHASE SMOOTH's page on an audio track (LFO, then LFO again).

| gesture | |
| --- | --- |
| GRID RECORDING, a trig held, an encoder turned | the held step's lock. A step with no trig gets one at the press |
| SCENE A or B held, an encoder turned | the scene's lock |
| FUNC held as well | the lock removed |

While a trig or a scene is held the page shows the locks it has: a locked
value is drawn inverted. A new lock starts from the Part's value. The Part's
own PHS and SMT do not move.

The locks are saved with the project in `pglocks.work`, with the other
[PAGES](../pages/README.md) locks. A trig, track or pattern copied, pasted
or cleared takes its locks along.

## How it works

The locks are PAGES' (`modules/pages/locks.c`): the pool, the file, the
held-trig and held-scene turns, and the copies are its own. With this
module in the remix PAGES links its locks unit for LFO PHASE SMOOTH's page
(page 2 of `LOCKS` in its manifest), and LFO PHASE SMOOTH is built to call
it: its page stays open while a trig or a scene is held, and its display
tick asks `pg_lk_value` for each audio track's six values, the Part's as
the base, before it hands them to the LFO engine.

This module adds the steps. One detour, at the entry of stock's step
builder (`0x4009d1e8`), tells LFO PHASE SMOOTH each step a track builds.
Stock builds a step one step ahead, and a step starts as the sequencer's
tick builds the next one, so the step built before is the one whose locks
play from then. A step built ahead when STOP is pressed never starts, and
its locks are not played.

The unit takes 60 bytes of DRAM.

## Limits

- **Audio tracks.** The MIDI tracks' page takes no lock: PAGES' locks follow
  an audio track's trigs.
- **PLOCKS P2 and SCENES P2.** PAGES' locks hold stock sites these two hold
  as well, so this module does not share a remix with either. LFO PHASE
  SMOOTH without this module does.
- **A screen refresh.** The LFO engine gets a lock's value at the display
  loop's next tick after its step starts, and a scene lock follows the
  crossfader at that rate.
- **Stopped.** A step lock stays in play after STOP until the next trig
  plays.
- **Parts and banks.** As PAGES' other locks: RELOAD PART and a Part copy
  leave them as they were, and SAVE CUR BANK and RELOAD CUR BANK do not
  store or bring them back.
