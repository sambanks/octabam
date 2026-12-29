# The trap register

Mistakes in the code, the build, the emulators and the harness that have
cost real work. Each entry states the symptom, the cause, the fix, and the
gate that now catches it. `AGENTS.md` keeps a one-line index with a link
into each entry; `FAILURE_MODES.md` is the register of faults seen on a unit.

Add a new trap here the moment it costs real work, and add its one-line
index entry in `AGENTS.md`'s trap index.

<a id="trap-detour-interior"></a>
### A branch can enter the middle of a displaced instruction span

**Symptom:** MIDI TRACK → CHROMATIC raised VEC 04 at `0x400bf10a`, the LCD surface.
Reproduced under the port: stock's MIDI branch at `0x400449b6` enters
`0x400449be`, a `movel d0,sp@-` shared with the audio drawer. The quantizer's
eight-byte detour at `0x400449b8` replaced that push with a NOP; its runtime
replays it for audio, but MIDI bypasses the runtime. The formatter then
pops four bytes too many, and the drawer returns into its surface argument.

**Fix and gate:** the integration installs a six-byte jump over only the
audio load, leaving the shared push stock and claiming it with `Keep`.
The author's runtime is unchanged. `verify_quantizer_ui` selects CHROMATIC
through the panel in audio and MIDI on both models. Inspect incoming
branches before taking any instruction span for a detour.

## Traps that have already cost real work

<a name="trap-asm"></a>

### The assembler mis-encodes instructions, silently

**The assembler mis-encodes instructions, silently.** `dsp_asm` encodes
`tfr a,b` as `rnd b`, and **any `mpy` operand order it doesn't know as
`mpysu`** — found with `mpy x0,y0`, confirmed for `mpy x1,y1`
and `mpy x0,x1` too (every shipping site is audited safe because its second
operand is always positive, which is the only reason the engine works; the
sites are counted per module in `build_bus.MPYSU_AUDITED` or the module's own `mpysu_audited`, and every `assemble()` round-trips its bytes through the disassembler and
stops on any other mismatch or on a count that differs from the table). `mpysu` treats the SECOND operand as unsigned, so
a negative multiplier there is silently corrupted. `mpy x0,y1` and
`mpy y0,x0` encode signed. Both assemble clean and do the wrong thing.
**Disassemble what you assemble** when a result surprises you — and always
for a new `mpy` whose second operand can go negative. A related family bit
us in shipping code: `cmp a,b` had encoded as `max a,b`, which updates only
the C bit while `blt` tests N^V. **Until it had no encoding
for a data-ALU op with two parallel moves** (XY, X:R, R:Y, class II):
`clr`/`add`/... with one were InvalidInstruction, and `mpy`/`mac` fell
to the non-parallel `mpysu`/`macsu` with both moves dropped (`mac
x1,y0,b x:(r1)+,x1 y:(r7)+,y0` -> `0126a6`; the chip word is `f4f9ea`).
`move x:(r1)-n1,x0 y:(r7)+,y0` encoded `(r1)` (`f0e100`): the XY form
has no `(Rn)-Nn`. Against the stock payloads (A+B) the old `dsp_asm` got
0 of 688 ALU+XY lines right (605 wrong, 83 refused) and 0 of 258 X:R/R:Y
lines; the patch makes all 946 the stock word and leaves the result for
the other 12,079 stock lines unchanged. A move token with no encoding is now
InvalidInstruction, and the round-trip compares every operand field,
parallel moves included. **And it emitted only
the TWO-WORD displaced move**: `move x:(r7+$15),a` assembled to
`0a77ce 000015` where the chip (and every Elektron payload, 533 sites in A)
has the one-word `0257de` for displacements −64..63 with a data-ALU
register. `tools/patches/dsp56300.patch` adds the one-word form; every
word or cycle number recorded for a displaced move before that date is 2
where the assembler now emits 1 (the emulator's own cycle table prices the
forms 3 and 2; hardware timing of the one-word form under OUR code is
unmeasured — stock runs it every frame). **THE BINARY IS NOT THE SOURCE:**
the encoder lives in the vendored `assembler.cpp` behind that patch, and
a `dsp_asm` built before it silently emits the two-word form for every
site — five images (8–12) and every price quoted with them
were ~800 words / ~500 cycles heavier than the tree said, found only when
another session's FREE table did not match. After any change under
`tools/patches/`: `make dsp-repatch` (`scripts/setup.sh` does not
re-patch a built tree; it stops when the tree lacks the current patch),
then `make emu-cf`; after one under `tools/harness/dsp_host/`:
`scripts/setup.sh`. `make check-asm` expects `0257de` for `move
x:(r7+$15),a` and `f4f9ea` for `mac x1,y0,b x:(r1)+,x1 y:(r7)+,y0`.

<a name="trap-a0"></a>

### Reading `a0` exposes the fractional left shift that reading `a1` hides

**READING `a0` EXPOSES THE FRACTIONAL LEFT SHIFT THAT READING `a1` HIDES.**
`mpy` aligns the Q46 product into Q47, so `a1` is the plain fractional
product — which is why "mpy does not double here" is true, and stays true,
for every module that reads a1 (all of them). Read the LOW
word instead — the idiom for turning an integer product into a wrapping
ramp — and you see the RAW 48-bit content, shift included, so the effective
integer scale is **2× your multiplier**. Nimbus's grain window is one
`mpy phase,2^(23-k)` plus `abs`; written with the arithmetically obvious
`2^(24-k)` it assembled, rendered, and made a perfectly plausible granular
noise while running the window at DOUBLE RATE, which put the two grains of
each pair in phase instead of interleaving. Found by a DC gate, not by ear
and not by any existing check: two triangle windows a half period apart sum
to exactly 1, so **DC in must come back flat** — it came back with 2×-DC
ripple, and went flat (−122 dB) when the multiplier was halved. If you use
a0 for anything, pin it with a test whose arithmetic you can predict exactly.

<a name="trap-asr-a0"></a>

### `asr #n,a,a` shifts the low bits into `a0`, and Z is set only when all 56 bits are zero

**`asr #n,a,a` SHIFTS THE LOW BITS INTO a0, AND Z IS SET ONLY WHEN ALL 56
BITS ARE ZERO.** A ramp step written as `sub x0,a / asr #6,a,a / teq y1,b`
("a step that rounds to 0 snaps the run value onto its target") never
snapped: a1 was 0, a0 held the shifted-out remainder, Z stayed clear, and
every ramp sat up to 63 LSB under its knob for good (found
by `make verify-one-bus`: a host's send at 100 was not bit-identical to a
SEND's at 100). The same a0 remainder breaks `add x0,a / cmp x0,a / teq`
(a 56-bit compare). Reload the step clean before testing it — `move a,x1 /
move x1,a / tst a` — the one-word `move a,x1` drops a0. Sister of the
"reading a0" trap above: the low word carries what a1 hides.

<a name="trap-a2-stale"></a>

### A logical op on an accumulator leaves the extension byte stale, and the next store saturates

**A logical op (`and`/`or`/`not`/`asr`-as-mask) on an accumulator leaves the
extension byte (A2/B2) STALE, and the next `move a,x:` SATURATES to full
scale.** Building a sign mask with `move a,b / asr #$17,b,b / not b` and
storing the result writes `0x7FFFFF`, not the bits you computed — the
store's limiter sees A2 inconsistent with A1's sign and clamps. This cost a
long session on the gated-reverb envelope: a branchless mask-select looked
correct and disassembled correctly but pinned the gate open, because every
masked value saturated on store. **Fix: don't hand-roll sign masks. Use the
conditional-transfer ops** — `tmi x0,a` (floor to 0 if negative), `teq x0,a`,
`tpl`/`tge` — which move a CLEAN register into the accumulator, so no A2
staleness. A plain `move #imm,reg` does NOT disturb the condition codes, so
the `sub`/`tst` that sets the flag survives to the Tcc. (This is also why the
sample loop stays branch-free: Tcc replaces the branch AND avoids the trap.)

<a name="trap-tcc-pair"></a>

### A Tcc pair that shares one compare is broken by any arithmetic between them

**A Tcc pair that shares ONE compare is broken by ANY arithmetic between
them — and nothing at the second site looks wrong.** The branch-free idiom
here is `cmp`/`tst` once, then several `Tcc`s that all read the same
condition codes, relying on the fact that MOVES do not disturb them. That
holds until someone inserts real work in the middle. GRAIN's two scatter
latches (line L, line R) shared one wrap flag; adding a density gate
containing `clr b` and `tst a` between them left line R testing garbage, so
it re-latched a random read position EVERY SAMPLE instead of once per grain.
That is broadband noise, and it was audible as a hiss **on the right channel
only** — found by ear (13 Aug), not by any check, because `make check` and
the bit-identity gate were both green: the code was deterministic and every
mode still assembled. Fix: park the compare's RESULT in a scratch slot and
restore the flag with `tst` before each Tcc that needs it. **When you add
anything to a block, check what the code BELOW it assumed about the
condition codes** — the dependency is invisible at the point you edit, and
`clr`, `and`, `abs`, `tst` and every arithmetic op all set them. Same family
as the A2-staleness trap: legal instructions, correct-looking source, wrong
machine behaviour.

<a name="trap-move-tfr"></a>

### An accumulator-to-accumulator `move a,b` limits; `tfr a,b` moves all 56 bits

**AN ACCUMULATOR-TO-ACCUMULATOR `move a,b` LIMITS; `tfr a,b` MOVES ALL 56
BITS.** A parallel `tfr x1,a  a,x:(r3)+` written to replace `move a,x:(r3)+ /
move a,b` differed on the bit-identity gate whenever `a` exceeded 24 bits
(Modulation's LINE loop; encodings confirmed by disassembly,
found by bisecting one item). The two are interchangeable only when the
source is known to fit.

<a name="trap-tcc-operands"></a>

### `Tcc` takes a register source, never an accumulator, and `clr` takes an accumulator, never a register

**`Tcc` takes a REGISTER source, never an accumulator, and `clr` takes an
accumulator, never a register.** `tpl b,a` and `clr x0` are both
InvalidInstruction — caught at assembly, which is the cheap case, but they
look plausible enough to write repeatedly. Move the value through `x0`.

<a name="trap-lua"></a>

### `lua (rN+d),rM` takes d in −64..63, and `dsp_asm` wraps anything larger silently

**`lua (rN+d),rM` TAKES d IN −64..63, AND `dsp_asm` WRAPS ANYTHING LARGER
SILENTLY.** `lua (r7+$46),r5` assembled to `0x042765`, the same word as
`lua (r7-$3a),r5`, and the round-trip disassembly cannot object (a `lua`
is a `lua`): Modulation's TONE glide read and wrote 58 words BELOW its
block for one build (caught by `verify_modulation`'s
reference gates, not by the build). Past ±63 use `move r7,r5 / move
#$46,n5 / move (r5)+n5`, the form the streams already use.

<a name="trap-label-prefix"></a>

### `dsp_asm` resolves labels by prefix, so no new label may have an existing label as its prefix

**`dsp_asm` resolves labels by PREFIX, so no new label may have an existing
label as its prefix.** Adding a loop labelled `warmz2` next to the existing
`warmz` assembled to

```
do #<$40,>$13632     ; 064080 013631      (should have been 001374)
```

— `warmz`'s address `0x1363` with the leftover `2` appended. The loop branched
into hyperspace and `dsp_host` SIGSEGVed with no diagnostic. Same family as the
three above: clean assembly, wrong machine code. Found after three
wrong guesses (emulator memory limits, buffer alignment, a stale modulo) that
were all *reasoned about* rather than disassembled. **Disassembling first would
have cost one step instead of four** — the rule above is not advice.

Gate: `tools/build/nolabelprefix.py` (called by `build_bus.assemble_syms`; test `tools/verify/tests/test_label_prefix.py`) refuses a source that defines a label that is a prefix of another. It sees only labels at the start of a line, and only within one `assemble_syms` source; the disassembly check cannot see this trap (it decodes the bytes `dsp_asm` wrote).

<a name="trap-markers"></a>

### Build-time markers and base literals count when they appear in comments

**Build-time markers and base literals count when they appear in COMMENTS.**
`build_bus.py` census-checks the number of `$30000` literals in the delay
source and requires exactly one `; DMODE_OVERRIDE` / `; DINT_OVERRIDE`
marker — and the substitution is a blanket text replace over the whole file.
Writing *about* either in a comment trips the guard: both happened while
documenting stage 5/6 (a comment explaining why mode 3's immediate must be
decimal spelled the hex out; another explaining the override marker spelled
the marker out). The build refuses, loudly, which is the guard working —
describe them in prose instead of spelling them. The same goes for
`; ROTLATCH` and `; ROTINIT`: the build substitutes a body at the FIRST
occurrence, and a housekeeping comment that said "the
ROTLATCH check" took the tracker body while the real marker stayed a
comment -- no client on either payload resolved its write offset, and
`verify-bus` read it as every server's client count changing.
`_marker_once` refuses a second occurrence of `; ROTLATCH`, `; ROTINIT` and
`; XBUS_GATE`; the `; HOSTGUARD`, mode-override and delay-override markers are
counted to exactly one before they are replaced.

<a name="trap-chip-form"></a>

### An instruction form the chip has never run is not proven by the port

**A DSP FORM SHIPS ONLY IF A STOCK PAYLOAD RUNS IT OR A ROW IN THE
INSTRUCTION-FORM REGISTER (`docs/firmware/CHIP.md`, section 1) APPROVES
IT.** The assembler encodes it, the vendored emulator decodes it the same
way, and the chip may not — the port proves nothing about a form the chip
has never run. Image 44 wedged on its first block on four
one-word displaced Y stores (`move a,y:(r3+$1)`), a form with no site in
either stock payload; the X form has 533. The pin is not to the form
alone: image 45 used `move a,y:(r3)+`, which stock runs, and wedged the
same way (FAILURE_MODES "Sequencer stuck on step 1", cause inferred) —
which is the point: the port showed it for neither form. Before using a
form, grep it in `out/dsp/payload_*.asm`
(`tools/build/dsp_disasm_all.py`); no precedent means a hardware probe
first and then a PR adding the register row with the evidence, or the form
everything else uses.

What now gates it: `verify_dsp_forms` in `make check` refuses a form with
no stock site, no register row and no module at `Level.UNIT`
(`docs/contributing/TESTING.md`). `verify_cf_forms` reports the ColdFire
forms with none of the three (`docs/contributing/COLDFIRE_FORMS.md`); it does
not refuse them yet.

<a name="trap-rep-dma"></a>

### No `rep` in an effect's `init` or `proc`, and no dense X work in a DMA's 8K block

**NO `rep` IN AN EFFECT'S `init` OR `proc`, AND NO DENSE X WORK IN A DMA'S
8K BLOCK.** Neither stock payload contains a `rep`. A `rep` cannot be
interrupted, and the host-command handlers that arm the ColdFire's DMA must
answer at once: JamCones' BBD delay on T1 crackled core B and then silenced
tracks 1-4, and Zac's MKI voice tore the read-back and wrote
ColdFire RAM out of place; `do #n,>l / div x0,a / l:` is bit-identical and
fixed both. Separately, core work that hammers the memory partition a DMA
channel uses stalls the DMA (core 0: `X:$0000-$1cf`, `$2000` and `$4000`
host buffers, `$8000` ESAI): a muted track leaking into MAIN, outputs stuck
one-sided. The port models neither. `docs/contributing/FAILURE_MODES.md`
has both entries; `tools/build/norep.py` makes the build refuse a `rep` in any DSP source.

<a name="trap-spec-xbus"></a>

### `SPEC=1` requires `XBUS=1`

**`SPEC=1` requires `XBUS=1`.** Without it the accumulators stay in core-private
memory and each half of the tracks can reach only its own core's server — worse
than today, **and it still makes sound.** The build guards this. Do not ungate it.

<a name="trap-track-core"></a>

### The track↔core mapping is inverted from old assumptions

**The track↔core mapping is INVERTED from old assumptions**: payload A serves
**tracks 5-8** (BusVerb), payload B serves **tracks 1-4** (BusDelay).
Measured via the MrkVerb32 marker flash, after the assumption cost
two flashes and a session chasing "R13 is dead" (it was alive on tracks 5-8).
Kept deliberately: delay on low tracks, reverb downstream. Test the reverb on
**track 5**, not track 1.

<a name="trap-send-knobs"></a>

### SEND's `DEL` and `REV` are separate knobs

**SEND's `DEL` and `REV` are separate knobs**: `x:(r6+0)` and `x:(r6+1)`
(again; one knob from 6 Sep). Driving the wrong one
renders silence, which reads as a broken algorithm.

<a name="trap-formatter"></a>

### A descriptor's display formatter overrides its value count, and a cloned descriptor inherits the donor's

**A DESCRIPTOR'S DISPLAY FORMATTER OVERRIDES ITS VALUE COUNT, and a cloned
descriptor inherits the DONOR's.** A slot can carry a correct count, default,
name and enable bit and still draw as something else entirely — or as nothing
at all. Found on the 17 Aug flash: BusDelay clones SPRING REV, the formatter
fix-up in `build_bus.py` was gated to the reverb, and three of six page-2
slots drew wrong. WOW inherited SPRING TYPE's word-label renderer whose table
has THREE entries, was asked to draw 0..127, and **drew no knob at all**;
MODE inherited SPRING BAL's bipolar pair and drew as a balance dial reading
−64…−60 instead of a 5-way select. Every existing check passed, because every
field they checked was right. `verify_menu` now checks the renderer against
the count (`count < 128` → the enumerated pair with `0x12a` zero; `128` → both
formatters zero). **The general form: when you clone a descriptor, every field
you did not explicitly write is the donor's, and some of them outrank the ones
you did.** Same family as "a slot can draw a knob and publish nothing" — the
panel and the DSP are separate mechanisms and neither validates the other.

<a name="trap-unicorn-frac"></a>

### Stock Unicorn halves every ColdFire fractional-mode multiply and adds where `msac` subtracts

**STOCK UNICORN HALVES EVERY ColdFire FRACTIONAL-MODE MULTIPLY AND ADDS
WHERE `msac` SUBTRACTS, and the firmware runs its EMAC in fractional mode
(`MACSR = 0x20`).** Unicorn 2.1.4 computes `macl`/`macw` under `F/I = 1` as
an UNSIGNED product `>> 32` where the MCF5445x does a SIGNED product `>> 31`
(the 2.62 product shifted left one bit, upper 40 bits accumulated), and it
reads the MAC/MSAC bit from the opcode word where ColdFire keeps it in the
extension word, so every `msac` accumulated with the wrong sign (the
sequencer's frame builder is one). One defect, three symptoms that were each
investigated as firmware behaviour for a day: the recorder length converter wrote 10,336 for Bryan's 20,672
(explained away as "2-sample units"), the recorder's block walk stalled at
3,072 samples ("needs a DSP position feed"), and the sequencer's per-frame
timing byte advanced 8 per 16-sample frame, which dropped half the tempos'
recorder trigs ("nothing re-locks the step clock", plus a compensation
lever). The firmware's own reciprocal tables (`0x80003c20`: 2^31 / block
size) said which side was wrong. `emu_bringup.emac_selftest` pins the
semantics; `scripts/build_unicorn.sh` builds the fixed
library (`tools/patches/unicorn_emac_fractional.patch`). The general rule is the
same as "disassemble what you assemble": when firmware arithmetic comes out
exactly 2× or ½ off, suspect the INSTRUMENT before inventing a unit, and
find a site in the firmware whose constants only make sense one way.

<a name="trap-unicorn-macload"></a>

### Stock Unicorn's MAC-with-load decode has three defects, which is why tier-0 shims it per site

**STOCK UNICORN'S MAC-WITH-LOAD DECODE HAS THREE DEFECTS, WHICH IS WHY
TIER-0 SHIMS IT PER SITE RATHER THAN THE FORM BEING ABSENT.** Found by reading markandrus/octemu's independent fix against QEMU 11.1 and
confirming the identical lines are present, verbatim, in Unicorn 2.1.4's
own vendored QEMU 5.0.1 `target/m68k/translate.c`. In `DISAS_INSN(mac)`:
(1) `rx = (ext & 0x8000) ? AREG(ext, 12) : DREG(insn, 12)` reads Rx from
the OPCODE word instead of the extension word; (2)
`dual = ((insn & 0x30) != 0 && (ext & 3) != 0)` reads Ry's own register
field (ext bits 3-0, ANY MAC-with-load) as a dual-accumulate flag, and
`cfv4e` has no `M68K_FEATURE_CF_EMAC_B`, so this `disas_undef`s an ordinary
multiply into an illegal-instruction trap whenever Ry's low bits are set;
(3) the EMAC address MASK register resets to zero instead of CFPRM's
all-ones, and MAC-with-load ANDs its effective address with it, so every
load reads address 0 regardless of the real operand. **Fixing (3) in
`cpu.c`'s `m68k_cpu_reset` does nothing under Unicorn**: `src/uc.c` never
calls `cc->reset()`, only `uc->reg_reset()` (`unicorn.c`), a separate,
minimal function that clears `aregs`/`dregs`/`pc` and nothing else — found
by a `UC_ERR_READ_UNMAPPED` on a `macl ...,%a0@,...` whose `a0` was a
valid mapped address (the AND with a zeroed mask folded it to 0 first).
The fix belongs in `unicorn.c`'s `reg_reset`, not `cpu.c` (kept there too,
for documentation, since a future Unicorn version might wire up the real
reset path). All three are in `tools/patches/unicorn_emac_fractional.patch`;
`emu_bringup.emac_selftest` gained cases for them (fails on stock, passes
fixed). The MAIN OS has zero true dual-accumulate instructions
(`maaac`/`masac`/`msaac`/`mssac`), so forcing `dual = 0` is unconditionally
safe for it. The per-site shim (`emu_bringup._emac_load_shim`) stays:
the only differential against native decode ran route A with no project
on the card, which executes none of the 435 hooked sites (0 shim calls
either way), and route A was retired.

<a name="trap-macsr"></a>

### MACSR S/U is bit 6, and in fractional mode it selects 16-bit rounding on the accumulator read-out

**MACSR S/U IS BIT 6, AND IN FRACTIONAL MODE IT IS NOT SIGNED/UNSIGNED:
it selects 16-BIT ROUNDING ON THE ACCUMULATOR READ-OUT.** The ColdFire port
had S/U as bit 4 (that is R/T) and returned every `movclrl` as `ACC[39:8]`;
the firmware's level chain at `0x4000ccae` runs at MACSR `0x60` and keeps the
LOW words of two reads as a voice record's mode:level, which the CFPRM's
pseudocode (`OMC,S/U == 01`: `ACC[39:24]` rounded into `Rx[15:0]`, upper half
zero) puts there and a plain `>> 8` leaves at zero — every voice rendered
silent for a whole session. The self-test never exercised
S/U. Read the CFPRM's MOVCLR pseudocode before touching `accRead`. The ACCext
registers have two layouts as well (fractional: eight extension + eight
low bits per accumulator; integer: sixteen extension bits), and the frame
ISR saves and restores them in INTEGER mode every frame (`0x4000ac96`,
`0x4000d968`); the port's write knew only the fractional layout and put the saved word's low byte into ACCn[7:0] on every restore
-- invisible to a stock A/A (deterministic), found by Jannik Aßfalg's A/B/A
of a ColdFire patch. `test_emac.cpp` holds both layouts now.

<a name="trap-agu-modulo"></a>

### The vendored DSP AGU left a modulo buffer on a pre-decrement from its base

**THE VENDORED DSP AGU LEFT A MODULO BUFFER ON A PRE-DECREMENT FROM ITS
BASE.** `x:-(r2)` with r2 = 0 and m2 = 0x3f gave `0xffffbf` where the chip
gives `0x3f`, the next sixteen sample writes walked the peripheral registers,
a timer interrupt came alive whose vector in payload B is `move x0,y:(r4)+`,
and the corruption surfaced as a 196,608-iteration voice loop thirteen frames
after the first trig. Found with a one-word write watch, a DSP PC watch with
registers and an interrupt-vector histogram (O9b); fixed in `agu.h`. It is
the eleventh vendored-emulator defect and `dsp_host` renders every effect on
that AGU — `make check`'s bit-identity gates are the audit.

<a name="trap-trampoline"></a>

### A rewritten trampoline is not retranslated

**A REWRITTEN TRAMPOLINE IS NOT RETRANSLATED.** The ColdFire emulator's
EMAC-with-load shim ran every shimmed instruction from one scratch address,
rewriting its bytes each time; in a long-running Unicorn the address kept
its first translation, so the trampoline executed whichever instruction had
been translated there LAST — `msacl ..,%acc1` ran as the previous `msacl
..,%acc0` and corrupted the sequencer's timing byte (RTOS_FORK section 10.16.2).
Fresh-Uc micro-tests could not show it; a per-instruction
trace of the real run did. Rule: never rewrite emulated code in place — give
each distinct instruction its own slot (`r.emac_slots`), and when a
micro-test disagrees with the running emulator, the difference is state,
so trace the running emulator.

<a name="trap-blind-instrument"></a>

### A measurement can be structurally blind to the thing you are using it to rule out

**A MEASUREMENT CAN BE STRUCTURALLY BLIND TO THE THING YOU ARE USING IT TO
RULE OUT — and it will report "clean" with total confidence.** Two instances,
both, both costing hours:
- `send_probe`'s THD metric sums harmonics **2f..9f of a 438 Hz tone**. A
  block-rate discontinuity (~2940 Hz) is not a harmonic of 438 Hz, so the
  metric cannot see it. It reported −45 dB ("clean") on audio that hardware
  measurement later showed carrying +22 to +31 dB of inharmonic hash. Every
  "no change" conclusion drawn from it that day was worthless.
- XBUS step 3 concluded "synchronisation not needed" from a cross-core send
  measured **through the reverb** — the one consumer that smears per-sample
  damage into a multi-second tail. It shipped a cross-core race for months.
**Before trusting a null result, ask what the instrument physically cannot
see.** A reverb cannot show you a discontinuity. A harmonic metric cannot show
you an inharmonic one. A lock-step emulator cannot show you a race between
two cores — `dsp_host` boots both payloads and `-skew` can
interleave them, but that is a fuzz of the hardware's timing, not the
timing, so a local "clean" is still NOT evidence a bus timing defect is
gone (a local red IS a defect). When local says clean and hardware says
broken, believe the hardware and go looking for what the harness omits.

GRANULAR's mixed-effect fixture needed the same distinction: DELAY/DARK REV
can change the chain even if MODULATION/SPECTRUM never load. `dl_loaded`
is set when a transfer is armed, not after the DSP accepts its checksum.
`verify_granular_port` now isolates FX1 against the same FX2 settings and
checks the published DSP entry, span and built code words on both cores;
the bus fixture isolates CHARACTER against unchanged nonzero sends.

<a name="trap-trace-do"></a>

### `dsp_host -trace` skips the body of a `do` loop

**Seen:**. A trace of MODULATION's proc logged 339 instructions for a 16-sample block,
where `-meter` reads 3,299. The trace went from `do n7,>$13de` straight to `P:0x13de`, the
address after the loop.

**Cause:** the emulator's interpreter runs a whole hardware DO loop inside the one
`execInterpreter()` call that executes the `do` (`DSP::do_start`, `vendor/dsp56300`), so the
host's per-step trace never sees the body. `ot_emu` steps loops itself (`setHostStepped`,
`doLoopEnd()` after every step).

**Fix and gate:** `dsp_host -steptrace` runs the core host-stepped, as `ot_emu` does; MODULATION's
five modes render bit-identically with and without it. `tools/build/interlock_scan.py` refuses a
trace in which a `do` is followed by the address after its loop.

Rule: a per-instruction trace of an effect needs `-steptrace`. Without it, every sample loop is
missing.

<a name="trap-aux-frame-stamp"></a>

### A permanent delay can lose its live flag

Removing the first track calls changed the reverb three blocks after the
first repeat. The old clear-on-read check could miss a delay stamp written
between the read and the clear. AUX FRAME keeps the chain open.
`verify_aux_frame.py` compares the stereo returns with and without the first
track calls at several core offsets.

<a name="trap-core-label"></a>

### A block counter of core B's own keeps the offset it booted with

**Symptom:** on some boots octabam-bus's delay and reverb are about 1.3 dB
quieter until the next boot, when the same sound is sent from T1-T4 and T5-T7.

**Cause:** core B counted its own blocks and kept a difference of one from
core A's rotation, since a read at an arbitrary time cannot tell a real
offset from a flip in progress. A core that started one block off stayed
there, so its tracks' sends landed 16 samples from the other core's.

**Fix and gate:** AUX FRAME's `aux_label` reads the rotation at core B's
`P:0x76`, between the two handshakes with core A, where it cannot move, and
core B keeps no counter. `verify_aux_frame.py` starts core B at four labels
and requires a send from either core to give the same samples.
Rule: read the other core's state at a handshake, not at an arbitrary time.

<a name="trap-bus-zero-client"></a>

### A bus client that registers but contributes nothing steals everyone else's level

**A BUS CLIENT THAT REGISTERS BUT CONTRIBUTES NOTHING STEALS EVERYONE ELSE'S
LEVEL.** The auto-gain divides the accumulator by the number of registered
clients, so a writer that registers unconditionally and then writes zero
dilutes the real senders by N/(N+1) — **−6 dB with a single sender.** Two
instances found the same day, 17 Aug: BusVerb registered for its `→DEL` send
even when `→DEL` was off (since gated on the knob, measured −6.02 → +0.00 dB;
the send itself was later retired), and BusDelay's own `IN` knob would have
done it too if its default
had stayed non-zero on a return track with no audio to send. **Gate the
registration on the knob, and remember the level knob is usually decoded
LATER in the block than the registration runs** — read it from `r6` directly,
or use the previous block's value and accept one block of latency. Symptom to
watch for: a level that is flat across sender count in one layout and drifts
in another. It surfaced as an "unexplained residual" in a completely
different effect's send level, and the effect being blamed was innocent.

<a name="trap-r7-scratch"></a>

### r7 scratch `$00..$83` is the per-instance block; `$84+` hangs the unit

**r7 scratch `$00..$83` is the per-instance block; `$84+` hangs the unit**
(a host track's own state lives there between calls, images 39–42). Each
module's header maps its own block; a slot census of the source is the
truth, not the map.
New per-track state goes in a free slot of the module's own block or the
Y state table. (Do not scan for these with `"\$$s"` in a shell — it expands.)

<a name="trap-dump-alias"></a>

### A dump can resolve a perfectly plausible dispatch entry for an effect it does not contain

**A dump can resolve a perfectly plausible dispatch entry for an effect it
does not contain.** `SPEC=1` (which `make render` sets) aliases the absent
server's id to the SEND client — deliberately, so a wrong chooser pick
becomes a send. Locally that alias renders a dry passthrough: silence over
the bus, dry in a `--direct` control, no error anywhere. This produced the
12 Aug "BusDelay outputs nothing in any config" session — the delay was
never instantiated; every measurement ran a SEND. Delay work needs the
hatch (`make render-delay`), and `send_probe.py` now dies when a D layout's
DELAY entry equals SEND's. The general rule: before believing a *negative*
result, check which code the dispatch entry actually points at — same
family as "disassemble what you assemble".

<a name="trap-shared-window"></a>

### In the shipping remix, payload A's half of the shared window is fully owned

**IN THE SHIPPING REMIX, payload A's half of the shared window is FULLY
OWNED** (a remix without the reverb frees it, which is how the insert
collection has room to stack): stock's staging at `0x30000-0x30047`,
BusVerb's buffers at `0x30800-0x357FF` (its `Claims.dsp_ranges`),
stock's core 1 -> core 0 mailbox at `0x37F00-0x37F0F` (moved there from
`0x38000` by every build; `docs/firmware/DSP.md` section 5), bus
scratch at `0x36000-0x36157`
(grew 12 Aug for the DELAY send counts + reciprocal table, 17 Aug when the
accumulators went to FOUR buffers for the cross-core race fix, and to EIGHT buffers plus the chain at `0x360d8..`).
There is no free ground in it for delay lines — the DEV build places the
delay at its shipping base `0x38000` (payload B's half) for exactly this
reason. A delay based at `0x30000` sweeps the rotation word, all four ACC
buffers and both role locks every 16,384 samples and blows up any
multi-server layout (found 12 Aug, RDS full-scale garbage).

<a name="trap-fx2-id"></a>

### An FX2 id is also an FX1 id: the DSP dispatch tables are indexed by the raw id and shared by both menus

**AN FX2 ID IS ALSO AN FX1 ID: the DSP dispatch tables are indexed by the
raw id and shared by both menus.** A module on a stock effect's id replaces
that effect's code wherever it is selected, FX1 included, and a remix that
omits the module then aliases the id to SEND and takes the stock effect
away from FX1 too. Rungs sat on EQUALIZER's `0x0c` and Nimbus on DJ EQ's
`0x0d` from 29 Aug to in every local image, unflashed. The
schema now refuses `STOCK_FX2_IDS`; the stock effects themselves are kept
in a chooser by listing them in the remix (`tools/remix/stock.py`). The
same table makes FX1's NONE (id 0) run the FALLBACK's code: SEND ran on
every empty FX1 slot at r7 0x6100/0x6400/0x6700/0x6a00, sent from an
unseen page byte and, on core 1, compared the rotation tracker before
position 0's advance — one step ahead for good on the unit
(`modules/send/README.md` "An FX1 slot is not a client"). A client keys its slot on r7, never
on X:$213 (stale at proc time), and `dsp_host` places FX2 slots at
0x6200 + 0x300·pos (`verify_two_core` had 0x200·pos until image 48).

<a name="trap-module-id"></a>

### A module's id is the remix's, not the manifest's: `registry.modules()` reads the preferred one

**A MODULE'S ID IS THE REMIX'S, NOT THE MANIFEST'S.** `MenuEntry.fx2_id` is the
id a module prefers; `registry.assign_ids` (called by `registry.bound(remix)`)
settles the id in a remix, and in a 64-id image the FX2 tables are elsewhere
too (`idspace.fx2_ids(remix)`). A tool, gate or module that reads
`registry.modules()[k].menu.fx2_id`, a literal id or `0x400d5fdc` is right only
for the stock layout. On `remixes/test/ids64` (BBD pinned to `0x25`) that cost
a run of gates one at a time, `verify_dirty_state` ("not placed on
either payload": it asked for `0x1b`), `verify_labels` and `verify_mode_names`
(a vector-4 trap in the emulated formatter call), `verify_menu` (the panel
printed PHASER for BBD: stock's table read past its 32 entries),
`verify_replaces` (it read B's dispatch tables at stock's address, which B had
left). The fix in each is `registry.bound(remix)` for ids and `idspace` for
addresses (`fx2_ids`, `id2pos`, `layout_of`, `dispatch_word`,
`payloads`; `dsp_modmap.payloads_of` for the payload locations). Left on the
preferred ids: `tools/hw/ot_project.py` after the first two functions,
`ot_spec.py`, `rig_render.py`, `remix/app.py`, `harness/stress_project.py`.

<a name="trap-audio-block"></a>

### `dsp_host`'s default audio block (X:0x80) sits inside the scratch the stock effects use

**`dsp_host`'S DEFAULT AUDIO BLOCK (X:0x80) SITS INSIDE THE SCRATCH THE
STOCK EFFECTS USE.** On hardware the dispatcher passes `r0 = 0`: the audio
block is at X:0 and stock code scratches X:0x20–0xff every block. Our
modules never touch low X, so the default was harmless for months and then
made the stock FLANGER render as Nyquist-rate hash and five other stock
effects 5–17 dB dirtier while passing as "credible". Eight
instruction probes were spent clearing the emulator first. `send_probe`
passes `-audio 0` for a stock render; if a stock effect sounds wrong
locally, suspect the harness before the effect.

<a name="trap-stock-tables"></a>

### An absolute stock-table address is right in payload A and 13 words off in B, and the audition render cannot show it

**AN ABSOLUTE STOCK-TABLE ADDRESS IS RIGHT IN PAYLOAD A AND 13 WORDS OFF IN
B, AND THE AUDITION RENDER CANNOT SHOW IT.** The payloads are linked
separately: the 6,305-word curve bank is `X:0x438` in A and `X:0x42b` in B
(the block below it is 23 words on A and 10 on B), and the Y tables shift by
16. Stock code carries a different extension word per payload; a module is
one source assembled into both, so a bare literal into a stock table is
correct on tracks 5–8 and mistuned on 1–4, and past the end of the relocated
table it reads garbage. Bryan T's LOFI2 shipped that way through a week of
renders and several flashes (`docs/firmware/TABLES.md`
"Payload-relative addresses";
measured here from our own image). `send_probe`'s single-payload render dumps
payload A. Declare stock table addresses so the build rewrites them per
payload, or read through a build-supplied base; and audit any stock-table
read on BOTH payloads under `rig_render.py`. Our own modules were scanned
 and read none.

<a name="trap-lfo-word"></a>

### A knob word under an LFO is not a clean word: bits 8-15 are non-zero, and no local render writes them

**A KNOB WORD UNDER AN LFO IS NOT A CLEAN WORD: BITS 8-15 ARE NON-ZERO, AND
NO LOCAL RENDER WRITES THEM.** Each ColdFire halfword is one DSP word `<< 8`,
and the firmware's LFO store (`movew %d0,%a1@` at `0x4000d07a`,
`docs/firmware/LFO.md` section 5) writes the modulated value with its low byte
free. Measured under the port (`ot_emu --watch-pc 0x4000d07a`, a bus remix
with `tools/harness/stress_project.py`, 24 LFOs per part, depth 18-28 on
FX1/FX2 knobs, 900 frames): 21,088 stores, 21,011 with a
non-zero low byte (e.g. `d0 = 0x22fe` for knob 34); 147 stores had knob
byte 0 and all 147 carried a non-zero low byte (largest knob byte seen
0x7d), so a knob at 0 under an LFO is not a zero word. The gate project at
LFO depth 0: 19,843 stores, all with a zero low byte. A knob at rest is
clean; `dsp_host -params` takes 0..127 and writes clean words, so no render
shows it. Two modules read the raw word: WAVE's `asr #$10` on OCT left a
remainder in b0, `neg b` borrowed from b1 (one octave off at any OCT) and at
OCT 4 `do n3` ran with LC = 0xffff (65,535 `asr` a block); SEND's
registration `tst` on the raw DEL/REV word counted a track at knob 0 as a
sender (N/(N+1) dilution of every other sender, -6.02 dB with one). Rule:
mask a page word with `and #>$7f0000` before any shift, compare, select or
`tst` use (the form the servers, Spectrum and BusVerb use); the
`asr` then leaves a clean low word. After `and`, store from `a1`/`b1`
(`move a1,x:`), not `move a,x:` (the A2-staleness trap above). The
`dsp_host -pword k:off=hex` option writes a raw word after `-params`, and
`verify_wave` (removed with the DSP WAVE: `git show 755a02ac:tools/verify/verify_wave.py`) / `verify_one_bus` render dirty words.

<a name="trap-name-nul"></a>

### A descriptor name that exactly fills its field leaves no NUL, and the crash lands somewhere else entirely

**A DESCRIPTOR NAME THAT EXACTLY FILLS ITS FIELD LEAVES NO NUL, AND THE
CRASH LANDS SOMEWHERE ELSE ENTIRELY.** `abbr` is a 5-byte field holding FOUR
characters plus a terminator; `fullname` is 13 bytes holding TWELVE (and the
build tag is appended after your string). A 5-character abbr assembled,
built, drew correctly on the panel and behaved normally under manual knob
use — and threw a line-F exception (VEC:0B) the moment a parameter was
**LFO-MODULATED**, faulting PC `0x48454C4C` = `"HELL"`. It presented as
"custom effects can't be modulated", which points at the clone mechanism,
not at a string. Found by Bryan T contributing `modules/hello/`,
after the build accepted it silently. A faulting PC made of the field's own
ASCII is a smashed return address, so the copy destination is fixed-size —
INFERRED, the copy is not located; the rule itself is measured (all 30 stock
page descriptors are ≤4 chars with byte 5 zero). `schema.MenuEntry` now
refuses both over-lengths and `build_bus.py` re-checks the string it writes,
tag included — which caught two diagnostic delay names (`BusDlyRPLY`,
`BusDlyNOCF`) that had been filling all 13 bytes.

<a name="trap-part-layout"></a>

### A part saved under an older slot layout feeds the new layout its old bytes, and the sequencer stalls on the first play

**A PART SAVED UNDER AN OLDER SLOT LAYOUT FEEDS THE NEW LAYOUT ITS OLD
BYTES, AND THE SEQUENCER STALLS ON THE FIRST PLAY.** Moving MODE from slot 7
to slot 6 passed every local check and both hardware claims —
then pressing play went 1, 2, 1 and froze, because every other track's part
still held a 0–127 SHMR/MDEP byte in what was now a count-3 select, the
"value outside its count is used as an index" trap in stored form. The
schema cannot see stored data. Re-selecting the effect on the track you are
looking at is NOT enough; the sequencer runs every track of the part. After
any change to a slot's count, position or meaning: `tools/hw/ot_project.py
stamp-defaults <project> <remix>` on the card BEFORE play, and say so in the
flash notes. (Cause inferred from the symptom and a refreshed project
running clean; not measured.) Measured against it under the port: stock's Part validator `0x40002318` rewrites every FX page byte
outside its descriptor's `[min, min + count - 1]` to the nearer end during
the load, in all 16 banks x 8 Parts (`tools/verify/verify_brain.py`, "stock
clamps"), so a stored byte loaded from the card does not reach play outside
its count; and with such bytes stamped, the page drawn and the DSPs
running, the sequencer advanced as on a clean project. What stalled the
unit is open; the stamp before play stays the rule.

<a name="trap-otemu-part"></a>

### The part the emulated load applies is not the part that plays

**THE PART THE EMULATED LOAD APPLIES IS NOT THE PART THAT PLAYS.** `ot_emu`'s
load applies bank 1 part 1; its transport start re-applies the SAVED bank's
pattern part and the refresher at `0x4000c19c` rewrites the live lane from
it. A fixture that edited "part 1 and its saved copy" measured a track whose
FX2 was still SEND — for a whole O9c session: "the THRU monitor
is pre-FX2", "the page-2 select never crosses" and "X:0x2c0 is the FX2
instance" were all this one fixture, and the last was `stamp-slot` landing in
the track's FX1 (it stamps both slots). Write fixtures into EVERY part of
EVERY bank (`ot_project.py set-fx`, `stamp-slot`), and before believing a
DSP-side "byte-identical" between two cards, run both with `--block-dump`
and `tools/harness/blockdump.py diff`: if no host-port block differs, the
cards did not differ where it matters.

<a name="trap-dispatcher-model"></a>

### The harness's model of the dispatcher is not the dispatcher

**THE HARNESS'S MODEL OF THE DISPATCHER IS NOT THE DISPATCHER.** `dsp_host`
handed every effect r7 = 0x6100 + 0x100·(2·pos + fx−1); the stock
dispatcher bumps r7 THREE times per track (the third unconditional, after
FX2), so from position 1 on every r7 the harness used was wrong, and two
modules that pinned a track by its r7 (the one-aux return on T8, the
track-8 send refusal) matched in the harness and never on the unit — flash
6's "the return never reaches T8", with `make verify-one-bus` green on
exactly that property. Found by running the shipping image from
the card under the ColdFire port (`git show 3ceba41:docs/history/COLDFIRE_PORT.md` O11). Any module
logic keyed on a dispatcher fact (r7, r6, X:0x213, instance blocks) is
measured under the port (`ot_emu --dsp-pcwatch`), never modelled in
`dsp_host`; and a hardware failure the lock-step harness cannot show goes to
the port before it goes to a guess.

<a name="trap-init-r1"></a>

### An effect's `init` must preserve r1: the FX1 dispatcher keeps the effect id there across the init call

**AN EFFECT'S `init` MUST PRESERVE r1: THE FX1 DISPATCHER KEEPS THE EFFECT
ID THERE ACROSS THE INIT CALL.** `P:0x4c8..0x4d7`: `move b,r1`, `jsr
INIT_TABLE[r1]`, then `move x:(r1+$235),r2 / jsr (r2)` for proc — so an init
that returns with r1 moved sends the proc call through a garbage word to
P:0 = the reset vector, and the core dies AT PROJECT LOAD, before a frame.
Image 99 did this on every core that loaded a Spectrum on FX1:
its new init zeroed 24 state slots with `move a,x:(r1)+`. It looked like the
step-1 DSP hang and was found under the ColdFire port's last-PC ring in an
hour; `dsp_host` cannot see it because it calls init and proc itself and
never reads r1 between them. Proc may use r1 (the dispatcher reloads it
after proc). `tools/verify/verify_init_regs.py` refuses an init that writes
r1/n1/m1 and runs in `make check`. Zero through r5.

<a name="trap-knob-publish"></a>

### A parameter slot can draw a knob and publish nothing

**A parameter slot can draw a knob and publish nothing.** The page descriptor
and the DSP-side read are separate mechanisms; `dsp_host` pokes r6 directly, so
everything looks live locally even when the real unit would publish nothing.
See `docs/firmware/PARAM_PAGES.md`.

<a name="trap-flash"></a>

### Flash cycles are expensive

**Flash cycles are expensive** — each one is a manual firmware write. Render
locally and measure instead of guessing. This is why the emulator path exists.

<a name="trap-failure-modes"></a>

### When the unit misbehaves, check `docs/contributing/FAILURE_MODES.md` first

**When the unit misbehaves, check `docs/contributing/FAILURE_MODES.md` first** — the
register of hardware failure modes (symptom -> cause -> fix). Add any new one
the moment it is seen; do not let it live only in a commit message.

<a name="trap-dirty-state"></a>

### A persistent slot that init does not clear holds whatever the effect before ours left in the block

**A PERSISTENT SLOT THAT INIT DOES NOT CLEAR HOLDS WHATEVER THE EFFECT
BEFORE OURS LEFT IN THE BLOCK — AND NO LOCAL RENDER CAN SEE IT, BECAUSE THE
PORT AND `dsp_host` BOOT ZEROED RAM.** Spectrum's init cleared `$00..$17`;
filter B's two HP poles at `$38/$39` (`$3c/$3d` R) sat at cHP = 0 on the
passthrough stamp, FROZEN, and `hp2 = yB − h2` subtracted a stale h2 from
every sample forever: up to a full-scale DC on a station's output. An
AC-coupled capture cannot see DC, so it surfaced as something else entirely
— "the master compressor collapses the RIGHT channel above COMP 40" (the
makeup clipped DC + audio to a constant on the channel whose offset was
larger) — and cost three diagnostic images and 40 hardware
taps rewriting a compressor block that was correct. Found by a LEVEL bisect
across the tracks (post-FX mute cleared it, pre-FX mute did not: the station
made it from state), then reproduced in one run once the instance block was
pre-filled with garbage. Rules: (1) init zeroes EVERY slot the sample loop
reads before it writes — `tools/verify/verify_dirty_state.py` (in `make
verify`) renders each module from a garbage block on silence and refuses any
output; (2) a channel-asymmetric failure in channel-symmetric code is a DATA
asymmetry — go looking for what the instrument cannot see (DC, ultrasonics)
before rewriting the code; a limiter ladder (×2/×4/×8 with the limiting
store) makes DC visible through an AC-coupled capture; (3) when "which knob"
does not localise a fault, "which TRACK" (LEVEL 0 per track, then AMP VOL vs
MUTE) does.

<a name="trap-brclr"></a>

### `dsp_asm` puts a label's absolute address in the displacement word of `brclr` and `brset`

**`DSP_ASM` PUTS A LABEL'S ABSOLUTE ADDRESS IN `BRCLR`'S DISPLACEMENT
WORD.** `brclr #0,x1,usbi_nocd` at P:$1098 assembled to `0cc580 00109c`;
the chip reads the extension word as a displacement from the brclr (stock
payload A P:$63e: `brclr #$c,x1` is `0cc58c 00001d`, a branch to P:$65b).
The branch went to P:$2134 and core 0 ran off the end of P memory (the port's
FAULT: PC 0x80000). `bsr` and `do` encode right (`0d1080 000008` is +8).
The build's roundtrip did not stop it: a decoded label operand matches any
number in the listing. Fix: write `brclr`'s operand as the displacement, a
number (`brclr #0,x1,$4`), and check it against the listing's addresses.
A label on `brset` fails the same way. Use `btst` followed by `bcc` or
`bcs` for a relocatable target. The runtime checks in `verify_usb_in`
and `verify_aux_tap` exercise the branches.

<a name="trap-cs1-zero"></a>

### A zero CS1 with a valid settings tail boots stock's settings as zeros

**A ZERO CS1 WITH A VALID SETTINGS TAIL BOOTS STOCK'S SETTINGS AS ZEROS.**
`verify_usb`'s `cs1_block` wrote the early block into zeros and added the
valid tail, so the boot skipped its wipe and read every stock setting held
in CS1 as 0: on octabam-bus the input gain the ColdFire sends the DSP
(X:$x823, written at P:$369) was `030000` where a fresh boot sends
`030040`, and stock's input stage (P:$166-$1ff, the RX block times that
gain, back in place) wrote zeros over every injected block. `cs1_boot`
 boots the image once with no CS1 file and dumps CS1 (the
boot writes 584,212 non-zero bytes of defaults); `cs1_block(...,
template=cs1_boot(image))` lays the early block over it. Cost: the
in-gate's runtime rows, a day of the USB merge. Gate: `verify_usb_in`'s
runtime rows (bit-exact RX blocks).

<a name="trap-in-slot"></a>

### `in_slot` lost its `lsll #5`: four packet buffers 3 bytes apart

**`IN_SLOT` LOST ITS `LSLL #5`: FOUR PACKET BUFFERS 3 BYTES APART.** When
INPUTS became a run-time setting, `in_slot` (usbaudio_in.s) kept the
`slot * 3` adds and dropped the `slot * 32` before them, so the four
queued 96-byte EP3 OUT buffers sat at SRAM_BUFS + 3n and each packet
overwrote the others. The RX blocks showed runs of samples a byte off
(`001158` where `01580x` belonged), some frames right: it looked like a
host-port or bank fault. Found by building the merged commit 1915559f in
a second worktree and running the same gate on the same remix: it passed,
so the cause was in the branch's image. Rule: when a gate that passed
fails after a refactor, run the old commit under today's tools before
reasoning about the hardware model. Gate: `verify_usb_in`.

<a name="trap-region7"></a>

### The stock echo-freeze mix rewrites the arena's region 7 every frame, from staging the tap check did not zero

**THE STOCK ECHO-FREEZE MIX REWRITES THE ARENA'S REGION 7 (THE TRACK-8
BLOCK OF BOTH BANKS) EVERY FRAME, FROM STAGING THE TAP CHECK DID NOT
ZERO.** The producer's t7 and MASTER read arena region 7; the stock frame
routine's mix writes it from its own staging at 0x800039a0/0x80003a40
every frame (byte stores at pc 0x400035c2, 96 a frame; halfword stores at
0x4000375e/0x40003764, 32 each; read back at 0x40003738). A gate that
pokes region 7 full of tap identities sees them overwritten before the
producer reads them, so the wire's t7/MASTER channels carry the mix's
values, not the poked taps, and the tap-identity check reports every src-7
position wrong. Fix: poke region 7 AND the staging zero — zero in, zero
out — and expect zero on the src-7 wire positions; tracks 0-6 keep full
tap identity. Cost: verify_usb's tap check failed until the overwrite was
measured (the watch told us exactly who writes the block). Rule: before a
poked-input check, ask what else in the frame writes the same block; the
write log answers it.

<a name="trap-post-cs1"></a>

### A gate that models a setting must boot that setting, and an empty run must report, not crash

**A GATE THAT MODELS A SETTING MUST BOOT THAT SETTING, AND AN EMPTY RUN
MUST REPORT, NOT CRASH.** verify_usb_post models TRACKS POST, but the
image under test (octabam-bus) resolves TRACKS PRE, and the gate's session
booted no CS1 early block — the producer never runs the POST path, so
post_state is never written, every frame's state is empty, `blocks` comes
out empty, and the SUM line crashed on `min()` of no diffs (a ValueError
traceback, which also hid the real failure: the RUN line never printed).
Two defects, both fixed: (1) the session boots a CS1 block holding
TRACKS=2 via `--cs1-in` (cs1_block from verify_usb, the same mechanism
the runtime rows already used — the mechanism existed and the gate just
was not using it); (2) an empty `blocks` reports the producer/MAIN/state
frame counts and fails the RUN line instead of crashing. Rule: a gate's
emulated session serves the image's resolved settings unless it boots an
early block; when a prerequisite watch captures nothing, the gate must
say which one, not die in analysis.

<a name="trap-bench-socket"></a>

### The bench socket is non-blocking: writeSocket dropped the rest of a large reply on EAGAIN

**THE BENCH SOCKET IS NON-BLOCKING: WRITESOCKET DROPPED THE REST OF A
LARGE REPLY ON EAGAIN.** A `writes` reply (449,543 records here) exceeds
the socket send buffer; `write()` returns EAGAIN and the old loop broke,
truncating the reply the gate then parsed. Fix: on EAGAIN/EWOULDBLOCK/
EINTR poll POLLOUT and continue (tools/emu/ot_emu/usb.cpp). Also: Emu.cmd
logs `r[:300]` — that truncation is display-only, the returned reply is
full; a short line in the port log is not a short reply. Rule: a socket
write loop that breaks on `n <= 0` truncates under load; poll POLLOUT.

<a name="trap-window-zero"></a>

### Window code above `0x37f00` is wiped at boot, and below `0x33da3` DARK REV can write it

**Symptom:** both DSP cores faulted
at boot (`PC 0x80000 is outside P memory`, after a slide through zeros from the stub's first
dispatch) with the reverb guards and LOAD METER's DSP half at `0x3bda3..0x3ff00`.

**Cause:** payload B's boot zero loop clears `Y:0x37f00..0x3ffff` after the pre-boot upload
(`dsp_ranges.STOCK_PATCHES`), so an uploaded record there is zeros when the frame loop reaches it.
DARK REV on the slot at `0x30000` writes up to `0x33da2` (`stock.SLOT_EXTENT`), so words below
`0x33da3` in that block are not safe either.

**Fix and gate:** resident window code goes in `0x33da3..0x37eff` clear of the stock extents; the
build refuses an uploaded window record above `0x37f00`. The two clear gaps are `0x33da3..0x33fff`
and `0x37da3..0x37eff`.

**Seen again, ** the reverb guard's body in `octabam` is followed by SIDECHAIN_COMPRESSOR's
hook stubs, which end at `0x33ffc`: 3 words of slack in block 0. A test image with 22 more words in the
guard body (unreachable `nop`s only) put `moncommit B` and `scinit` at `0x34000..0x34012`, inside the
slot DARK REV writes up to `0x37da2`; the build accepted it and the DSP's frame count stayed at 0 for
90 s after the boot, twice. A diagnostic build with a longer guard (+32 words) stalled the DSP 6.6 s into
its first run. Two test images and several hours of runs were read as results about the guard's logic
before the stub addresses were read back from `out/dsp/window_records.json`.
**Gate:** the build now refuses an uploaded window record that overlaps `[slot, slot + extent)` of a
guarded reverb for any of the four FX2 slots (`0x30000`, `0x34000`, `0x38000`, `0x3c000`); the shipped
`octabam` is byte-identical with it. Rule: after adding words to a window record, read `window_records.json`
for the records after it.

<a name="trap-host-mask"></a>

### A host write at the frame interrupt's entry is lost on every other frame

**Symptom:** a block sent 100 halfwords a frame
arrived in alternate chunks; sent only when `0x800000e0` is 0 it arrived whole.

**Cause :** payload B's frame loop stores `0x3fff` or `0x5fff` into the host handlers' address
masks (`p:$371`, `p:$380`) every frame from the bank word (`P:0x5f..0x72`). The lost chunks are
not at `X:0..0x3fff` of either core. Sending to core A at the entry also stops the stock ping
words alternating (core A's chain stalls); HC polling and a settle loop did not change it. A
receives the stock `0x8c` frame command and B does not.

**Fix and gate:** DLPUMP sends to core B on ping-0 frames only (`verify_dlload`). Whether the unit
loses the same frames is open.

<a name="trap-void-mute-publisher"></a>

### A published mute marker can coexist with audible DSP noise

On E3, a repeated USB capture found the T5 mute bit and the ColdFire publisher's
`0x55aa` marker steady while T5 VOID emitted bursts under OTFX with KEY=T1.
With FX1 set to NONE, T5's readback was zero. Single snapshots missed the
bursts; the full port passed the same case. The marker in ColdFire RAM did not
prove the DSP consumed it. Later publisher variants stalled or still leaked;
EG also faulted with `VEC:0E` at `0x40ac31ea`, cause unconfirmed. For a generator
that must stop on track mute, use the stock post-FX mixer cut and measure MAIN
through open, muted and reopened phases. **Gates:** `verify_void_stockcut.py`
checks the actual ColdFire detour; `verify_void_stockcut_playback.py` checks
the OTFX fixture's MAIN. Hardware confirmation for the new cut is pending.

<a name="trap-stock-x-scratch"></a>

### Payload B's frame routine writes `x:$3f7f..$3fbf` every frame, and the guard's base cells were there

**Seen:** October 2026, a unit (MKII). DARK REV picked on T4's FX2 while MODULATION's code was in T4's
block stopped the DSP frame loop within about 4 ms of the pump's withdrawal: 3 of 3 on the first
three images, and on every later build in which the guard resumed a dry reverb and the stock proc
ran. The port did not reproduce it.

**Cause:** payload B's frame routine calls `func_00034f` at `P:0x7a` every frame with `r0 = $3f80`,
`r1 = $3f00`. It reads `x:$3f00..$3f20` and writes 65 words at `x:$3f7f..$3fbf` (`mpy`/`mac`
results split over `a1`, `a0` and `b0`). The guard kept each instance's buffer base at
`x:$3f90 + idx` (T3 idx 40 = `x:$3fb8`, T4 idx 43 = `x:$3fbb`), so the stock overwrote it every
frame, and the resume ran DARK REV's init and proc with that scratch value as the base. Payload A
writes only `x:$3f80` and `x:$3f81`: T7 and T8 were unaffected.

**Measured on the unit:** with a probe on a core B track, `x:$3fb8` read `$ffb754` after a reboot and
again after the guard's init stored the allocator entry's contents there; the entry (`$25a`)
held `$38000`. With the state words at `x:$3dc0 + idx` and the base cells at `x:$3e00 + idx`, the
probe read T3's base `$038000` and T4's `$03c000` (entry `$25c`), and the sequence that stopped the
DSP on every earlier build ran three times with no stop.

**Fix and gate:** `dlwrap.asm` keeps the state words at `x:$3dc0 + idx` and the base cells at
`x:$3e00 + idx`. `verify_dlwrap` seeds those cells (200 checks). The port cannot show this trap:
`dsp_host` does not run the stock frame routine.

**Not established:** what `func_00034f` computes. The stub's flags at `x:$3f00..$3f3f` are its
input. No search for other writers of `x:$3dc0..$3e3f` beyond the unit runs.

Rule: before putting per-instance state in X, read what the stock frame code writes there, and read
the cells back on a unit.

<a name="trap-bra-back"></a>

### `dsp_asm` does not assemble a `jmp` to a window address

**Seen:** `jmp proc` at `P:0x33e2b` failed; the sizing pass then drifted.

**Cause:** the assembler encodes only the relative branches and the one-word short `jmp`, whose
12-bit target cannot reach the window.

**Fix:** load the address into a register and `jmp (rN)`, or branch to it (`bra`, forward or
backward). Dispatch entries must keep `init < proc <= init + 256` (`send_probe.entry_points`).

**Gate:** `tools/verify/tests/test_dsp_asm_branches.py` holds the branch encodings, both
directions, long and `-short`.

## Traps on the ColdFire / DRAM side

<a name="trap-part-engine-context"></a>
### Audio and MIDI have independent playing-Part latches

**Symptom:** a MIDI consumer reads the wrong Part while the audio and MIDI
engines are on different track contexts. Fixtures that put both engines on
one Part conceal the error.

**Fix:** STORE exposes separate `store_part_audio_context` and
`store_part_midi_context` readers. MIDI clients use the latter. Each falls back
to the applied bank/Part only while its own track is unlatched.

**Gate:** `verify_store_part.py` seeds different audio and MIDI contexts,
checks all eight tracks and tests each fallback independently.

<a name="trap-watch-alias"></a>

### A write-watch on cached addresses is blind to a clear through the uncached alias

**A WRITE-WATCH ON CACHED ADDRESSES IS BLIND TO A CLEAR THROUGH THE UNCACHED
ALIAS.** The port mapped `0x4F...` as separate memory, so a watch on
`0x477...` reported "8.8 MB free at 0x47700000" — the region is the stock
delay's eight rings, cleared via the alias ~38 M instructions after the boot
detour returns (Bryan's write-up had the ring base as `0x4F502C10` all
along). `machine.h` now folds the alias. The general rule is the
instrument-blindness one: before trusting a null result, ask what the
instrument physically cannot see, and check whether a second reading
(here, Bryan T's delay write-up, `docs/firmware/COLDFIRE_DELAY.md`) already
contradicts it.

<a name="trap-boot-verifier"></a>

### The boot verifier booted the wrong image

**THE BOOT VERIFIER BOOTED THE WRONG IMAGE.** `make verify` runs after the
selftest, which builds every remix in turn and leaves the LAST one at
`out/mainos_bus.bin`; the first in-pipeline run booted `warped` looking for
midi-scenes' loader and reported "loader ran 0x". `verify_dram_boot` now
rebuilds its remix first. Any verifier that reads `out/` must know who wrote
it last. GRANULAR's first shared-reach run repeated this with
`out/platform/runtime/runtime.elf`: the shared census had left a runtime
without `gr_render`, although the standalone linked-code gate passed.
`verify_granular.py` now builds its registered fixture before reading the
runtime, or the explicitly requested candidate. Starting it after a
non-GRANULAR build exercises the ordering regression without changing the
engine or accepting a stale artifact.

<a name="trap-pipe-exit"></a>

### `make … | grep | tail` reports tail's exit code, not make's

**`make … | grep | tail` reports tail's exit code, not make's.** Capture
with `> log; echo $?`.

<a name="trap-gnu-as"></a>

### Matching an author's bytes with GNU as

**Matching an author's bytes with GNU as:** a same-unit label makes `lea`
assemble PC-relative (write `lea SYM:l`); small `move.l #imm` becomes
`moveq`; a `-Ttext` that is 2 mod 4 gets a leading `nop`. All correct code,
all oracle failures.

<a name="trap-as-label-if"></a>
### A conditional on a label's line is not counted in a skipped block

- **Symptom:** a remix without a module (MIDI SCENES) stops at `".endif" without ".if"`, far from the cause; every remix with it assembles.
- **Cause:** while GNU as skips a false `.if` block it counts a nested `.if` only when the directive starts the line, but always counts its `.endif`. `2:  .if AXKIT` inside `.if MSCKIT` ended the outer block early in KITS.
- **Fix:** the label on a line of its own.
- **Gate:** `tools/verify/tests/test_label_conditionals.py`.

<a name="trap-loader-regs"></a>

### A loader draft clobbered d0 across its copy loop and reused a0 after the hash

**A loader draft clobbered d0 across its copy loop and reused a0 after the
hash.** Register discipline in a boot stub is not checkable by anything but
the port: `verify_dram_boot` watches the loader's entry and its `fatal` hang.

<a name="trap-word-fixture"></a>

### The memory word-count fixture can race reach and shard snapshots

The DSP memory word counter (`tools/remix/state.py`) writes a temporary
`remixes/_words.py` while it builds measurement images.
`reach.py` read it as a changed remix and `check_shards.py` copied it into
a shard just as the shared gate removed it. The planned `_words` check then
failed with "no remix '_words'". Ignore that generated path: it is a build
fixture, not a user selection. Its ignore rule keeps it out of both reach's
untracked-file scan and shard snapshots.

<a name="trap-work-file-ram"></a>

### A bank-file fixture edits the file; the firmware parses it into a different RAM layout

**A bank-file fixture edits the file; the firmware parses it into a
different RAM layout.** `verify_scenes` seq fixtures patch
`bankNN.work` (a trig bitmap at file MTRA+9, 8 bytes big-endian, bit 0 =
step 1), and the loader parses the file into a RAM structure whose offsets
differ (the parsed trig mask is at pattern `+0x48d7`;
`docs/firmware/MIDI_SCENES.md` section 12). Reading a RAM-side offset as a
file offset, or the file layout as the RAM layout, writes the wrong bytes
and the scenario plays the project's own trigs: `swd`'s first runs
measured the original trigs, not the fixture's. Anchor every fixture edit
to a known-good write (the `swn` notes fixture) and take RAM addresses
from the routine's own arithmetic (direct_jump.s), not from the file
layout.

<a name="trap-tmp-race"></a>

### Two builds on one machine corrupted each other through fixed `/tmp` names

**TWO BUILDS ON ONE MACHINE CORRUPTED EACH OTHER THROUGH FIXED `/tmp`
NAMES.** `build_bus.assemble()` wrote `/tmp/build_bus_src.asm`,
`.bin` and `.sym` by fixed name, so two sessions' `make check` — or the
selftest's per-remix builds beside anyone else's build — read each other's
assembler output: "STREAMZ overruns the region (2883 > 2724 words)",
"selprobe dsp_asm exit 1", a different remix each time, on a clean checkout
too. Found by a peer session. Scratch is `tempfile.mkdtemp` per process now
(`verify_hello` likewise). A failure that moves between remixes across runs
is a shared-scratch race before it is anything else; and a `make check`
result taken while another build was running is not a result.

<a name="trap-stock-callee"></a>

### A module that replaces a stock routine can make every other caller of it a halt

**A MODULE THAT REPLACES A STOCK ROUTINE CAN MAKE EVERY OTHER CALLER
OF IT A HALT.** Em's Octakit (in octabam) repointed the
three stock calls to the page-1 writer `0x40054cd8` at her wrapper and
made the writer's dirty store check a token above its arguments; TEMPO
BUS and MODE DEFAULTS called the writer bare, so a remix with all three halted
under the port at frame 40 of `verify_set` on the first CC 68. Before calling a stock routine from a module, diff
the routine and its callers against stock in the built image
(`tools/build/where.py`): another module may own it.

<a name="trap-fork-shm"></a>

### A forked port shares its DSP memory with its siblings unless it is unshared

**A FORKED PORT SHARES ITS DSP MEMORY WITH ITS SIBLINGS UNLESS IT IS
UNSHARED.** The vendored DSP memory is a `shm` object mapped `MAP_SHARED`
several times (the bridged X/Y/P views, `dsp56kBase/mmuhelper.cpp`), so
`fork()` gives every child the same DSP memory: the first `--scenario`
run faulted a core in two of three children, PC outside P,
while the third ran clean. `unshareRanges` in `tools/emu/ot_emu/main.cpp`
copies each backing object into a private one after the fork. Anything
new the port maps shared (a window, a ring for the host) needs the same
treatment, or the children interfere and the failure moves between runs.

<a name="trap-job21"></a>

### `{byte 21, fn}` on the engine queue runs fn on the sys task, not the engine

**Seen:** read from the image and run under the port while designing a module that saves a
recorder buffer, following REMIX SWITCH's and COPY PROJECT's "engine job". Job 21 (`0x40085ab6`) posts event
43 to the sys queue `0x460d17ae`, and `0x40062454` calls `fn(1)` on the sys task, the task that handles the
panel's keys. A long file write there holds every key for its length.

**Fix:** a job of its own, taken at the engine's receive (`0x40084854`, or `0x4008485e` where BRAIN takes
its own). **Gate:** a key pressed during the job is answered before the job ends.

<a id="trap-part-switch"></a>
### An audio change can be consumed before its Part is ready

**Symptom.** The sequencer prepares audio trigs and the frame handler takes
them, but no voice starts for a whole pattern. Previous samples keep playing.

**Cause.** The frame handler can consume and clear the audio change flags
at `0x46c7fa80` while the switch is still computing the per-track mask.
The engine applies the previous Part and rejects incoming trigs for the new one.

**Fix.** [PART SWITCH FIX](../../modules/part-switch-fix/README.md) publishes
the mask in one write after the bank and Part.

**Gate.** `verify_part_switch_fix` models an interrupt after the track loop.
It requires stock to expose the stale Part and the linked switch to publish
the requested bank and Part with the complete stock mask.

<a name="trap-step-ahead"></a>

### A gate at the step handler is a step early: the first trig at PLAY was computed before PLAY

**Symptom:** a gate on REC TRIG MUTE's site `0x4009d9a4` read "idle" for a
recorder trig that sounded on PLAY, because the step handler computes the first trig before PLAY sets the
state the gate reads. **Fix:** gate at the arm `0x40005ff0`, where a sequencer's word carries bit 9
(`0x4000c9a4`). **Gate:** a keyed recording started, then PLAY, with a recorder trig on step 1.

<a name="trap-rosetta"></a>

### The port ran under Rosetta in every shard, and nothing said so

**THE PORT RAN UNDER ROSETTA IN EVERY SHARD, AND NOTHING SAID SO.** `make
reach` and `check_shards.py` run under `python3`; on this machine that is
Intel Homebrew's (`/usr/local/bin`), and under it `uname -m` and
`os.uname().machine` both say `x86_64`, so cmake built an x86_64 `ot_emu`
that ran translated: 1.27x slower to the handoff, 1.75x on DSP frames
(both binaries side by side under the same load). The
Makefile's `HOST_ARCH` and `check_shards.host_arch()` ask the kernel
(`sysctl -n hw.optional.arm64`, the same answer under Rosetta; Linux keeps
`uname -m`). `file out/emu/ot_emu` is the check; `make check-asm` prints
the binaries' architecture.

<a name="trap-report-api"></a>

### The report is API, and it prints paths

**The report is API, and it prints paths.** Moving a tool changed the build
report (the hints name `tools/harness/send_probe.py`), which refhash
correctly flagged with every artifact identical. Re-save only after proving
the artifact lines match.

A module that gains or loses `replaces` moves between the build report's
"not in this remix, LEFT STOCK" and "not in this remix" lines in every case.
The cases that exit non-zero (`plain`, `marker`) have the report as their only
line, so `tools/verify/refhash_compare.py` compares their logs with those two
lines masked; any other difference in a refusal still fails.

<a name="trap-stock-fallback"></a>

### Id 0 is FX1 NONE too: a stock fallback ran on every empty FX1 slot

**ALIASING ID 0 TO AN EFFECT RUNS IT ON EVERY EMPTY FX1 SLOT, NOT ONLY ON A
FRESH FX2.** `fallback="FILTER"` passed the schema, then crashed the build
(`fb_init` unbound) once a registry module was left out. A fix that pointed id
0 and the omitted ids at FILTER's stock entries built, and on the unit the
sequencer held its first step at play; the same selection with
`fallback="NONE"` played. SEND had the same exposure and needed its FX1
guard (`FAILURE_MODES.md`, "id 0 is SEND"); a stock effect has none. Rule:
the fallback is `NONE`, `SEND` or a module written for an FX1 r7;
`registry.remix` refuses a stock effect. Gate: `selftest.py` probes the
refusal.

<a name="trap-nm-order"></a>

### Same-named labels across DRAM units resolve by nm table order

**Same-named labels across DRAM units resolve by nm table order.** The
platform runtime served every unit's refs and detours from one flat symbol
table of the whole link; `_nm` collapsed same-named symbols by nm output
order, so three units each defining `cave` (TEMPO SYNC's global, RECORDER
LOOP FIX's local, RLEN PLEN's local) resolved to whichever definition the
merge happened to leave last. Merging the four USB modules into one flipped that order and the record writer's per-frame `jsr` was
wired into RECORDER LOOP FIX's spacing code; verify_brain stormed to the
auto-map limit (busiest pc 0x40004c40 x4194177). The base image was
correct by table-order luck. The fix: `link_runtime` builds a per-unit
symbol table from each unit's own object (`objdump -t`) placed by the
link's `-Map`; a detour or ref naming a symbol its unit does not define
is refused. `test_linked_defsyms.UnitTableTests` pins the scoping;
`scripts/refhash.sh` proves the change moved no image.
<a name="trap-first-sector-irq"></a>

### A completion interrupt in the first-sector write window polls DRQ on a count the producer has not updated yet

**A COMPLETION INTERRUPT IN THE FIRST-SECTOR WRITE WINDOW POLLS DRQ ON A
COUNT THE PRODUCER HAS NOT UPDATED YET.** Stock's first-sector PIO write
saves SR in d0 and raises the mask to 7 (`0x40014cdc`), issues the WRITE
(`0x40014ce4`), then restores SR at `0x40014cf2` — before sending the 256
data words and before the `0x40014d38..52` update of the buffer pointer
`0x46c8c594` (+512) and the remaining-sector byte `0x46c8c592` (−−).
Preempt the engine after the final word (observed exception PC
`0x40014d34`, TCB `0x460ddde4`) and the completion IRQ runs in sys with
count 1 and the old pointer: the card already finished the command (status
`0x50`, DRQ clear), so the handler polls DRQ at `0x4001551e/24/26` forever
and the lower-priority engine never resumes to fix the bookkeeping. Cost:
the LOAD METER gate hung on one remix, and days of false leads. Fix: retain the saved SR in d3 at `0x40014cf2` and detour
the first-sector return `0x40014d58` to a ten-byte DRAM stub that restores
SR and replays the stock epilogue, keeping the sector and its bookkeeping
inside the mask that was already there (the ATA WRITE GUARD module).
`verify_ata_write` runs the actual routine in the ColdFire Machine with a
level-5 interrupt forced at the final data word, and gates the stock
control against the guarded bookkeeping at caller masks 0/1/3/5/7.
Measured under the port; whether the window occurs with real card timing
is NOT measured — the guard is not hardware-proven. Rule: an
interrupt-mask restore that precedes the data it protects is a window;
before blaming names or parsers, ask what the IRQ handler reads while the
producer is mid-update.

**Seen again, ** `hooks-free-loop` (FREE LOOP beside
REC_TRIG_MUTE and REC THRESHOLD, no ATA WRITE GUARD) hung REC THRESHOLD's
`high` and `low` port scenarios at 3.1 s, deterministically, while the same
image with two `nop`s in the icon drawer chain passed. Bisecting the bridges,
a byte diff, a write watch and the DSP frame trace all pointed at timing
before the CPU's state did: frames stopped because the ColdFire took no
interrupt at all, SR `0x2510`, looping at `0x4001551e/24/26`. The test remix
now carries ATA WRITE GUARD. Rule: a test remix whose gates write the card
carries ATA WRITE GUARD, or a timing shift anywhere can land in this window;
`hooks`, `free-loop` and `rec-threshold` carry it. When a port run's
frames stop, read the ColdFire's PC and SR at that point first (the reading
that ended this hunt): the port prints them as `stall cpu  :` when a live
script stops early, and `OT_STALL_CPU=1` adds the next 64 PCs. A
loop at `0x4001551e` with the mask at 5 is this trap.

<a name="trap-id-clamp"></a>

### The stock Part validator clamps a stored FX2 id to 31

**THE STOCK PART VALIDATOR CLAMPS A STORED FX2 ID TO 31.** The 64-id layout
moved the dispatch tables and the ColdFire id and position tables, and the port
passed with an id of `0x25` poked into the live slot (`make check REMIX=ids64`).
A project that stored `0x25` for BBD loaded on an MKII (image `ids64-usb`) with nothing on FX2. The Part validator at `0x40002318` runs as the project
loads and clamps each track's FX1 and FX2 id byte with `moveq #31`: FX1's at
`0x400023b6` and `0x400023bc`, FX2's at `0x400023de` and `0x400023e4`. `0x25` became
`0x1f`, an id no module holds, which shows as an empty slot. A poke goes
straight to the live id and never meets the validator; the same project under the
port read `0x1f` too, so the port would have shown it from the start with a
project and not a poke. Cost: two image builds and two flashes. Fix:
`idspace.convert` rewrites the two FX2 immediates to 63 (the table lookup the
validator does next, `0x40002406`, was already one of the repointed `lea` sites);
FX1's stay at 31 because FX1's tables keep 32 entries. `verify_ids64_load` loads a
project file that stores `0x25` under the port and reads the live id (it skips
when there is no project, as `verify_dlload` does). Measured on the unit after
the fix: BBD shows on FX2 and runs on core A and core B. Rule: an id or any index
that a layout change makes legal must be run through the project load, not
poked, because the load validates every stored byte.

<a id="trap-popup-redraw"></a>
### A nonzero popup pointer is not an open FX SETUP window

PLOCKS page-two edits changed the lock bytes without repainting SETUP;
the memory/persistence gate passed while the hardware display remained
stale. Native trig-down only conditionally redraws the main
page, and that redraw does not repaint the SETUP popup. Refresh the native
FX window after trig bookkeeping and edits, not just after a page redraw.

`0x460d175c` points at a shared popup object used by MIXER, TEMPO and
other dialogs too. Check its active pointer, open flag and SETUP geometry
before calling the FX draw callback. `verify_plocks_p2` now compares UART
LCD pixels with normal-value references, exercises reholding without a
knob turn, and checks the other windows. A lock-byte assertion alone
cannot establish that a user can see the edit.

The edit paths had the same weak test. `plk_edit` and the knob-push claim
took any nonzero popup on the FX1 or FX2 page for SETUP, and a long hold on a
sample-locked step opens stock's sample-lock popup there: every knob turn
after it became a hidden page-2 lock and page 1 took nothing. All three
paths now share `plk_setup_open` (descriptor window, open flag, geometry).
`verify_plocks_p2`'s `samplelock` scenario holds a sample-locked step past
the popup on the FX2 main page and requires a page-1 lock and no page-2 one.

With SETUP already open, the same hold replaced SETUP with the popup, so the
knobs went to page 1 and a page-2 lock could not be removed on a
sample-locked step. `plk_hold_popup` answers stock's test before the popup
(`0x400588bc`) while FX SETUP is open. The display walk holds a sample-locked
step on both SETUP pages, and once with SETUP closed.

<a id="trap-page-plane"></a>
### The page plane `0x46c7e0ea` is not the screen

SCREEN copied the plane every drawer writes and passed its gate,
which compared the reply with that same plane. On an MKII it showed the SRC, AMP, LFO, FX1 and FX2 pages and none of MIXER,
the PROJECT menu, a SETUP window, a popup, BRAIN or the REC MATRIX
editor. The plane is the page layer only: the flush `0x40013abc` ORs it
and every window layer (list at `[0x460babf0]`) into the back buffer
`[0x400b9710]`, sends the diff, and swaps it with `[0x400b970c]`, which
then holds the frame on the LCD (`docs/firmware/PANEL.md` section 9).
Read the screen from `[0x400b970c]`, and check it against the panel
UART stream decoded by `tools/panel/panel_link.py`, not against the
plane. `verify_screen` does this with the boot popup and MIXER up,
on an empty card.

<a id="trap-icon-bit31"></a>
### Stock icon blit: bit 31 is the bottom row

**Seen:** CX OSC SETUP icons. Agents
nudged FDBK with `lsrl` expecting “down”, and the icon climbed the box;
`lsll` moved it down. DEC HOLD filled the column or used row h=11 and
read as a white square / clipped top stroke on SETUP.

**Rule:** the column long for blit `0x400128a8` (mask `0xfff80000`, 13
rows) has **bit 31 = bottom**, bit 19 = top. `pg_vline`-style row `0` is
that bottom bit; higher row indices are higher on the LCD. On a column
long, **`lsll` moves content down**, **`lsrl` moves it up**. Do not
invert from “y grows up on the page”. CX OSC settled values (unit OK on
CX 28): FDBK after Tim art + loop OR → `lsll #1`; DEC HOLD → single
hollow line at **h=10** (not h=11, not a fill). Documented in
`modules/cxosc/page.s` (header + `pg_ic_fdbk` / `pg_ic_decay`) and
`modules/cxosc/README.md`.

<a id="trap-displaced-instruction-resume"></a>
### A detour must resume before every displaced instruction it still needs

CX OSC's frame-builder detour at `0x4000d514` replaced the stock `movea.l
(%a4),%a0` and resumed at `0x4000d51e`. That skipped the following stock
`mvz.b (%a2),%d0`, which reloads the current START nibble before the second
FLEX render call. The first render used the normalized START, while the second
used stale `d0` from the original subframe offset; the packed frame then ended
with that many silent samples. The audible result was a short dropout/click
while turning FOLD with decay at infinity. Resume at `0x4000d51c` so the stock
reload and subsequent offset calculation both run. `verify_cxosc` invokes the
linked detour with stale `d0` and checks the stock continuation computes zero.

<a name="trap-movem-sp"></a>

### `moveml %sp@` is the mode-2 form: it stores at sp and leaves sp unchanged

**`MOVEML %SP@` IS THE MODE-2 FORM: IT STORES AT SP AND LEAVES SP
UNCHANGED — A SAVE/RESTORE PAIR WRITES OVER THE CALLER'S LIVE FRAME.**
GNU as encodes `%sp@` (address-register indirect) as mode 2, no
pre-decrement, so `moveml %d0-%d7/%a0-%a2,%sp@` stores the 44 bytes AT
sp: [sp+12] is the caller's return address, clobbered by d3's slot, and
the restore reads the same wrong place. The four cfgsel responder stubs
(usbaudio.s) saved registers this way across the cfgsel re-run
(usb_cfg_ready 0: brain, block not valid yet) and corrupted the
control-transfer handler's frame. The fix is the module's lea-framed
idiom (usbmidi.s): `lea %sp@(-44),%sp` before the moveml pair and
`lea %sp@(44),%sp` after — the movem writes into the reserved space and
sp round-trips. verify_usb's runtime rows exercise cfgsel with the block
invalid (the brain rows) and valid. Rule: a register-save movem through
sp needs either `%sp@-`/`%sp@+` or the lea frame; `%sp@` alone is a write
over the live frame.

<a name="trap-cfgsel-nch"></a>

### cfgsel served one MAIN and one CUE short of the declared channel count

**CFGSEL SERVED ONE MAIN AND ONE CUE SHORT OF THE DECLARED CHANNEL
COUNT.** The sum over the six settings added usb_main and usb_cue ONCE
each, so nch = 16 × TRACKS + MAIN + CUE + 2 × MASTER: the 20-channel
combo (TRACKS MAIN CUE) served 18 channels' worth of frame bytes while
AS_GENERAL declared 20, and the 22-channel combo 20. usb_nch is the single
source for the frame bytes (nch × 4), the high-speed cap and step
(≤ 20 channels polls at 250 µs, 22 at 125 µs), and the interface set, so
the descriptor shape and the frame loop disagreed on every channel-count
dependent word. Fix: nch = 16 × TRACKS + 2 × (MAIN + CUE + MASTER).
verify_usb's runtime rows pin the served geometry per row (geom), the
22-channel row the bInterval-1 endpoint. Rule: when a sum over the six
settings feeds descriptors AND a frame loop, the per-setting factor is the
one thing every consumer must agree on — check each term against the
descriptor it builds.

<a name="trap-producer-stride"></a>

### At .Lf_nomaster the branch was inverted: TRACKS OFF advanced 24 bytes of an 88-byte slot

**AT .LF_NOMASTER THE BRANCH WAS INVERTED: TRACKS OFF ADVANCED 24 BYTES
OF AN 88-BYTE SLOT.** The slot is the tracks field (64 bytes, written
only when trk != 0, through %a3@+ stores that advance a3 as they go) plus
the rest (24: MAIN/CUE/MASTER). trk != 0: a3 already sits at +64 from the
stores, so the walk adds the rest. trk == 0: nothing advanced a3, so the
walk must add 64 + 24. The old `beqs 2f` skipped the 64-byte lea exactly
when nothing had been written, landing every following frame's ring
writes 64 bytes early — tap identity garbage across the whole stream. Fix:
`bnes 2f`. Related, in the same producer: TRACKS OFF fell through into
PRE's bounds/gain pointer setup; the early return is `beq.w 7f`. verify_usb's
tap-identity check and verify_usb_post's per-frame ring reads both pin the
slot layout. Rule: a conditional slot advance is a walk of WHAT WAS
WRITTEN — the branch condition must name the write, not the setting.

<a name="trap-watchmem"></a>

### `--watch-mem` is one string: a second flag replaces the first

**`--WATCH-MEM` IS ONE STRING: A SECOND FLAG REPLACES THE FIRST.** The
argument parser stores the flag's value into one slot
(`watchMem = _argv[++i]`, tools/emu/ot_emu/main.cpp), and Rtos::watchMem
only ever adds ranges — nothing removes one. A batch run passing
`--watch-mem` twice silently watches only the last range, and the gate
reports on a range it never watched. Rule: one comma-joined
`--watch-mem addr,len;addr,len` argument; when a watch captures nothing,
check what the command line actually watched before suspecting the
runtime.

<a name="trap-frame-count"></a>

### A frame count past $7fffff reaches `move a,n1` with A2 stale, and a frame engine that stops after 50.7 minutes

**A COUNT WITH BIT 23 SET, LOADED INTO A AND MASKED, LEAVES A2 AT $FF AND
`move a,n1` LIMITS.** Core 0's frame count in `dsp_meter.asm` indexed the 16
OTOP cost cells (`move x:(r1+6),a / and #>$f,a / move a,n1`, then
`move x:(r1+n1),a`). At 8,388,608 frames the load sign-extends A2 to $FF,
`and` leaves it (`trap-a2-stale`), and the move limits n1 to $800000: the
cost read goes to a wild address. The unit's frame interrupt and every
counter on it stopped 8,388,607 frames after power-up (3,043.6 s at
2,756.25 a second), on an idle unit, twice (24 Oct 17:23, 25 Oct 07:41). The
port reads zero at the wild address and goes on; the OTOP costs after the
crossing are zero. Unconfirmed: that the read stalls the core on
the unit (an image with the count preset, Q1, stopped within seconds of boot;
Q2, with the wrap below, did not).
- Fix: `and #>$7fffff,a` after the add keeps the count below bit 23 (2^23 is
  a multiple of 16, so the slot index continues).
- Located by presetting: the ColdFire seq preset to 8,388,000 (P1) stopped at
  8,388,607 records from boot, so the stop followed the DSP count and not the
  ColdFire seq.
**Gate:** `verify_load_meter` `wrap` (`LM_FRAME0` = 2^23 - 1000; `--wrap-only`
runs just it): every OTOP slot sampled and the costs read (heaviest slots 1
and 9, core 0 sum above zero). Without the `and` the sum is 0. A counter
that must outlive 50 minutes at 2,756 a second needs a preset test.

<a name="trap-ep0-dma"></a>

### An EP0 reply is DMA'd from memory the CPU's cache may not have written, and one of 64 bytes breaks the next request

**A CELL THE CPU STORES RARELY STAYS STALE FOR THE USB DMA, AND A CONTROL REPLY
OF A MULTIPLE OF 64 BYTES MAKES THE NEXT REQUEST RETURN 0 BYTES.** Both found
on the first unit run of vendor request `0xc0/0x57`, both clean
under the port.
- `lm_stats` is stored once in 0.5 s; the controller reads RAM, not the
  copyback cache, so the request returned the same window for minutes and then
  jumped 100 windows at once, while `lm_dsp` and `lm_ot` (stored every frame)
  looked live. The reply is now copied into `lm_reply` through the uncached
  alias (`+UNCACHED`) and sent from there, the rule `usbaudio.s` states at the
  rings.
- A reply of 64, 128, 192 or 256 bytes left the next control request returning
  0 bytes once (63, 100, 252, 255 did not): `tools/hw/load_meter.py` alternated
  success and failure per process. The request now sends a byte short and the
  host resumes from `wIndex`.
**Gate:** `verify_usb_load_meter` checks the lengths and the offset; the port
cannot see the cache or the stale status, so a unit run (`load_meter.py`
repeated, `--for 10`: `windows` near 20) is the check.

<a name="trap-cave-round"></a>

### A floating cave rounded past the clone window landed on the chooser list

**THE OVERFLOW FALLBACK ASKED WHETHER THE CAVE STARTED INSIDE THE WINDOW, AND
THE ROUNDING HAD ALREADY MOVED IT OUT.** A floating cave starts at the clone
window's cursor rounded up to 128 bytes. `build_bus` sent one that ran past
`cave_limit` to the overflow run at `0x400d24d0`, but only if its rounded start
was still inside the window. A 57-module selection left the
cursor at `0x400d7b9e` with the long chooser list at `0x400d7bbc`; the round
put BATCH_BUGFIXES' 402-byte `PART_CHANGE_CARRYOVER_FIX` at `0x400d7c00`, on
the list, so it was neither moved nor bounds-checked and the build stopped at
`PART_CHANGE_CARRYOVER_FIX not free`, which names the victim and not the
cause. Fix: a floating cave goes to the overflow run when it ends past the
limit, wherever it starts, and one that fits neither region is refused with
both regions' ends. Past `0x400d7c3c` the stock image is data (the first byte
is nonzero), so no image that built before should move (inferred; `refhash`
is the measurement, and a 64-id build is the case to watch: its
`idspace.CAVE` limit sits below zero bytes the id tables fill only at the
end). Gate: none of its own; the refusal names both regions.

The run's own bytes are not free either: the stock DELAY reads the whole run
as entries 508..1023 of its coefficient table (`stock.DELAY_TABLE_END`;
the 16 bytes past the curve; all but SCALE
QUANTIZER's pinned tail at `0x400d2ca8` is kept now), and the
first form of this fix put the cave on them in a selection listing DELAY (the
kept-bytes check refused it: `DELAY keeps 0x400d24d0`). The overflow cursor
now starts past every byte a selected module keeps stock in the run.

<a name="trap-dram-clone-stage"></a>

### A DRAM clone's `CLONE_<key>` export is its staging address

**WITH A DRAM RUNTIME, `_exports["CLONE_<key>"]` IS WHERE THE CLONE IS BUILT,
NOT WHERE IT LIVES.** The clones are written at a staging address past the
image and every staged pointer is repointed to the runtime's `CLONE_<key>` at
the end (`_rt_patch`). The MODE-renames formatters are DRAM units linked
against the runtime's symbol, but the check that each equals its `emit()`
resolved the descriptor from `_exports`: STUTTR's `lea` was `0x40ae6f4e` in
the runtime and `0x40130836` in the emit, and the build refused with `the
linked label formatter ... differs`. No committed remix carries MODE renames
with DRAM clones; a selection with STUTTR, SPECTRUM and CHARACTER TXTR beside
MEMORY and KITS was the first. Fix: the check resolves a
module's own clone from `_psyms`, the runtime link. Rule: before comparing an
address from `_exports` with one from the runtime, ask whether the staging
repoint has run yet. Gate: the comparison itself, now that both sides are the
runtime's.

<a name="trap-staging-coincidence"></a>

### A runtime's own bytes can spell the clones' staging range

**THE FINAL SCAN FOR STAGING ADDRESSES READS EVERY EVEN OFFSET, SO TWO
UNRELATED HALFWORDS CAN MAKE ONE.** Growing CC MAP by 14 bytes made
octabam's build refused with `the DRAM runtime still holds a staging
address`. Nothing was stale: OCTA303's `o3_over` table is `.long o3_names`
then `.short 0x05f`, the shift put `o3_names` at an address with low half
`0x4011`, and the scan read `0x4011005f` against staging
`0x40110000..0x40110820`. The refusal named no word, so a CI cycle went to
adding the names. Moving staging until no word spelled it was not enough:
BLACKPYRAMIDS_303's packed tanh table spells `0x4011xxxx`, `0x4012xxxx` and
`0x4013xxxx`, and the stock image already spells `0x4012xxxx`, so the retries
found no free range. Fix: on a hit the build runs once more with staging in
a range that does not overlap the first, and compares the two runtimes. A
stale pointer comes from the link and moves with staging, so its bytes
differ; a coincidence keeps the same bytes and is kept. A word that moved is
refused, with its runtime address and the symbol under it. The image does
not depend on where staging was. Rule: a scan of raw bytes for a value range
needs a second reading before it refuses, and the second reading asks
whether the word moved. Gate: the scan itself, comparing the two runs.

<a name="trap-machine-clamp"></a>

### The machine list's key handlers clamp the cursor to 5

**A SIXTH MACHINE ROW FITS BY ACCIDENT; A SEVENTH NEEDS TEN MORE POKES.** The
track's machine list (`0x460e7386`) has a row count (`pea 5` at
`0x40079248`), a draw bound, a highlight bound and a commit bound, and ANALOG
BD, OCTA303 and BLACKPYRAMIDS_303 each poke those four from 5 rows to 6. With
seven rows (HOOKS `machine_rows`, ANALOG BD and OCTA303 together) the list drew and scrolled, but the cursor stopped on row 5: each of
the list's five key handlers (`0x40078c22`, `0x40078cb0`, `0x40078d2e`,
`0x40078dee`, `0x40078e7c`) clamps the cursor to 0..5 after moving
(`moveq #5,%d1 ; cmp.l %d0,%d1 ; bge.s ; moveq #5,%d0`), one past stock's
last row, so a single added machine never met it. The search was confused
by a second effect: a port script's key held for 0.25 s auto-repeats, so a
single UP moved two rows and landed on PICKUP. Fix: HOOKS pokes both
`moveq`s in each handler to 6; the gate presses UP for 0.06 s. Rule: when a
list grows, find every constant near its old size in the code that touches
the list (a byte search for the clamp found all five), and in a port script
hold a key only as long as you mean it to repeat. Gate: `verify_hooks`
(installed: the ten pokes) and `verify_analog_bassdrum_ui` on
`analog-bassdrum`; MACHINES (`modules/machines/verify.py`) runs its list over every top row for one and two clients.

<a id="trap-machine-row-constant"></a>

### A machine's own code compared the list's cursor with row 5

**ONE MACHINE ON ROW 6 PLAYED ONE MODEL AND SHOWED ANOTHER.** With DRUMMER on
row 5 and ANALOG BD on row 6 (MACHINES), ANALOG BD's engine pool chose 808
in the Part while its live byte (`0x80000830 + 72 × track`) kept 909.
`ab_engine_right` opened the pool only when the list's cursor
(`0x460e738e`) was 5. Every earlier image had ANALOG BD on row 5, so the
test never failed. The fix: a client reads its row from `<prefix>_mc_row`,
never a constant, including where it reads stock's cursor. The gate:
`verify_analog_bassdrum_ui` and `verify_analog_bassdrum_cf` take ANALOG BD's row from
`ab_mc_row`, and run on `machines`, where it is row 6.

<a id="trap-resident-import-exports"></a>
### Resident relinking must not publish imported staging symbols

A remix combining MIDI Part State and EUCLID failed the linked label-formatter
byte check: EUCLID's final descriptor address was replaced by its earlier
staging address. The resident unit's second link included imported `--defsym`
symbols in its global `nm` output. Publishing those as its own exports overwrote
the runtime provider's final `CLONE_*` addresses.

Keep imported symbols available to the resident link, but exclude them when
publishing its exports. `make check REMIX=midi-follow-events` exercises the
combination, including the build's formatter-byte and installed-image checks.

<a name="trap-dma-arm"></a>

### Narrowing the port's DMA arm rule broke a gate whose image never moved

**A CHANGE TO THE PORT CAN FAIL A GATE THAT CI THEN REPORTS AS A CACHED PASS.**
`716e682` narrowed `dsp56300.patch`'s arm rule: a DMA channel
armed with its request already raised fired at once only for the two host
interface sources, where `ot_emu` had set `setDmaTriggerOnArm` for every source
(the Octatrack arms its ESAI channels long after the ESAI raised the request).
`verify_remix_switch` passed with both rules; `verify_rec_threshold`'s `late`
scenario did not: the recorder took the input from a stale page, and the take
held no numbered sample within the detection frame (first sample `None`;
10 with the old port, the same image and script). Nothing showed it for a day:
the gate's image and inputs had not moved, so CI reported the gate cached, and
it surfaced only when REC THRESHOLD joined `octabam`. Found by building
the port at `8ccdd843`, at `9490cce` and at main against one image. Fix: the
revert of `716e682`. Rule: a change to `tools/patches/` or `tools/emu/` is a
change to every port gate's instrument -- run the port gates of the modules
whose behaviour leans on the changed rule (here, anything reading the ESAI's
input pages), not only the one the change was made for. Gate:
`verify_rec_threshold` and `verify_remix_switch`, both under the reverted port.

<a name="trap-wall-timeout"></a>

### A wall-clock timeout in a port gate failed on a loaded runner

**THE SAME TREE PASSED ON ITS PR AND FAILED ON MAIN.** A merge
bit-identical to its PR head failed `verify_remote`'s `COMMAND 1 and 2`: NEWPROJ and the PATTERN records
arrived after COMMAND 2, the LOADALL did not "in 120.0 s". The PR's run had
passed the shard in 474 s; main's took 958 s. The 120 s was wall time
(`ot_events.Events.wait_for` read `time.monotonic()`) while each tick advanced
the port 10 emulated ms, so a slower runner gave the reload fewer emulated
seconds. Every PR whose image moved then failed the same check.
`MenuPort.run` had the same blind spot: it passed the
port a soft wall cap (`run <ms> wall <s>`), and a capped slice "advances less
than ms" with nothing said.
Fix: `Events(..., clock=)` -- `verify_remote` passes the emulated clock, so its
timeouts are emulated seconds -- and `MenuPort.run` runs further capped slices
until the asked emulated ms have passed (a slice that advances nothing ends
it). A slice's cap must also sit inside the reply timeout: `ms/50` asked
`run 15000 wall 300` against `PortProc.BACKSTOP`'s 120 s, and a slow port was declared dead mid-slice ("PortDied: no reply
to 'run 15000 wall 300' within 120 s"); the cap is now at most BACKSTOP / 2.
Rule: under the port, a timeout or a settle is emulated time; a wall cap
only bounds a slice, sits inside the reply timeout, and the caller checks what
the slice advanced. Gate:
`test_ot_events.test_wait_for_times_out_on_the_given_clock`.

<a name="trap-two-clocks"></a>

### A gate timed its input from boot and its keys from the load's end

**THE INPUT AND THE KEYS RAN ON TWO CLOCKS.** `verify_rec_threshold`'s `late`,
`cancel` and `untrig` fed 10 s of silence from the DSP boot
(`--audio-in-from-boot`) and pressed TRACK 1 + REC AB 2 s into the live script,
which starts when the port marks the load ended. The press led the onset only
while boot and load took under about 8 s. Every branch merged
with main failed `cancel: stock's own start path ran under THR`:
the
gate's bare project (a `project.work`, no bank files) was marked loaded after
9.1 s, not 3.4 s; the press found the signal already there, armed and started
at once, and the second press ran stock's start. Under the port, the
1.40C itself and octabam's images all write the 15 missing
banks after that load (the bank writer `0x400917c8`, mask `0xfffe`, called from
`0x40084dc8`); with SEQ registered as a STORE Part client the load-end mark
(the engine idle at its queue receive) falls after those writes instead of
before them, and with SEQ's registration removed it falls before them again.
A project with its banks loads in the same time either way. STORE's Part
hooks probably move the idle gap (not traced).
Fix: `--audio-in-on-cue` holds a WAV silent until the script's `<ms> audio
start` line, and the gate cues every WAV at script 6 s and stages a complete
project from `tools/hw/ot_fresh.py`. Rule: a gate that compares two events
puts both on the script's clock; boot and load time move with every module.

<a name="trap-task-tag"></a>

### A gate told the sequencer from a key preview by the port's task tag

**THE TAG IS THE TASK THE WRITE INTERRUPTED.** `verify_trig_mute`'s `play` check
counted track 1's sample-trig writes (`0x46c7a810` <- `0x1d`) tagged `main` or
`engine`, to leave out the step keys' previews, which run in `sys`. Every write
comes from the same pc, `0x4009d42a`; the port tags it with the task the frame
work interrupted. In `octabam` with TRIG MUTE, one sequencer trig of the muted
run read `in sys` and was not counted: 1 against the 2 required, so the gate
failed on `octabam` and `octabam-verbs` while the module worked. The 4 s window held only
two loops of step 1 at best, so the bare test remix passed at the threshold.
Fix: count every write from the first `main` or `engine` one on (the play
scenarios press no key after PLAY) over a 6 s window. Rule: a port task tag
says what was interrupted, not who wrote; tell writers apart by the script's
clock or by pc.

<a name="trap-cf-frame"></a>

### A ColdFire save frame sized for the wrong register count overwrites the return address

**A COLDFIRE SAVE FRAME SIZED FOR THE WRONG REGISTER COUNT OVERWRITES THE
RETURN ADDRESS.** ColdFire `movem` has no pre-decrement or post-increment
form, so a stub opens `lea -N(%sp),%sp / movem.l regs,(%sp)` and closes the
same way, and N is 4 per register. PATTERN MUTE's first build used 28 for
eight registers and 32 for nine: the stub's `rts` returned into data and the
port stopped with `unimplemented opcode 00ff at 401715c1` (odd PC) during
LOAD PROJECT, caught by `verify_set`, not by the stub's own gate. The same
build hit three more ISA-C restrictions the assembler reports as `operands
mismatch`: `eor.l <mem>,Dn` (eor takes Dn as the source), `st <mem>` (Scc
takes Dn) and `move.b #imm,<abs.l>`. Rule: count registers, then multiply by
four, once, in a comment next to the frame.

<a name="trap-dram-bss"></a>

### A DRAM unit's `.bss` is not zeroed on the unit; the port boots zeroed RAM

**A DRAM UNIT'S `.BSS` IS NOT ZEROED ON THE UNIT.** The platform loads a
unit's image and leaves its `.bss` as the boot left it (the depack stage sits
inside it, `tools/remix/platform_build.py`). The port and `dsp_host` boot
zeroed RAM, so no port gate sees a flag that is only right when it starts at
zero. BRAIN's first-snapshot flag in `.bss` halted the unit on every
power-on ([FAILURE_MODES.md](FAILURE_MODES.md#a-halt-on-every-power-on-exception-vec04-addr400d7790)),
and an open-window handle in `.bss` made a display hook close a window that
did not exist. Rule: state read before the unit first writes it goes in
`.data` (`__attribute__((section(".data")))` in C), or is zeroed by the
unit itself. `tools/build/c_unit.py` refuses a C unit with `.bss` or
common symbols; `verify_brain` and `modules/chords/verify.py` check their
symbols' sections.

<a name="trap-unused-bytes"></a>

### An unused-looking project byte can be rewritten on save

**AN UNUSED-LOOKING PROJECT BYTE CAN BE REWRITTEN ON SAVE.** In the test
project the four bytes after the pattern chunk's flag byte were zero in all
256 patterns, and offsets 95, 2150 and 2200 of every audio track record were
zero in all 2,048 records. A SAVE PROJECT round trip with marker bytes there
returned `0xff 0x00 0x00` for the first three (the OS writes them from its own
fields) and `0xff` / `0xe9` / `0xe9` for the others. Offsets 18, 40 and 85 of
the audio track record came back unchanged in all 128 records of the bank.
Rule: zero everywhere is not proof a byte is spare; write a marker into the
file, load, save, and diff (`tools/verify/verify_pattern_mute.py` does it for
byte 40).

<a name="trap-scenario-watch"></a>

### `--watch-mem` given to a `--scenario` child logs nothing

**`--WATCH-MEM` GIVEN TO A `--SCENARIO` CHILD LOGS NOTHING.** A forked scenario
accepted `--watch-mem 0x80000008,4` and reported `0 write(s)` while the same
script run directly logged the writes with their PCs. Measure writer PCs with a
direct run (one script, one process); use scenarios for `--mem-dump` end
states.

<a id="trap-strcat-bound"></a>

### A shared string helper's bound cut the load's path

**A SHARED STRING HELPER'S BOUND CUT THE LOAD'S PATH.** REMIX SWITCH's
`strcat` stops a result at 30 bytes, sized for the dialog's line, and
`load_file` built the open path with it: `"/BRAIN/REMIXES/"` (15) plus a file
name over 14 characters lost its tail, and the open of the cut name returned
an error (`IO ERROR`). Under the port, `STOCK 1.40C.RMX` and a plain
`ABCDEFGHIJK.RMX` (15 characters) both failed with the same 13 checks, while
`STOCK 14.RMX` (a space), `STOCK1.40C.RMX` (a second dot) and
`ABCDEFGHIJ.RMX` (14 characters) loaded; the dump of `path` read
`/BRAIN/REMIXES/ABCDEFGHIJK.RM`. The gates missed it because every fixture
name was 12 characters or fewer. Rule: a bound written for one caller is not a
bound for the others; size each buffer's bound at the buffer, and give a
gate fixture a name at the longest the build writes (`make image` writes up to
19 characters).

<a id="trap-midi-only-frame-fixture"></a>
### A MIDI-only fixture can leave audio frame checks with no playing Part

A short Scenes P2 frame probe on a MIDI-only project read unchanged knob values:
all audio tracks' native playing-Part pointers were `0xff`, so the scene pass
correctly skipped them. The probe ended before its injected step-2 trig. In an
EUCLID composition the old MODE/TIME assumptions also did not describe the
selected effect's page-two controls.

`verify_scenes_p2.py` prepares the disposable EUCLID fixture with T1 active on
step 1 and checks RATE/MIX as its discrete/continuous pair. Knob values are kept
away from the edit clamp. The supplied project is unchanged. Check the playing
Part and the selected module's real parameter layout before interpreting a
constant frame value as a failure of event dispatch or scene interpolation.

The same MIDI-only input exposed an unstated BRAIN fixture dependency: its
save/menu probes expected T1 FX2 to be DELAY SERVER, but only seeded T2 FX1.
Saving T1's actual effect correctly produced no BusDelay record. `verify_brain.py`
now seeds both required effects in its disposable copy. Prepare every effect
whose identity a later assertion assumes, rather than inheriting it from the
operator's project.
Its MIDI logging probe also explicitly enables program-change reception on
channel 1 in a separate copy before asserting that the message queues a pattern.

BRAIN's gate builds its own `octabam-bus` image, so it belongs to the shared
isolated stage. Running it as an image gate replaced the selected Follow image
and made later Scales/Loopback gates fail on missing symbols. Declare gates that
build another image as isolated; `verify-remix` then restores the selected image
before its image gates run.

<a id="trap-file-buffer"></a>

### A file opened through the stock layer keeps unwritten bytes in the buffer you gave it

**A FILE OPENED THROUGH THE STOCK FILE LAYER KEEPS UNWRITTEN BYTES IN THE
BUFFER YOU GAVE IT.** `F_OPEN(fo, path, mode, buf, len)` takes the caller's
buffer as the file's own. PLOCKS P2's empty-file copy wrote its 16-byte header,
then filled that same buffer with 0xff for the body, and the header reached the
card as 0xff (measured under the port): so a write smaller than the
buffer waits there (when the stock layer flushes it is inferred, not traced).
Every empty `p2lkNN` file on a unit's card had no header, the next load refused
them all, and STORE's prompt came up at every load. Rule: while a file is open, its buffer belongs to the
file layer; write from anything else. **Gate:** `verify_plocks_p2`'s save
case stages a bank with no `p2lkNN.work` and checks the header SAVE PROJECT
gives its `.strd`.

<a id="trap-file-two-writes"></a>

### Bus edits and project writes can leave both files damaged

**Symptom.** `auxbus.work` contained project settings starting at byte 32.
`project.work` contained only 0xff from byte 32 to its end. STORE refused
the bus settings on CRC failure.

**Cause.** Unconfirmed. The panel handlers called the file layer directly.
Stock's close routine uses a shared transfer buffer at `0x4ecd3000`.

**Mitigation.** Panel edits mark the table dirty. Write a snapshot through
STORE at bank write or project save. Check the write and close results
before copying the working file to the saved project.

**Gate.** `verify_aux_control` checks both files after SAVE PROJECT and
reloads the card. Check both files on hardware for concurrent write damage.

<a id="trap-stock-scratch-regs"></a>

### A stock call returns with a0, a1, d0 and d1 changed

**A REGISTER KEPT ACROSS A `jsr` INTO STOCK IS ONLY SAFE IF THE CALLEE SAVES
IT.** MIDI SCENES' `mix` held the trig-snapshot pointer `scn_snap` in a1 for
the whole track × flat loop and called the stock CC sender `0x4009eec8`
inside it, which saves d2-d7/a2-a5 only (`docs/firmware/MIDI_SCENES.md`
section 4). After the first CC a pass sent, a1 was garbage (`0xffffffba` at
the next track, measured under the port), and every later
unlocked side read its "snapshot" from wherever that pointed. A user saw it
as a jump in a scene fade with CC locks on two channels: on one track the
first send comes after the reads, so the oracle comparisons (`b7`, `tg`, `tg2`,
one MIDI track) never saw it. Under the port T2's CC 1 went 31, **0**, 30 at
the unlocked end. Rule: after a call into stock, reload a0, a1, d0 and d1
before using them, or save them around the call. **Gate:** `verify_scenes`'s
`tt` scenario (two tracks, scene B locks only, a fader sweep): each channel's
CC 1 must fall monotonically to its Part value.

<a id="trap-scene-encoders"></a>

### A held scene replaces every encoder's handler: a window's editor never sees the turn

**PRESSING A SCENE KEY WRITES STOCK'S SCENE-LOCK KNOB HANDLER `0x40053498` INTO
EVERY ENCODER SLOT** of the dispatch table `0x46c7dede + 20·encoder`
(`0x40031944` jumps through it; the writer is `0x40031406`), over whatever the
open window installed. SCENES P2 hooked the FX SETUP page-2 editors
(`0x4003a9dc`, `0x4003abe4`) and checked "scene held" inside them, and its gate
called the editor directly, so it passed while no panel turn with a scene held
ever reached it: zero calls with SCENE A held, three without (`--watch-pc`). The user report was "trig locks on FX page 2 work but not scene
lock". The fix detours `0x40053498` itself, and SCENE B's twin
`0x40052e98`: scene B's layer installs its own handler, and with only A's
detoured a page-2 turn with SCENE B held wrote no lock. Rule: a gate for a panel gesture
drives the panel (`--live-script`), not the routine you think it reaches; and
in FX SETUP the first encoder event only shows the readout, the next ones
edit. **Gate:** `verify_scenes_p2`'s `panel` scenario.

<a id="trap-scene-layer"></a>

### A held scene's input layer goes over a window's: a turn locked a knob the window hid

**SYMPTOM.** In `octabam-bus`, with the TEMPO window open, a turn of A
with SCENE A held left the window's row (BusDelay's WET) unchanged and
wrote scene A's lock on T1 flat 0, knob A of the page under the window.
With the scene held before the window opened, the same turn edited the
Part and no lock was made. Nothing on screen showed either.

**CAUSE.** A scene key's record (in the main layer `0x400c090a`) carries a
sub-map: the scene's input layer, `0x400bb2a2` for A and `0x400bb2b6` for
B. The key dispatcher `0x40031734` appends it to the layer list, on top
of every layer, before it calls the press handler. That layer defines
encoders A–F and LEVEL (`0x40053498` for A, `0x40052e98` for B) and the
encoder pushes (`0x4005435c`, `0x40053a68`), so a window's layer pushed
earlier loses them all. A window pushed after the scene press is on top,
and the scene has no say.

**FIX.** TEMPO BUS's layer gives SCENE A and B records of its own: the
press finds stock's handler in the layers below and calls it, then pops
the window's layer and pushes it again. The encoders and pushes then
reach the window, which writes the lock itself (`modules/tempo-bus`
README, Scene locks). Any window over a page that should keep its knobs
while a scene is held needs the same.

**GATE.** `verify_tempo_bus`'s `scenes` boot (both orders, scene A and B,
a push removing a lock, a page-2 cell, no lock on any other flat).

<a id="trap-func-layer"></a>

### A key record in a window's layer is not reached while FUNC is held: FUNC+REC and FUNC+STOP ran stock's

**SYMPTOM.** TEMPO BUS's copy and paste, first built as REC and STOP records
in the window's layer (`TB_LAYER`) that tested FUNC: under the port FUNC+REC
copied nothing, and FUNC+STOP pasted nothing. The module's data (`CLIP`,
`UST`) read all zero after the keys.

**CAUSE.** FUNC's record in the main layer carries a sub-map, and the TEMPO
layer `0x400bb4ec` carries one of its own (`0x400c52aa`). The dispatcher
`0x40031734` appends every layer's sub-map for the key to the list before
the press, so with FUNC held the list ends `… TB_LAYER, 0x400bfa1e,
0x400c52aa` (list and cache read from the port with FUNC held). Handlers are
looked up after that rebuild and the last layer naming a key wins (inferred
from those dumps, not read from the dispatcher's code): REC and STOP resolved to stock's FUNC-map handlers
(cache `0x46c7d8ee + code*24`: STOP `0x40060eb4`, REC `0x4005e038`). A
record for FUNC itself in `TB_LAYER` (the scene keys' re-push) is never
chosen either: the FUNC map has a FUNC record of its own.

**FIX.** FUNC's record in `TB_KEYS` has press and release `-1` (stock's stay)
and a sub-map of its own, `TB_FLAYER`, holding the REC and STOP records. The
dispatcher chains every layer's sub-map, this module's last, so `TB_FLAYER`
is above stock's FUNC maps while FUNC is held and gone at its release.
FUNC+UP, DOWN and the rest still reach stock's FUNC map.

**GATE.** `verify_tempo_bus`'s `copy/paste` and `copy/undo` boots: the
values copied, changed and pasted read back from the live lanes. To find a
layer order like this: dump `0x460d165c` (the list head), walk the `next`
words, and read the handler cache with the key held.

<a id="trap-shared-framer"></a>

### Two MIDI inputs feed one framer: a USB message replaced DIN's running status

**SYMPTOM.** With a DAW sending program changes over USB and the Octatrack's
own MIDI out looped into its DIN input, patterns nobody chose were selected
(#1248). Under the port, DIN `90 3c 64 3d 64`, USB `C0 05`, DIN `3e 64`
parsed as `90 3c 64 90 3d 64 c0 05 c0 3e c0 64`.

**CAUSE.** USB-MIDI events and DIN bytes reach one FIFO (`0x40092bbc`) and
one framer (`0x40092bf4`), whose running status (`0x46100b70`), "second data
byte pending" flag (`0x46100b74`) and half-received message at the write
index are per framer, not per source. A USB event always carries its status,
so it sets the running status DIN's later data bytes are read with.

**FIX.** For a USB channel or system common event, `usbmidi_rx_decode` runs
the framer until the FIFO is empty, saves its state at SR `0x2700`, enqueues
and frames the event, and restores DIN's state (`usbmidi_rx_rs_save` /
`_restore`). Anything else that injects bytes into this FIFO needs the same, or
posts whole messages to the MIDI thread's queue instead.

**GATE.** `verify_usb_midi_din_mix`: running-status pairs, a USB message
between a DIN message's two data bytes, a three-byte USB message, and a DIN
SysEx followed by a stray data byte.

<a id="trap-late-frame"></a>
**A FRAME INTERRUPT THAT ENTERS ABOUT 150 µs LATE STOPS THE DSP'S FRAME
EXCHANGE.** At START and at a program change one frame interrupt runs 475 to
585 µs on every image measured, so the next enters late. On an MKII, a log of the last frame interrupts read over USB: an entry up to 149 µs
late is followed by one back-to-back frame interrupt and the unit runs on; an
entry 155 µs or more late by one skipped frame; the two stalls logged entered
149 and 155 µs late (two back-to-back frame interrupts, the second before its
grid time, then none; the sequencer holds step 1). A USB capture adds 25 to
30 µs to the START frame and moved it onto that boundary: 5 of 8 first STARTs
stalled with a capture open, 0 of 8 without, and 0 of 8 with 60 µs MORE in
every frame interrupt and no capture. Cost: the 0.5 hardware suite parked, a
day of first-START trials, and stalls earlier put down to the modules that
happened to move the timing (the CX OSC and STEM REC entries in
`FAILURE_MODES.md` have the same signature; not re-run). The mechanism on the
DSP side is inferred, not measured. Fix: FRAME GUARD holds an entry 110 to
190 µs late until it is 190 µs late (`modules/frame-guard/README.md`); with
it, 32 first STARTs and 192 program changes without a stall. Rule: ColdFire
time added to the frame interrupt can cause or cure a DSP stall by a few
microseconds either way, so an A/B that only adds or removes a module is not
evidence about that module; read the frame log (`tools/hw/framelog.patch`,
`tools/hw/ot_stall.py`) for the entry lateness before the stop. **Gate:**
`verify_frame_guard` (the guard's arithmetic; the window itself is a unit
measurement).

<a id="trap-hold-release-toggle"></a>
**DROPPING A STOCK HOLD TO KEEP A WINDOW OPEN CAN ALSO DROP THE HOLD'S RELEASE BOOKKEEPING.** A grid TRIG hold
(long press) does more than open the lock popup: stock's `0x400587d4` clears the bit for that key in the u16
`0x460d1a9e`, and the release path toggles the step's trig exactly when that bit is still set. LOCK EDIT's
`le_trighold` suppressed the popup while the audio editor was up but returned before the clear, so after
`[TRIG]+[BANK]`, releasing the editor-opening trig was safe, but re-holding the same step to audition it took
the trig away on release while the editor stayed open (8thmyth's MKI; port probe: `1a9e=0004`
and the step lost, with the editor and `0x460d173a` unchanged). Poking `0x460d173a` or replaying the bank
bookkeeping does not help; the release reads `0x460d1a9e`. Fix: when the editor is up, clear `0x460d1a9e`
and keep suppressing the popup. **Gate:** `verify_lock_edit`'s `lock` scenario re-holds for 400 ms with the
editor up and checks the flag is clear, no popup came, and the step and editor survive the release.

<a id="trap-frame-head"></a>
**A FRAME HOOK THAT HOLDS CORE B AT ITS FRAME HEAD CAN STOP THE CORE.** Core B has no idle of its own: its frame
head (`P:$51..$8d`) is two word-by-word handshakes with core A, and DLCOPY's hook sat between them at `P:$76`. A copy
there takes most of a frame. On a unit, core B stopped in the first track of the frame of a
copy that bound an effect, about 2 runs in 3 of a 10-minute program-change walk; core A then waits at `P:$a3` for
good and the audio stops. Cost: three days of unit runs and eleven test images; a frame overrun, the copy's
destination, the stack and the effect's own code were each ruled out by measurement before the hook's place was
tried. Fix: the hook is at `P:$342`, the frame's end (12 of 12 runs clean). What core B does in that first track is
not known, and the port and `dsp_host` run one core, so no gate sees it. Rule: long work on core B goes at the end of
its frame, after the last track; to see a stalled DSP, read it (`tools/hw/dlprobe.patch`, `tools/hw/dl_probe.py`: the shared
window through the core that still takes host commands), do not infer it from the ColdFire's side.

<a id="trap-pitch-destination"></a>

### PLAYBACK slot A depends on the machine

SEQ treated destination 0 as pitch when drawing its Harmony hint and
handling RIGHT. On THRU, that destination is INAB, so the manual screenshot
offered Harmony for an input selector. The old gate checked only the
destination index and missed this case. Both paths now use the resolved
PTCH label for audio, or NOTE on MIDI. The capture fixture assigns FLEX to
T1 in every Part before selecting PTCH. `verify_seq_tonal_port` checks
THRU INAB and FLEX PTCH, including the hint pixels and the RIGHT gesture.

<a id="trap-sequential-limiter"></a>

### Sequential sample loops were priced as alternative modes

A two-pass limiter runs both `do n7` loops. The counter previously took
the maximum, silently omitting the gain pass. Mark such modules with
`; CYCLES_SEQUENTIAL_LOOPS`; `cycle_count.measure` adds every loop.
`test_cycle_ceiling.py` checks sequential sums and preserves mode maxima.
The original limiter also used the previous block's level, allowing the
first transient through. The shared render gates now inject signed impulses
at and around block boundaries and check the actual first-block peak.

<a id="trap-seq-fx-context"></a>

### A byte read from a long track index selects T1

SEQ stores its zero-based track index in a big-endian long. Reading the
first byte for an FX descriptor lookup always selected T1. The lookup
now reads the long and uses the selected Part. PLOCKS P2 stores generated
locks by bank and pattern, so SEQ passes the bank index separately.
The SEQ scenario puts effects on T1 and T3, leaves T2 empty, and checks
both destination selection and the live parameter during playback.

<a id="trap-no-sample-voice"></a>

### A voice with no sample stops on its first frame and takes the retrig count with it

**A VOICE WITH NO SAMPLE ON THE CARD IS STOPPED ON ITS FIRST FRAME, AND THE
STOP ROUTINE ZEROES THE RETRIG COUNT.** USB MIDI TRACKS read "a retrig count for
one frame, no repeat ever" under the port (3 Nov 2026) and the search went
through the renderer for what cleared it. The renderer's sample reader
`0x40007960` calls the stop routine `0x40006820` when the voice's descriptor
(voice +4) has +8 non-zero (read 3 for a missing file, +12 = -12) or an empty
sample (read 1 for an empty slot), and it does so every frame; the routine
clears render state +4 (`0x8000489c + 40*t`). Note numbers still come out, so
the trig looks healthy. The fixture staged the slot the file's Part named, and
an old-layout project's Part reads as garbage while the engine plays another
machine, and sample locks point elsewhere again. Check voice +4 before reading
anything downstream of a voice, and put a sample behind every slot the track can
reach. `--watch-mem`'s PC found this in one run after reading had not.
**Gate:** `verify_usbmidi_tracks` with OT_PROJECT requires repeats on the wire.

<a id="trap-dormant-buffer"></a>

### A dormant stock buffer can sit inside a live one

**STOCK CODE THAT NOTHING CALLS CAN OWN MEMORY THAT LIVE STOCK CODE ALSO
USES.** USB MIDI brought up 1.40C's dormant USB-MIDI encoder, whose packet
buffer `0x4ecc8000` and EP2 OUT buffer `0x4ecc9000` sit 64 and 68 KB into the
mass-storage read buffer (`0x4ecb8000`, linear through a whole READ). Stock
never ran both at once. With CLOCK SEND on, a clock packet tore the first word
of about 2 % of the 64 KB blocks a host read in DISK MODE, the file on the card
intact, a different block on each read (#1256). Before bringing a dormant
routine into use, list every stock reference into its buffers' neighbourhood
(the 4 KB pages and the bases near them) and find what else uses that
memory, and when. Fix: USB MIDI is paused while the medium is the host's.
**Gate:** `verify_usb_midi_disk`.

<a name="trap-cf-copy"></a>

### A descriptor-copy test must check the bytes the clone did not overwrite

**A DESCRIPTOR-COPY TEST MUST CHECK THE BYTES THE CLONE DID NOT OVERWRITE.**
GRANULAR's compiler combined its byte loop into a `move.b` whose source
post-increment and indexed destination shared a register. Under Unicorn,
the clone shifted by one byte; tests of the newly written title and knobs
passed while the untouched header and enables were wrong. Materializing
the source byte through a volatile temporary prevents that combined form.
The linked-code and real-port granular gates now compare the retained
header/tail with the user's stock descriptor and check each parameter's
range, formatter and handler. This establishes the generated code under
those instruments, not a claim about the chip's execution of the old form.

<a name="trap-scene-startup"></a>

### A pre-load-step scene seed can be overwritten by sequencer setup

**A PRE-LOAD-STEP SCENE SEED CAN BE OVERWRITTEN BY SEQUENCER SETUP.**
GRANULAR's scene gate wrote the A endpoint with `--step -:poke`, then
heard 419.388 Hz instead of 300 Hz; the later B endpoint reached 600 Hz.
The port executes '-' steps before its sequencer bank/Part and MAIN-level
setup, which rewrites the same gain weights. Seed them with `--poke`
after that setup, and use numbered steps for the later transition.
`verify_granular_port` checks both endpoints in MAIN audio, not only a
final parameter dump. Its 24-bit cases also set `LOAD_24BIT_FLEX=1` and
assert the real pool flags: a 24-bit WAV with the setting off loaded a
16-bit pool and never exercised the intended decoder.

<a name="trap-cf-bss"></a>

### Implicit C globals are not serialized DRAM boot data

**IMPLICIT C GLOBALS ARE NOT SERIALIZED DRAM BOOT DATA.** GRANULAR's state
and descriptor were implicit zero-initialized globals in `.bss`, outside
`runtime.bin`. The port's zero-filled memory hid their missing boot bytes;
the DRAM boot gate rejected the declared mutable ranges as exceeding the
payload. `-fno-zero-initialized-in-bss` affects explicit initializers, not
implicit ones: initialize those globals with `= {0}` or `= 0` so the
compiler places their zeros in serialized `.data`. The linked GRANULAR
gate checks the zeroed payload ranges before running, and
`verify_dram_boot` checks their owners, extents and boot delivery.

<a id="trap-timer-callback"></a>

### Cancelling a stock soft timer from its own callback drops every other pending timer

**STOCK'S `UNTIMER` (`0x40031abc`) CALLED FROM INSIDE A TIMER CALLBACK SETS THE
TIMER LIST'S HEAD TO ZERO.** MORPH's long-press timer cancelled itself from its
callback whenever a track key was released before the long press. In AED the
track marker moved to the new track while the title and sample stayed on the
old one, and the panel stopped redrawing while encoders still changed
parameters; leaving AED and opening it again cleared it. It happened on about
half of the track changes. The tick dispatcher (`0x4003197a`) calls the
head timer's callback, then reads that node's next pointer (`+12`) and stores
it as the head (`0x460d1e08`). `UNTIMER` of the head node clears that pointer
(`clrl %a1@(12)`), so the dispatcher stores 0: every other timer in the list is
never fired or re-armed. Fix: inside a callback, clear only the slot's callback
field (`0x460d5a28 + 16*slot + 8`); the dispatcher then unlinks the slot and does
not re-arm it. Call `UNTIMER` from key handlers and other non-callback code only.
**Gate:** `tools/morph/test_morph.py` (`no_untimer_in_callback`). Stock does this itself in tap tempo; [TIMER FIX](../../modules/timer-fix/README.md) makes it safe (`verify_timer_fix`).

<a id="trap-timer-slot-reuse"></a>

### A callback that frees its own timer slot first gives it to the next TIMER

**AFTER NO ON A TEMPLATE'S SCREEN IN BRAIN > TEMPLATES, UP AND DOWN STOPPED REDRAWING EVERY MENU UNTIL A POWER
CYCLE.** The cursor moved; a track change showed it. BRAIN's `back_cb` cleared its slot's callback field
(trap-timer-callback) and then opened TEMPLATES, whose enter armed the list's live timer. `TIMER`
(`0x40031a0c`) takes the first slot whose callback field is 0, which was the slot the dispatcher was still
running. It set a new due time and linked the slot further down the list. The dispatcher (`0x4003197a`) then
read that slot's next pointer as the new head, so every timer between the old head and the slot's new place was
never fired again; stock's redraw timers were among them. Fix: a callback clears its own callback field as its
last step (`timer_take` at the start, `timer_end` at the end, `modules/brain/brain.c`), so no `TIMER`, popup or
state's enter inside it can take the slot. **Gate:** `verify_brain` panes group: after NO on a template's
screen, every slot in use is linked from the head (`0x460d1e08`).


<a name="trap-port-xfader"></a>

### The port plays silence until a crossfader message arrives

**A PORT RUN WITH THE TRANSPORT PLAYING AND EIGHT TRIGGED TRACKS CAPTURED EXACTLY ZERO ON MAIN.** The ten-entry gain
table `0x80003c60..0x80003c88` is zero until a crossfader message builds it (`0x4006269a`, CC 48 or the panel
crossfader's kind-4 message); the panel's ADC scanner that posts it on a unit is not modelled. With a `pot` event or a
CC 48 at any value, MAIN starts on the next frame. **Fix:** send `pot <n>` before the first audio measurement in a
scripted run. **Gate:** none; `verify_aux_scenes` sends `pot` first.

<a name="trap-start-after-pc"></a>

### A MIDI start sent 0.1 s after a program change did not start the sequencer

**A 90 S SOAK REPORTED "NO PROBLEMS" WITH THE TRANSPORT STOPPED.** Start (`0xFA`) sent 0.1 s after a program change was
ignored: `0x800065b8` byte 3 stayed 0, program changes took effect in 0.1 s (a playing unit queues them for tens of
seconds), the recorder never ran and the load read 31 % where a playing run reads 75 %. The cause of the dropped start is
not established. **Fix:** wait 3 s after the program change, send the start, and require `0x800065b8` byte 3 to read 1
before measuring; log it on every poll. **Gate:** none.

<a name="trap-load-settle"></a>

### `wait_running` returns before the loaded project's own state has arrived

**A SOAK SENT ITS CCS ON THE PREVIOUS PROJECT'S BUS CHANNEL.** After leaving DISK MODE, `wait_running` is true while the
new project's `auxbus.work` is still loading: for about 5 s the BUS channel (`ax_channel`) and the Part table read the
old project's values (channel 1 against the fixture's 16, sends all zero). **Fix:** wait until the channel and a known
stored value read as the loaded project's, twice 2 s apart, before sending. **Gate:** none.

<a name="trap-writeback-blocks"></a>

### A closed file's block count changes when the kernel writes it back

**A PASSED GATE FAILED IN ITS CARD CLEANUP** with `card changed during cleanup; stopped`. `card_retention` compared each
card's `st_blocks`, and ext4 changes that count when it writes the page cache to disk, with the size, mtime and ctime as
they were. **Fix:** identify a file by device, inode, size, mtime and ctime. **Gate:** `test_card_retention`.

<a name="trap-usb-reenumerate"></a>

### A re-enumeration can fit inside one audio block of the port

**`verify_usb` FAILED NOW AND THEN ON ITS FULL-SPEED PACKETS** with `sizes [880, 960]`, which are high-speed packets. The
device takes alt 0 down at its next audio block, and the port holds device time while a streaming endpoint waits for the
host. Alt 0, the reset, the enumeration and alt 1 could all land in one block, so the stream never stopped and never read
the new bus speed. A `sleep` in the script need not pass any device time. **Fix:** poll EP3 IN after alt 0; each poll takes one poll
interval of device time. **Gate:** `verify_usb` polls 40 times before it changes speed.

<a name="trap-usb-run-end"></a>

### A short `run` can end before the port has taken a USB transfer

**A PASSED GATE TIMED OUT ON `out 2`.** Under `--interactive` port time stands still between commands. The port polls the
bench socket every 256 instructions, and an idle 1 ms `run` can execute fewer, so the transfer stays unfinished however
long the gate waits on the wall clock. **Fix:** when the reply is not there after the run, `run` on and look again,
up to a limit in port time (`usb_out` in `verify_usb_midi_clock.py`). **Gate:** `verify_usb_midi_clock`.
