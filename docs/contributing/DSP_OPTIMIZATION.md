# DSP optimization: the same sound for fewer cycles

This guide is for anyone making a DSP effect cheaper: a module's author, or
someone tuning another author's module. It says where the cycles go, which
changes buy the most, and how to prove the effect still sounds the same. It
collects what the recent savings passes on the effects and the bus engines
learned. The technique catalogue with every site is
[DSP_AUDIT.md](DSP_AUDIT.md), the per-effect figures are
[CYCLE_SCAN.md](CYCLE_SCAN.md), and the unit's slot costs are
[COSTS.md](COSTS.md).

It covers the DSP only. ColdFire time is [CF_SCAN.md](CF_SCAN.md);
section 6 here covers work that moved between the two processors.

## The budget

A DSP core has **4,532 cycles a sample** (`docs/firmware/CHIP.md`
section 2). It runs four FX1 slots and four FX2 slots, so the worst layout is
four instances of the dearest FX1 effect plus four of the dearest FX2 effect
on one core. A remix passes when that layout stays under 95 % of a frame
([COSTS.md](COSTS.md) "How a remix is bounded"). After the base load, that
leaves **about 9 % of a core a slot** (about 410 cycles a sample) for an effect
that is free to go on every slot.

So the figure to beat is an effect's cost at its **dearest** setting, as a
share of a core, per instance. A saving at the defaults that leaves the
dearest setting alone does not move the bound.

## 1. The order of work

1. **Measure.** Scan the effect at every mode and its dearest settings:

   ```bash
   python3 tools/build/interlock_scan.py "EFFECT" --sweep
   python3 tools/build/interlock_scan.py "EFFECT" MODE=X KNOB=127 --top 20
   ```

   The scan prices the executed path with the core manual's cycle table and
   pipeline stalls, and lists where the cycles above one an instruction go
   (stalls, calls, branches, displaced moves, two-word forms, P reads).
   `make cycles REMIX=<name>` gives the static estimate the build checks a
   remix against. Read [CYCLE_SCAN.md](CYCLE_SCAN.md) "How to read the
   figures" once.
2. **Stamp the reference** on the tree you trust, before you edit:
   `python3 tools/verify/verify_ident.py <module> ref` on `origin/main`, then
   copy `out/ident_<module>_ref.json` into your worktree.
3. **Change the structure first, then the details.** Section 2 has the
   changes that halved a loop; section 3 the ones that trim it. Rescan after
   each step and keep the steps as separate commits, so a failing identity
   check points at one change.
4. **Prove it** (section 5): `verify_ident <module> check`, the module's own
   gate, and the build's form, `rep` and `mpysu` checks.
5. **Record it.** The module's README gets the new cost and words, its
   CYCLE_SCAN.md entry gets the new scan, and the change gets a
   `changelog.d/` entry ("same sound, less DSP load").
6. **Ask the author.** A module is its author's. A PR that changes another
   author's sound code mentions them and waits for their approval before it
   merges, even when the output is bit-identical. One module a PR, so each
   author answers for their own.

## 2. Changes that halve a loop

The largest savings came from changing how a sample loop is laid out, not
from reordering its instructions. Cost by the cycle model, of a core, one
instance, at the dearest setting:

| effect | before | after | the change |
|---|---|---|---|
| bus reverb (BusVerb) | about 35 % | about 17 % | per-block tables, matrix in registers, inline diffusers |
| bus delay (BusDelay), GRAIN | about 43 % | about 14 % | one grain reader for both lines; no exit pad once a frame |
| bus delay (BusDelay), CLEAN | about 22 % | about 6 % | the same |
| RESONATOR | 14.0 % | 6.7 % | the band filter inline, constants and sum in registers |
| VERBERATION | 9.5 % | 5.0 % | the ring walked by four pointers, one coefficient table |
| SHATTER | 8.7 % | 6.0 % | constants in registers, one table a channel, Tcc clamp |
| MODULATION, dearest mode | 8.1 % | 4.3 % | L and R side by side, no calls, modulo rings with the write pointers in registers |
| CHARACTER, TXTR at 0 | 9.3 % | 5.5 % | one loop a stage over the block, one channel after the other where a stage runs out of registers, knob maths skipped at rest |
| CHARACTER, TXTR at 1 to 50 | 11.4 % | 7.6 % | the same, and the codec's two tables replaced by the exponent and a cubic |

Each row below is a pattern that applies to other effects.

### Work out addresses once a block

A tap that adds an offset, masks it and moves it into an address register
pays an add, an `and`, a move and an address-register stall every sample.
When the offsets change only once a block (a knob, an LFO step), compute the
absolute pointers and steps once a block into a small table, and let the
sample loop walk that table in the order it needs the words.

- **BusVerb** lays its read pointers, line state, gains and allpass words
  out once a block at `shared+0x4500`; the sample loop walks tables instead
  of adding and masking offsets.
- **VERBERATION** works out the steps between its lines' cells once a block
  and reads them and its coefficients from one table, in order. Two buffers
  that meet now overlap by a cell, so one pointer serves a read and the next
  line's write.

The table costs a few words of X and the per-block setup (VERBERATION's is
about 40 cycles a sample, spread over the block).

### Inline the hot routine and keep its operands in registers

A `bsr`/`rts` pair is 7 cycles, and a routine that reloads its coefficients
and stores its result on every call pays for that too. **RESONATOR** called
its band filter eight times a sample. It now runs each channel's four bands
as a short `do #4` loop in the sample loop, with the coefficients stepped by
pointer and the running sum in a register. A `do` costs 5 cycles to start,
which is cheaper than four calls and their reloads.

### Keep constants in registers, including the spare N registers

A long immediate (`#>$066666`) is two words and an extra cycle every time it
is loaded. Load it once before the sample loop into a register the loop does
not otherwise use. An N register that addresses nothing in the loop is a
24-bit constant store: RESONATOR holds 0, SCAL's factor and two thresholds in
`n0`, `n2`, `n3` and `n5`, and `r5` holds `$7fffff`, and moves them out in
parallel slots. Say so in a comment at the loop head, so nobody later uses
those registers as addresses. **SHATTER** went a third cheaper mostly this
way: its constants sit in registers and in one table a channel.

### Work left and right side by side

A one-channel chain waits on itself: each step needs the result of the one
before, so the core idles between them. Two channels' chains are
independent, so interleave them: left's multiply, right's multiply,
left's store, right's store. One channel's arithmetic then fills the cycles
the other waits. BusDelay runs its two lines side by side this way, with
their ramps walked in one state table, and its sample loop has no stall
left above one cycle. The same goes for a pair of filters, a pair of taps,
or any two copies of one chain in a loop.

### Delay lines as modulo rings, write pointers in registers

A delay line addressed by adding an offset and masking it pays for the add,
the mask and the move into an address register every tap. Set the line up
as a modulo ring (an M register sized to the line, set outside the sample
loop) and keep its write pointer in an R register across the loop: a tap
`i` samples back is then one `lua (r2)-n2,r5` with `i` in `n2`, and the
write is a post-increment store. Compute swept delays once a block and mask
them to the ring, because a `lua` wraps one turn only (T17;
[trap-lua](TRAPS.md#trap-lua)).

### Compute shared work once

When two channels or two lines need the same value, compute it once.
**BusDelay**'s two lines each latched the same grain scatter, window and
read advance into their own records; one loop now computes them once and
reads both lines. The same idea at the remix level: KEYBUS publishes each
track's block peak and mean square once, and VCA160 reads that word instead
of running its own tap.

### Do event-rate work only on the event

BusDelay's grain latch runs only on the sample where a grain wraps, not every
sample. Any work that changes on an event (a grain boundary, a trig, a
block's knob decode) belongs behind that event.

### Spread a search across blocks

Work that only has to finish before it is needed can be done a piece a
block. BusVerb's shimmer chooses the distance between its two read heads by
searching 128 lags for the one where its input repeats itself best; it
tries one lag a block and uses the best one at the next handover. The
search costs about 10 cycles a sample instead of a whole search's worth on
one block.

### Fuse passes over the block

RESONATOR and SHATTER used the shared peak limiter's separate pass to find
the block's peak. Both now measure the peak inside their own sample loop
(`tools/remix/peak_limiter.py`, `collect=False`), so the block is read once.

### Conditional transfers instead of branches

A short branch is 4 or 5 cycles, and one not taken delays the next decode by
1. A clamp or a select done by `cmp` and a Tcc (`tlt`, `tgt`, `tge`) costs
one cycle each and has no branch. SHATTER's clamp is now a Tcc pair
where it was a sign branch. Read
[trap-tcc-pair](TRAPS.md#trap-tcc-pair) and
[trap-a2-stale](TRAPS.md#trap-a2-stale) first.

### Skip work that provably does nothing

- BusVerb skips its shimmer heads while SHMR is 0 and the line is silent.
- RESONATOR with LIM 0 skips the limiter's envelope and gain path
  (`; CYCLES_FORWARD_BRANCHES` in the header tells `cycle_count.py` to price
  the worst path).
- CHARACTER skips its fold at rest, and its knob glides, decode and ramps while
  no knob moves.
- DISTORX at its bypassed setting costs about 4 cycles a sample.
- An OCTA303 SEAM voice whose VCA has stayed closed sleeps: the DSP repeats
  the chain's last word for about 12 cycles a sample instead of 485 to 826.

A skip lowers the typical load, not the bound: the bound is priced at the
dearest setting, where nothing is skipped. It is still worth having,
because a lighter typical frame leaves room for everything else. A skip must
leave the output and the persistent state exactly as the full path would
(a held last word, a zeroed line), or it is a change of sound.

### Drop work the context no longer needs

BusDelay hosted on a track's FX2 slot pads its exit by 8,192 cycles (11 % of
its core) so the dispatcher's copy of track 1's block stays out of the
ColdFire's read-back. Under AUX FRAME the engines run once a frame after
track 4, where no copy follows, so the pad goes, and so does the host-input
work for an input that is always silence. Before keeping a cost, check why
it was added and whether that reason still holds where the code now runs.

## 3. Changes that trim a loop

Once the structure is right, the scan's stall and form figures are what is
left. These passes each saved 1 to 15 % of an effect's cycles, and the gains
add up across a remix. Every technique has a row in
[DSP_AUDIT.md](DSP_AUDIT.md) section 2 (T01 to T34) with the sites found.

- **Fill the waits.** An ALU result moved by the next instruction costs one
  idle cycle (T25). An address register written by a move and used within
  three cycles costs up to three (T26). Move independent work between them;
  in a chain of taps through one `nN`, load each offset right after the
  previous access, not just before its own (T33: up to 3 cycles a tap). Fold plain moves into the parallel slots of the arithmetic beside
  them (T16). This is the "fewer waits" pass that SPECTRUM, VIBRATO and
  TRANSIENT took (TRANSIENT 5.9 % to 5.4 %).
- **Walk state by pointer.** `x:(r7+d)` is 2 cycles (3 with a two-word
  displacement); `x:(r3)+` is 1 (T14). Effects that address their state from
  r7 (VOID, LOFI2) have 88 to 94 cycles a sample of displaced moves left. Lay the state block out in the order the loop reads it.
- **One-word constants.** A data-register move of a constant whose low 16
  bits are zero has a one-word form (`move #$40,x0` loads `$400000`, T31). An
  `add`, `sub`, `cmp` or `and` of 0 to 63 has a 6-bit form (`add #$1,a`,
  T34). One word and one cycle each.
- **Advance the frame on the last stores** (`(r0)+n0` on the store), not with
  a `lua` (3 cycles) or `#>$2,n0` / step / `#>$1,n0` (about 8 with stalls)
  (T19).
- **Hoist** a `move #imm,nN` and any loop-invariant load above the sample
  loop (T05), and drop a reload of a value still in a register (T11), never
  across a label another path enters.
- **P reads.** A `movem` or `p:` read every sample may cost up to 6 cycles.
  Where the build puts the module's `ptable` decides whether the read is P or
  X; read the build report before rewriting the reads (T28, T30).

**Price a pass in cycles, not instructions.** Replacing two steps with one
`lua` saves an instruction and costs a cycle. **Prefer the order whose
instruction forms are stock**: a form no stock site runs needs a row in the
chip-form register before the build accepts it
([trap-chip-form](TRAPS.md#trap-chip-form)), and the order with one wait
left is often the better change.

## 4. Where the code runs

- **Internal P before the shared window.** An effect that runs from the
  shared window (`0x30000..0x3ffff`) costs about one more cycle for every
  word it fetches, so an ordinary one-word instruction costs 2 there. The
  cycle model prices internal P; add the fetched words for a window effect.
  CHARACTER TUBE at its dearest is 7.6 % of a core from internal P and about
  13.2 % from the window; MODULATION PHSR 4.2 % and about 7.7 %. Two cores
  fetching from one 8K block also contend (`docs/firmware/CHIP.md`). Keep a
  hot sample loop in internal P where the layout allows
  ([PLACEMENT.md](PLACEMENT.md)).
- **In the window, executed words are cycles.** Every word the loop
  executes costs a cycle more there, so a rewrite that executes fewer words
  pays twice: fewer instructions, and fewer fetches. A two-word form (a long
  immediate, a long displacement) costs 2 more there, not 1.
- **Words cost space too.** Inlining and unrolling add words. Words take window
  space, and a smaller effect can free a home for another: shrinking
  MODULATION let SHATTER's first loading place end before track 4's FX2
  buffer, where an FX2 delay or reverb could have overwritten its table. The
  demand pump refuses an effect that runs past its block. A demand-loaded
  effect's words are also copied in slices over frames when a track first
  uses it ([DEMAND_LOADER.md](DEMAND_LOADER.md)), so a
  bigger effect starts a little later. The audit's accept rule: take a
  change that saves cycles and adds no words, or saves words and adds no
  cycles; a trade is the author's call.
- **An effect that cannot fit four a core** declares
  `DspSection.max_per_core`, and an effect that only works on FX1 declares
  `Claims(fx1_only=True)`; `cycle_count.py` prices the remix with them.

## 5. Proving the sound is the same

Every change in this guide is meant to be **bit-identical**: the same
arithmetic in another order or spelling. The proof:

- **`verify_ident`.** `python3 tools/verify/verify_ident.py <module> check`
  renders the module on its own slot and the other, on both payloads, at the
  unit's 16-sample block and others, for 2 s, with every knob ramped, stereo,
  the split call, and the manifest's `dear` settings, and compares the
  instance block `r7 $00..$83` after every block as well as the audio. A
  state word the rewrite stopped writing on purpose (a scratch word a
  register now holds) is named with `--scratch`; say so in the PR. A module
  whose generic settings never engage it needs `dear` in its manifest, or
  the gate compares its dry pass.
- **Random renders.** Beyond the fixed matrix, render random knob settings,
  block sizes and inputs against the reference build and compare. The fixed
  matrix has missed real faults before (DSP_AUDIT.md section 6).
- **The module's own gate** (`tools/verify/verify_<module>.py`) and
  `make verify-docs`.
- **The build's checks**, which fail the build, not the sound:
  `verify_dsp_forms` for a form no stock site runs,
  `tools/build/norep.py` for a `rep` in `init` or `proc`, the label-prefix
  check, and the `mpysu` audit. A rewrite that adds or removes an `mpy`
  that the assembler encodes as `mpysu` must update the module's count: in
  its manifest (`DspSection.mpysu_audited`), or in `build_bus.py`'s
  `MPYSU_AUDITED` table for a module that still has a row there.
- **Disassemble what you assemble** ([trap-asm](TRAPS.md#trap-asm)): `tfr`,
  `cmp` and some `mpy` operand orders assemble to other instructions without
  a warning.
- **Keep the build change separate.** A change under `tools/build/` must
  pass `refhash` (every image unchanged), and a change to a module's sound
  code changes images. A pass that needs both goes in two PRs, the build
  half first (moving a module's `mpysu` row into its manifest is the usual
  case).

The traps that bite a rewrite most are listed in DSP_AUDIT.md
"Rules every rewrite keeps".

## 6. Moving work between the DSP and the ColdFire

Sometimes the saving is to move the work, not shorten it.

- **To the DSP: OCTA303 SEAM.** The voice's chain after the oscillator (the
  filter, the VCA and the voice's effects) runs on the DSP, which takes most
  of the voice's ColdFire work away. The DSP pays 485 cycles a sample a voice plain and
  up to 826 with every effect on (10.7 % to 18.2 % of a core). Its sleep
  (section 2) brings a silent voice to about 12. Its 2,755-word table goes in
  the stock curve bank, which needs DJ EQ out of the remix, so the release
  remixes do not carry it ([modules/octa303-seam](../../modules/octa303-seam/README.md)).
- **To the ColdFire: the stock DELAY** runs on the ColdFire in a per-track
  ring of about four seconds; its DSP entry is a passthrough stub. A delay
  longer than an FX2 slot's buffer holds belongs there.
- **A long delay on the DSP** fits a slot's memory only by giving up
  bandwidth or resolution: store the line at a lower rate (a low-pass, then
  every Nth sample) so long times lose their top end, or pack two short
  samples into each 24-bit word. Both change the sound, so they are design
  choices for the effect's author, not savings.
- **The WAVE DSP effect** (about 33 % of a core a slot, overloading the unit
  on eight tracks) was replaced by the WAVE ColdFire machine.

Move work to the DSP when the ColdFire frame is the bottleneck and the DSP
has room on the cores the voice uses; move it to the ColdFire when it needs
more memory than a slot has. Either way the work must fit beside the
dearest layout of the other processor, not only beside an empty one.

## 7. Checking the number on a unit

The cycle model reads about 3 % above the unit on average, and never more
than 0.2 % below it ([CYCLE_SCAN.md](CYCLE_SCAN.md) section 1). It prices one
block, so an effect whose work changes over time (STUTTR) is priced at one
moment, and it prices internal P: a window effect pays about one more cycle
for every word it fetches (section 4), and with that added the model lands
within about 0.6 points of the slot costs LOAD METER reads.

To read a saving on a unit, put the effect on all eight tracks of one slot
and read the busier core on LOAD METER, before and after. A core then carries
four instances, so the change a instance is the difference divided by four.
For RESONATOR the busier core fell from 81.4 % to 53.3 %, 7.0 points an
instance against the model's 7.3.

## 8. Testing per frame

The unit fails on one frame, not on an average. A frame is 16 samples
(362.8 µs), and a core that runs past it stops the audio, sometimes until
a power cycle ([FAILURE_MODES.md](FAILURE_MODES.md)). The cycle model and
the slot catalogue both give a typical frame. Test the dearest frame too
when an effect's work changes from frame to frame: a grain wrap, a
per-block knob decode, an LFO table step, an init on a changed id, a skip
that switches off, or a frame hook.

- **The spread across blocks.** `dsp_host -meter FILE` prints, per core,
  the maximum and the mean instructions a block
  ([tools/harness/README.md](../../tools/harness/README.md)). They are
  instructions, not cycles, so a floor. A maximum well above the mean
  means some blocks do event work; find which.
- **Scan the dear block.** `interlock_scan.py` prices one block (block
  263). For an event path, trace the block where the event happens
  (`dsp_host -diff` picks the traced block; [CYCLE_SCAN.md](CYCLE_SCAN.md)
  section 6) and check that block against the budget, not the steady one.
- **Read the peak on a unit.** LOAD METER keeps each core's busy time per
  frame with its peak, and each effect slot's last, mean and maximum call
  cost. BRAIN > PERFORMANCE shows `DSP0` and `DSP1` with a peak mark;
  `tools/hw/load_meter.py --for 20 --json out.json` polls it over USB and
  summarises the mean and the worst. The catalogue keeps the mean, so an
  effect whose load moves (STUTTR: 4.6 % mean, 5.65 % at its maximum) needs
  its maximum read as well. The peak holds since the screen was last
  opened, so open it just before the run.
- **Replay a project.** `make frames PROJECT=<dir> DSP=1` stages a project,
  plays it in the port with both DSP cores running, and reports the hottest
  and calmest windows and what the ColdFire ran in each
  ([CF_SCAN.md](CF_SCAN.md)). Its counts are ColdFire instructions. Use it
  when a DSP change also moves ColdFire work (a record, a seam, a
  hand-over), or to reproduce a reported overrun without a flash.
- **Frame hooks** (LOAD METER, DLCOPY, KEYBUS, the AUX FRAME engines) run
  once a frame, so the scan does not price them and a cycle saved there is
  worth about a sixteenth of one in a sample loop. Their cost shows in
  LOAD METER's busy time. Long work on core B goes at the frame's end
  ([trap-frame-head](TRAPS.md#trap-frame-head)), and a large job is split
  across frames, as DLCOPY copies a demand-loaded effect in slices.

## 9. Where the next savings are

The effects over the 9 % a slot, by the cycle model at their dearest
setting, and the change that fits each ([CYCLE_SCAN.md](CYCLE_SCAN.md)
section 3 has the sites):

| effect | cost | what is left | the change that fits |
|---|---|---|---|
| VOCODER | 26.3 % | P reads 151, arithmetic stalls 127, displaced moves 96 | the band table into X once a block; walk the state |
| CHARACTER TXTR | 15.4 % | arithmetic stalls 88, P reads 41 to 61 | the tables into X; break `chtx2`'s serial chain across channels |
| LOFI2 | 14.1 % | displaced moves 88, arithmetic stalls 59 | walk the state by pointer |
| BBD | 11.5 % | displaced moves 50, arithmetic stalls 40 | walk the state by pointer |
| VOID | 10.9 % | displaced moves 94, arithmetic stalls 46, branches 36 | walk the state by pointer; Tcc for the short branches |

The pattern of section 2 applies to all of them: the remaining cost is
mostly per-sample addressing and reloads, which a per-block layout and
registers remove.
