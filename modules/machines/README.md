# MACHINES

Platform module: the track's machine list, SRC SETUP and the Part validator,
held once for every added machine. A machine is a client of MACHINES: it
says what it is (its signature, its name, its base machine, its defaults and
its page), and MACHINES puts it on the list. A remix with DRUMMER and ANALOG
BD shows seven rows, DRUMMER on row 5 and ANALOG BD on row 6, and the list
scrolls. DRUMMER, ANALOG BD and WAVE CF are its clients.

The contract: [docs/specs/MACHINES.md](../../docs/specs/MACHINES.md).

## Using it

A musician sees no MACHINES of its own: every added machine in the remix
appears after stock's five on the track's machine list and in SRC SETUP.
Choosing one makes the track a FLEX track signed by that machine. Choosing
FLEX or any stock machine again clears the signature. On a machine that plays
FLEX's sample slot (DRUMMER), RIGHT on its row in SRC SETUP opens FLEX's slot
list, and LEFT returns to the row. While the list is open, FLEX's SETUP knobs
show the machine's; closing SRC SETUP from the list (NO, FUNC + SRC) gives
them back to FLEX.

A machine may set a limit of tracks in a Part (WAVE: two). Choosing it once
more shows `MACHINE LIMIT` and the track stays FLEX; a Part loaded with more
keeps its first ones and the rest play as FLEX.

## Writing a client

1. Add the module to `CLIENTS` in `manifest.py`: key, prefix, signature,
   name, base, whether it plays the base's slot, its hooks, and its limit of
   tracks in a Part (0: none).
2. Declare `requires=("MACHINES",)` in the module's manifest, and claim none of
   the sites in the spec.
3. Export `<prefix>_mc_defaults` (12 bytes) and `<prefix>_mc_page`, plus
   `<prefix>_mc_tick`, `<prefix>_mc_keep` and `<prefix>_mc_sign` when named.
4. Where the client needs its row, read `<prefix>_mc_row`.

DRUMMER (`modules/drummer/adapter.c`) and ANALOG BD
(`modules/analog-bassdrum/control.c`) are the reference clients; WAVE CF
(`modules/wavecf/wavecf.s`) is a client in assembly, with a `sign` hook and a
limit.

## How it works

`machines.s` holds one stub per stock site. Each stub asks `mc_type`
(`machines.c`) for the track's row: 5 plus the client's index when the track
is FLEX and carries a client's signature, else the stored machine.
`manifest.py` writes the remix's client tables into `remix.inc`:

- the signatures;
- the defaults;
- the flags (base, slot);
- the hooks;
- the limits;
- the name table;
- each client's row word.

`machines_unit.s` is generated: edit `machines.c` or `machines.s`, then run
`python3 generate.py`.

The stubs come from ANALOG BD's registration (repeat98), which DRUMMER,
OCTA303 and WAVE CF each carried a copy of, and from HOOKS's scrolling list
(Sam Banks).

## Gate

`verify.py` runs MACHINES under Unicorn with three test clients, for none to
three. It checks:

- the rows and names;
- the list's drawer and box over every top row;
- the commits from every starting machine;
- the slot-list pick;
- SETUP's editor and drawer;
- the page resolver and LFO names;
- the tick and the validator;
- a client's `sign` hook, on both copies and on a first signing only;
- a client's limit: a choice past it refused with the toast, from the list
  and from SRC SETUP, and a loaded Part's extra tracks unsigned.

It also checks that the real clients define every hook they name, and that
each site in a built image holds MACHINES's jump.

## Open

- OCTA303 and CX OSC are still on HOOKS's `machine_rows` chain, and conflict
  with MACHINES until each is a client.
- The base is FLEX: the validator masks a client's knobs with FLEX's defaults.
- BLACKPYRAMIDS_303 and SYNTH MACHINE are ports. They stay outside until their
  authors' builds are clients.
- Three clients at most: PB_TABLE has room for rows 5 to 7 until it is moved.
