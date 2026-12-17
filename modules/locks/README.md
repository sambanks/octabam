# LOCKS

Sixteen playable parameter snapshots on an audio track. Each pad keeps its own
SRC, AMP, LFO, FX1 and FX2 page-1 locks. Empty pads are silent and green;
pads with locks are red; the last played pad is yellow.

| gesture | result |
| --- | --- |
| FUNC + UP/DOWN, select LOCKS | enter the audio trig mode |
| pad | play its assigned locks |
| CUE held, pad selected, encoder turned | edit that pad's parameter lock; assigned values are grey |
| CUE held, encoder pressed | remove that parameter's lock and grey highlight |
| pad held + REC / STOP / PLAY | copy / paste / clear the pad |

A new pad starts from the track's live settings. A sounding pad does not donate
its locks to another pad. Releasing an audition while CUE is held cancels its
retriggers before restoring live settings. Live recording writes pad locks to
the step.

With NEIGHBOR LINK, source and neighbour share pads and sequencer. Parameter
values remain per physical track. Pad copy, paste and clear cover the linked
group. CUE may remain held while switching between source and neighbour.

## Storage

The storage engine has independent working and saved snapshots. Snapshots follow the Kit through lifecycle callbacks and the public
Kit lookup, not private KITS fields. Kit copy uses an immutable snapshot;
paste, clear, clone and undo carry the associated LOCKS data.

STORE owns project events. locks.work holds working state; locks.strd is the
saved-project copy. The sparse, versioned sidecar has a CRC. A rejected file
is protected from writes. STORE recovery supports ignore, overwrite, or
backup to locks.bak before overwrite. Recovery choices defer disk work until
the next STORE save; a failed backup leaves the original protected. A flag that guards uninitialised sample RAM lives
in the loaded data section; startup does not assume runtime .bss is zero.

## Composition

ColdFire only: no DSP effect, stock machine or audio routing is replaced.
Requires STORE and upstream KITS. NEIGHBOR LINK is an optional companion. Declared LED
and name-lookup bridges preserve CHORDS FACTORY and BLACKPYRAMIDS handlers.
BLACKPYRAMIDS still has its own existing SPRING REV donor conflict.
Other combinations remain subject to the normal selection ledger.

## Tests

The manifest declares host scope/storage/clipboard tests and linked ColdFire
startup, Kit callback, recording, overlapping-pad and transport tests.
`tools/verify/verify_locks_shared_hooks.py` checks the compatibility ledger
and the shared LED, label and voice-entry bridges. Upstream
`tools/verify/verify_kits.py` covers the native KITS lifecycle.

Contributor: bkkbrls-del2.

## Generated assembly

Use GNU `m68k-elf-gcc` for ColdFire 5475. From the repository root:

```sh
for unit in link live-base midi-map storage; do
  m68k-elf-gcc -mcpu=5475 -O2 -ffreestanding -fno-builtin -fomit-frame-pointer -S modules/locks/$unit.c -o modules/locks/$unit.s
done
```

`storage.c` includes `persistence.c`; do not compile it as a separate unit.
The `.s` files are checked-in generated output, and the `.c` files are authoritative.
