# MACHINES

Platform module: the track's machine list, SRC SETUP and the Part validator,
held once for every added machine. A machine is a client of MACHINES: it
says what it is (its signature, its name, its base machine, its defaults and
its page), and MACHINES puts it on the list. A remix with DRUMMER and ANALOG
BD shows seven rows, DRUMMER on row 5 and ANALOG BD on row 6, and the list
scrolls.

The contract: [docs/specs/MACHINES.md](../../docs/specs/MACHINES.md).

## Using it

A musician sees no MACHINES of its own: every added machine in the remix
appears after stock's five on the track's machine list and in SRC SETUP.
Choosing one makes the track a FLEX track signed by that machine. Until then
SRC SETUP's knobs do nothing on its row, so browsing the list keeps the sound. Choosing
FLEX or any stock machine again clears the signature. A Part holds two added machines at
most, WAVE, OCTA-303, SAWWW, BLKPYRAMD and GRANULAR together: a third, chosen or pasted,
shows MACHINE LIMIT and the track stays FLEX. DRUMMER and ANALOG BD run on every track
and are not counted. Each machine keeps its own knobs, as stock's do: a track
switched from WAVE to FLEX and back finds WAVE's knobs and FLEX's as they were
left. A track remembers the last added machine it left; a change from one added
machine straight to another starts the new one from its defaults. A copied SRC
page carries its machine: pasted onto another machine's track it makes the
change, each machine keeping its knobs as above, past the limit it shows
MACHINE LIMIT, and then the track takes the page's values. The change is the
list's, AMP and LFO included (below); an undo changes the machine back the same
way. A change to or
from an added machine also gives the track the stock new-track AMP, AMP SETUP,
LFO and LFO SETUP, as CX OSC does, in the Part, its battery copy and the live
lane. FX1, FX2 and the
locks are kept. A client with a `change` hook does its own switch instead, and one
with an `admit` hook can refuse a track with its own message, which leaves the
track as it was. The HOOKS machines (OCTA303, SAWWW, and WAVE CF without MACHINES) do the same through
`trkinit.inc`. On a machine that plays
FLEX's sample slot (DRUMMER), RIGHT on its row in SRC SETUP opens FLEX's slot
list, and LEFT returns to the row. While the list is open, FLEX's SETUP knobs
show the machine's; closing SRC SETUP from the list (NO, FUNC + SRC) gives
them back to FLEX.

## Writing a client

1. Add the module to `CLIENTS` in `manifest.py`: key, prefix, signature,
   name, base, whether it plays the base's slot, its hooks, and its limit: 0
   for a machine light enough for every track, else 1 or 2. A client with a
   limit counts toward the Part's two added machines, all such clients
   together (`PART_LIMIT`), and a Part holds at most `limit` of its own
   tracks. A choice past either shows MACHINE LIMIT and stores the base.
2. Declare `requires=("MACHINES",)` in the module's manifest, and claim none of
   the sites in the spec.
3. Keep no bytes of your own in NEIGHBOR's twelve: MACHINES keeps FLEX's
   values and your parked knobs there. A client that must is listed in
   `NOKEEP` and gets no kept knobs. A knob your page hides but that holds
   state gets a width in `PARK_BITS`.
4. Export `<prefix>_mc_defaults` (12 bytes) and `<prefix>_mc_page`, plus
   `<prefix>_mc_tick`, `<prefix>_mc_keep`, `<prefix>_mc_sign`,
   `<prefix>_mc_admit` and `<prefix>_mc_change` when named.
   `sign(Part, track)` runs on a track's first signing, on the working Part
   and then its battery copy. `admit` is in HOOKS' admit ABI (a0 = Part',
   d0 = the track, a1 = the signature's place -> d0 = 0 or the message) and
   joins HOOKS' admit table. `change(Part, copy, track, entering)` replaces
   the defaults and the init on both sides of a change.
5. Where the client needs its row, read `<prefix>_mc_row`.

DRUMMER (`modules/drummer/adapter.c`) and ANALOG BD
(`modules/analog-bassdrum/control.c`) are the reference clients; WAVE CF
(`modules/wavecf/wavecf.s`, `wc_mc_*`), OCTA303 (`modules/octa303/octa303.s`,
`o3_mc_*`) and SAWWW (`modules/sawww/sawww.s`, `sw_mc_*`) are dual-mode clients
with a limit and a sign hook. GRANULAR
(`modules/granular/granular.c`, `gr_mc_*`) is one that plays its base's slot.

## How it works

`machines.s` holds one stub per stock site. Each stub asks `mc_type`
(`machines.c`) for the track's row: 5 plus the client's index when the track
is FLEX and carries a client's signature, else the stored machine.
`manifest.py` writes the remix's client tables into `remix.inc`:

- the signatures;
- the defaults;
- the flags (base, slot);
- the limits;
- the hooks;
- the name table;
- each client's row word.

`machines_unit.s` is generated: edit `machines.c` or `machines.s`, then run
`python3 generate.py`.

The stubs come from ANALOG BD's registration (repeat98), which DRUMMER,
OCTA303 and WAVE CF each carried a copy of, and from HOOKS's scrolling list
(Sam Banks).

## Gate

`verify.py` runs MACHINES under Unicorn with zero to four test clients (TB has
a sign hook and a limit of one, TC an admit and a change hook and a limit of
two; four clients
exercise `mc_pb_table` moved into DRAM past stock `PB_TABLE`'s three spare
rows). It checks:

- the rows and names;
- the list's drawer and box over every top row;
- the commits from every starting machine;
- the slot-list pick;
- SETUP's editor and drawer;
- the page resolver and LFO names;
- the tick and the validator;
- a client's limit: a refused choice from the list and SRC SETUP, the same
  client again, a client without a limit, and a loaded Part over the limit;
- the Part's limit over two counted clients: a refused third from the list
  and SRC SETUP, a client without a limit beside them, a counted track
  changing client, a loaded Part over it, `mc_part_admit` in HOOKS' admit
  ABI, and HOOKS' `MC_LIMIT` being the same number;
- the admit hook: its registers, a refusal from the list and SRC SETUP that
  changes nothing, the same client again, and HOOKS' admit table;
- the change hook: in place of the defaults and the init, on entering and
  leaving, beside clients without it;
- each machine's own knobs: FLEX's values stashed and given back (PTCH,
  VARISPEED's TSTR 4 and the edges), the client's parked and found again
  (a hidden knob with a width, one its page hides, one past 76 bits), a
  track signed before the stash, a change straight to another client or to
  one with a change hook, a client that keeps its own NEIGHBOR bytes, the
  validator's unsigned track, and every parked byte as VARISPEED,
  BLACKPYRAMIDS_303 and the signature test read it.

It also checks that the real clients define every hook they name, and that
each site in a built image holds MACHINES's jump.

## Open

- CX OSC is still on HOOKS's `machine_rows` chain, and conflicts with MACHINES
  until it is a client. WAVE CF, OCTA303 and SAWWW run as MACHINES clients when
  MACHINES is present (chained on `0x400d6438` and `0x4000c634` by HOOKS
  alongside GRANULAR and USB MIDI TRACKS) and on `machine_rows` otherwise;
  SAWWW and ANALOG BD still conflict on the DSP per-track source seam.
- The base is FLEX: the validator masks a client's knobs with FLEX's defaults.
- SYNTH MACHINE is a port. It stays outside until its author's build is a
  client.
- Eight clients at most: up to three stay in stock `PB_TABLE` (`0x400d5f38`),
  and four to eight move `mc_pb_table` into DRAM.
