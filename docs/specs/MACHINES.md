# MACHINES: one machine list for every added machine

The contract for modules that add a machine to a track's machine list. A
client declares `requires=("MACHINES",)`, an entry in MACHINES's `CLIENTS`,
and the routines that make it different from its base machine. MACHINES
holds every stock site of the machine list, SRC SETUP and the Part validator
once, for any number of clients. Which of STORE, EVENTS, HOOKS and MACHINES
fits a site: [SHARED_SITES.md](SHARED_SITES.md).

## Why

An added machine is a FLEX track signed in the Part. Showing it on the list
takes the same detours and pokes in every machine:

| site | what it does | MACHINES's stub |
|---|---|---|
| `0x400334d8` | a row's name on the list | `mc_machine_name` |
| `0x4003c928` | SRC SETUP's name table | `mc_src_names` |
| `0x4003d718`, `0x4004c36a` | the name shown for a stored machine | `mc_name_a`, `mc_name_b` |
| `0x4003c980` | SRC SETUP's highlighted row | `mc_setup_row` |
| `0x40078678`, `0x400786c8` | the list's drawer and row box, which scroll | `mc_chooser_name`, `mc_chooser_box` |
| `0x400585dc`, `0x40078886` | SRC SETUP and the list opening on the track's row | `mc_setup_open`, `mc_chooser_open` |
| `0x4003a52e`, `0x4003cd98` | SETUP's editor and drawer: a client's row edits its base's bytes on that client's track, but not a knob its page hides | `mc_setup_edit6`, `mc_setup_draw6` |
| `0x4007981c`, `0x4005a616`, `0x4005a850` | the commits that sign or unsign the track | `mc_main_commit`, `mc_src_commit`, `mc_src_commit2` |
| `0x4003d1c0` | SRC SETUP's keys: RIGHT on a client's row opens its base's slot list | `mc_setup_key` |
| `0x40002318` | the Part validator | `mc_validate_entry` |
| `0x4005221e` | the UI tick | `mc_tick` |
| `0x40031e74` | the PLAYBACK page resolver | `mc_resolve_pb` |
| `0x4003bff0` | LFO SETUP's destination names | `mc_lfo_pb` |
| `0x40079248`, `0x400585fa`, `0x4003c950`, `0x40079904` and the five cursor clamps | the lists' row counts and bounds | pokes for 5 + N rows |

Before MACHINES, each machine carried its own copy of this code, written
for row 5. Two machines in one remix needed a chain through HOOKS
(`machine_rows`), where each machine forwards every row that is not its own
to the next. A machine outside the chain conflicted with every machine in
it.

## Clients

`CLIENTS` in `modules/machines/manifest.py` lists, per module key:

| field | meaning |
|---|---|
| prefix | the symbol prefix: the client's symbols are `<prefix>_mc_<name>` |
| signature | two capital letters, the first not `P`, then version 1, written at Part + `0x3c` + 30 × track (NEIGHBOR's PLAYBACK column, unused by FLEX). VARISPEED keeps off a FLEX track whose three bytes have this shape; BLACKPYRAMIDS_303 leaves `P` there |
| name | the name on the list and in SRC SETUP |
| base | the stock machine the track stays underneath: `FLEX` |
| slot | the client plays its base's sample slot: RIGHT on its row in SRC SETUP opens the base's slot list |
| hooks | the hooks the client implements (below) |
| limit | 0 for a machine light enough to run on every track, not counted; else the client counts toward the Part's limit (below), and a Part holds at most `limit` of its tracks |

A client exports:

- `<prefix>_mc_defaults`: the 12 knob bytes a track gets when it is first
  signed, page 1 then page 2.
- `<prefix>_mc_page`, and the other hooks it names.

MACHINES exports to each client `<prefix>_mc_row`, a word holding its row.
A client that needs its row reads that word, never a constant. Rows are
given in `CLIENTS` order, from 5, to the clients present in the remix.
With no client present, MACHINES pokes nothing and stock's five rows stand.

`manifest.py` refuses an entry the tables cannot serve: a signature or a
prefix another client has, a signature of any other shape (HOOKS refuses one
in `MACHINE_SIGS` too; `schema.machine_signature_error`), a name over nine characters or holding a quote or a
backslash, a base other than FLEX, hooks without `page`, a limit outside 0..2
(`PART_LIMIT`), or a signature whose park id another client's has.

## What MACHINES does

- **Signing.** Choosing a client's row stores the base machine and writes
  the client's signature, in the working Part and its battery copy. A
  first signing writes the client's defaults; choosing the same client again
  keeps the knobs. Choosing any other row clears a client's signature.
- **The limit.** A Part holds at most two added machines of the clients
  with a limit, all of them together (`PART_LIMIT`, HOOKS' `MC_LIMIT`), and
  at most `limit` of any one of them. Choosing a counted client's row on a
  track of a Part whose other tracks are already at either limit shows
  `MACHINE LIMIT` and stores the base, unsigned in both copies. Choosing the
  same client again on its own track is never refused, and a client without
  a limit is never counted or refused. A Part loaded with more keeps the
  first counted tracks in track order: the validator unsigns the rest, gives
  them the base's defaults, and they play as the base. MACHINES's
  `mc_part_admit` asks the same question in HOOKS' admit table, so a paste,
  an undo and `mc_admit_part` keep the limit too.
- **Admit.** A client with an `admit` hook is asked before a track of
  another machine becomes it, after the limits. A refusal shows the hook's
  message and changes nothing: the track keeps its machine and both copies
  of the Part stay as they were. The same routine is in HOOKS' admit table,
  so a paste, an undo and `mc_admit_part` ask it too.
- **The machine change.** A change to or from a client gives the track the
  new machine's knobs (below) and the stock new-track AMP, AMP SETUP, LFO
  and LFO SETUP. A client with a `change` hook does its own instead, on
  entering and on leaving, and MACHINES writes neither for that side. A
  track that leaves a client without the hook for one with it gets FLEX's
  values back first.
- **Each machine keeps its own knobs**, as stock's five do (each has six
  PLAYBACK and six SETUP bytes a track). A client's knobs are FLEX's bytes,
  so MACHINES keeps the others in NEIGHBOR's twelve, which NEIGHBOR never
  uses:
  - while a client holds the track, FLEX's twelve values, packed into the
    nine bytes after the signature (the stash);
  - once it has left for a stock machine, that client's knobs (the park:
    its id, then each knob in as many bits as its page's count needs, 76
    bits in all; a knob the page hides, or past the 76 bits, comes back at
    its default unless `PARK_BITS` gives it a width).

  Coming back to FLEX finds FLEX's values, and coming back to the client
  finds its knobs; without either, the defaults, as before. A track keeps
  one park, the last client it left: a change from one client straight to
  another keeps FLEX's stash and starts the new one from its defaults, and
  a client with a `change` hook takes the room for its own. Every byte
  stays within 0..127, the stock validator's rule. A park's byte 1 is never
  0 nor a capital letter, and its byte 0 is never `P`, so VARISPEED,
  BLACKPYRAMIDS_303 and the signature test leave it alone. A client that
  keeps bytes of its own in NEIGHBOR's (`NOKEEP`: DRUMMER) starts from its
  defaults and gives FLEX its defaults, and MACHINES clears a stash or a
  park there first.
- **The SRC page paste.** A copied SRC page carries its machine, as a stock
  machine's does: HOOKS' copy keeps a signed track's signature beside the
  page's values. A paste that would change the track to or from a client asks
  HOOKS' admit table first (the limits and each `admit` hook), then calls
  `mc_page_change`, which makes the change through `mc_commit`, as the list
  does: the knobs each machine keeps, the new-track AMP and LFO, the `sign`
  hook, or a `change` hook's switch. Stock's store then writes the page's values
  over the new machine's. An undo of the paste changes the page and the machine
  back the same way, AMP and LFO included; one past the limit is refused with
  its message and the undo stays for later.
- **The list and SRC SETUP.** Every site that shows or stores a track's
  machine reads the signature, so a signed track shows its client's row.
  The list scrolls past six rows. RIGHT on the row of a client that plays its
  base's slot opens the base's slot list; LEFT, or closing SRC SETUP, ends
  that pick.
- **The knobs while browsing.** SRC SETUP's knobs edit a client's row only on
  that client's track, and a client's track only from its own row. On any
  other row they do nothing: a client's row is its base's bytes, and stock's
  editor writes the playing track whatever the row. A stock row on a stock
  machine's track is stock's. In a slot list opened from a client's row, the
  row is the client's.
- **The pages.** Each UI tick publishes each client's page as its row's in
  PB_TABLE. A client calls `mc_publish()` when its page changes between ticks.
- **The validator.** Stock's Part validator sees the base's defaults on a
  signed track's 12 knob bytes, then the client's values are put back.

## Hooks

Hooks are C functions: arguments on the stack, the result in `d0`, `d0`-`d1`
and `a0`-`a1` free.

| hook | called | arguments | result |
|---|---|---|---|
| `page` (required) | the page resolver, LFO SETUP's names, each UI tick | the track's machine byte in the Part (0 when no bank is loaded) | the PLAYBACK descriptor |
| `tick` | each UI tick, after the pages | none | none |
| `keep` | the Part validator, before stock's (restore 0) and after (restore 1), per signed track | the Part, the track, restore | none |
| `sign` | a track's first signing, after its knobs and the machine change's init: on the working Part, then its battery copy | the Part, the track | none |
| `admit` | a commit that would make another machine's track the client's, after the limit; HOOKS' paste guard and `mc_admit_part` | HOOKS' admit ABI, in registers: `a0` the Part, `d0` the track, `a1` the signature's place (at a commit, the client's signature) | `d0` = 0 to admit, else the refusing message; every other register kept |
| `change` | a change to the client (once the track is signed) and from it (while it still is), in place of the defaults and the init | the Part, its battery copy, the track, 1 entering or 0 leaving | none |

A `change` hook keeps the whole switch: it writes the track's knobs, and
the live lane when the Part is the playing one, on both sides.

A client that needs another stock site claims it itself, as any module does.

## Rules

- A client claims none of the sites above. The ledger refuses a client that
  does, as it refuses any two claims on one site.
- A client's code is its own: no test for other machines, no chain, and no
  row constant, even where it compares stock's list cursor (`0x460e738e`)
  with its row: read `<prefix>_mc_row`
  ([TRAPS.md](../contributing/TRAPS.md#trap-machine-row-constant)).
- A client writes its knob defaults through `<prefix>_mc_defaults`, never
  into the Part itself.
- A machine ported from another firmware keeps its proven bytes: it stays
  outside `CLIENTS` until its author's build is a client.

## Limits

- **Up to eight clients in one remix.** With up to three clients present,
  `mc_pb_table` stays in place at stock `PB_TABLE` (`0x400d5f38`, rows 5 to 7)
  with no `SymbolRef`. Past three clients (`MAX = 8`), `mc_pb_table` moves into
  DRAM (`.data`, pre-populated with stock's five PLAYBACK descriptors plus one
  slot per present client) and `MACHINES` repoints stock's four undisplaced
  `lea 0x400d5f38,%a0` operands (`0x4003a526`, `0x4003c8cc`, `0x4003d136`,
  `0x400585ec`) at `mc_pb_table` while `mc_resolve_pb` and `mc_lfo_pb` load it
  directly.
- **Two machines are not clients:** CX OSC is still on HOOKS's
  `machine_rows` chain, and SYNTH MACHINE is a port. MACHINES conflicts with
  each until it is a client
  (`modules/machines/manifest.py`). WAVE CF, OCTA303 and SAWWW are dual-mode:
  clients when MACHINES is in the remix (sharing `0x400d6438` and `0x4000c634`
  through HOOKS's `flex_render` and `retrig` bridges, alongside GRANULAR, a
  client too, and USB MIDI TRACKS), and HOOKS `machine_rows` participants otherwise.
- **The base is FLEX.** The validator masks a client's knobs with FLEX's
  defaults, so `CLIENTS` refuses another base until it looks them up per
  base.
- **A machine's CPU cost** is bounded by the Part's limit: two added
  machines a Part, every client with a `limit` together (WAVE CF, OCTA303,
  SAWWW, BLACKPYRAMIDS_303 and GRANULAR). DRUMMER and ANALOG BD run on every
  track and are not counted. BLACKPYRAMIDS_303 adds one per DSP core with
  its `admit` hook.
