# NEIGHBOR LINK

NEIGHBOR gains a LINK OFF/ON switch in SRC SETUP. The machine is still named
NEIGHBOR. Its stock audio routing is unchanged; LINK defaults to OFF.

With LINK ON, the neighbour shares its preceding track's trig sequence.
A chain follows its first unlinked source. Masks can be edited from either
track; each physical track retains its own parameters and locks.

With LOCKS selected, a pad plays the source and linked neighbours. CUE may
remain held while changing between those tracks. Group pad copy, paste and
clear include each track's locks. Live recording uses one owner timestamp
and step; the owner's trig mask is published before neighbour locks are
written, preventing adjacent-step locks when a hit crosses a clock boundary.

**Before enabling LINK:** the source replaces the neighbour's trig masks.
Disabling LINK keeps those copied trigs; it does not restore the previous
sequence. Copy the pattern first if you need to preserve independent trigs.
Track length and scale remain independent.

## Implementation

ColdFire only, with no DSP allocation or effect replacement.
LINK occupies native Part offset 0x1ec + 30*track (claimed), so native Part
and KITS operations carry it. The module reads the native machine and setup
fields; it does not change stock Part formats.

runtime.c is the source; runtime.s is its generated GNU-as form. entry.s
wraps the native voice request and trig LED pass. The UI mirror compares
the 80-byte trig-mask block and writes only when needed. Recording has
an explicit one-way mask publication; normal edits keep the two-way path.

The BLACKPYRAMIDS live-request hook is preserved through a selection-specific
Override and direct tail-call. LOCKS is optional. Shared-hook resource claims
remain subject to the normal selection ledger and DSP donor restrictions.

## Tests

Linked ColdFire tests cover recording from either end of the chain,
independent STRT/FX lock values, overlapping pads and native transport.
The shared-hook test checks the BLACKPYRAMIDS voice-entry ABI and ledger.

Author: bkkbrls-del2.

## Generated assembly

From the repository root, with GNU `m68k-elf-gcc`:

```sh
m68k-elf-gcc -mcpu=5475 -O2 -ffreestanding -fno-builtin -fomit-frame-pointer -S modules/neighbour-link/runtime.c -o modules/neighbour-link/runtime.s
```
