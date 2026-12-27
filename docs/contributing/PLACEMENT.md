# Placement: where a module's code goes, and what is free

The OS is a fixed 1.1 MB block of Elektron's code. A module declares what
it is, not an address; the build decides which bytes land where.

## The two placement classes

| class | declared as | where it lands | budget |
|---|---|---|---|
| **ROM cave** | `CavePatch` (pinned hex, or a `.s` source that is the truth) | one of the OS image's free zero runs; floats after what precedes it unless pinned | ~8.4 KB total, shared by everyone |
| **DRAM unit** | `Linked(..., dram=True)` | linked with every other DRAM unit in the remix as one image, packed, appended after the OS behind octabam's loader, depacked at boot into the platform's arena reserve | the pages the remix claims (MEMORY), off the unit's sample/recorder pool |

Two DSP-side classes exist for code that must not take space from the effects
(the first by sanderlegit):

| class | declared as | where it lands | budget |
|---|---|---|---|
| **Pinned DSP section** | `DspSection(pins=(...), pin_split_label=...)` | fixed P addresses instead of the harvested effect region: the interrupt vectors stock leaves as `jmp *`. One address per piece, cut at one label with a one-word bridge jump, so a section can span two runs and cost the region nothing | read from the image: payload A 50 dead words (`$02..$0F`, `$1A..$1B`, `$1E..$3F`), payload B 58 (`$02..$0F`, `$14..$3F`) |
| **Tail DSP section** | `DspSection(tail=True)` | where the payload harvests nothing: above the payload's code in internal P, in a load record of its own that a pre-boot copy of the payload carries (below) | payload A 33 words (`$1fdf..$1fff`), payload B 609 (`$1da0..$1fff`); costs a DRAM region of about twice the payload |

Stock's unused vectors are self-jumps: an interrupt that fired there would
spin the core in it for good, so stock never enables them.
`tools/verify/verify_dsp_vectors.py` checks that on every build (the runs
are all self-jumps; no DMA whose vector is in one has DIE set; no ESAI
control word has an interrupt enable; the set of peripherals either
payload configures is the audited one), and that gate is the licence for
the class. The build refuses to pin over anything that is not still the
stock pattern and asserts that both pieces assemble to the same length at
either origin. The ledger claims the pin by name.

REMIX SWITCH's DSP park is the one user: 31 words at `P:$20..$3E` (entered by
`jsr` at `P:$1E`, host command `$0F`), a one-word bridge, and 8 words at
`P:$06..$0D`. `$02` (stack error) and `$04` (illegal instruction) stay
stock's freeze-traps. The chip runs code in the exception-vector slots and
takes the bridge jump between two runs.

The top of P is free. The core's default map gives 8K words of P: a word
written at `P:0x2000` or above does not read back, while the spare `P:0x1fe0`
does (`modules/pextprobe`). Payload A's code ends at `0x01fdf` (33 words
spare, `0x01fdf..0x01fff`), payload B's at `0x01d9f` (609). Stock's low P
is full: A loads all 8,159 words in 66 records, B all 7,583 in 46, with no
holes. No record covers the spare words, and growing payload A's blob in
place would shift B (it begins on the byte A's ends), the
`FUN_40001b18(0x400f59ef)` call site, the boot copy and the immediates in
the bootstrap-reprogram path at `0x40000450` (A's size `0x136cb` at
`0x40000476` and `0x400004d4`, `79563` at `0x40000488`, B's address at
`0x400004b0` and `0x40000500`; that path runs only when `0x3ffc` is below
`0x400dea48`).

**The tail** (`DspSection(tail=True)`) reaches it without
moving anything. The normal boot hands the DSP loader only a pointer
(`pea 0x400e2324; jsr 0x40001b18`, the pointer at `0x40001e8e`; B's at
`0x40001ed4`), and the records end at the first space word above 2. Where
a payload harvests nothing (every stock effect kept), the build assembles
a tail section at the first word above the payload's internal-P records,
splices one P record holding it in front of a COPY of the payload's
terminator, ships the copy as a pre-boot payload of octabam's loader into
a DRAM region of the platform arena (`dsp_tail_A`: the payload's length
plus 4 KB, twice, unpacked then packed: 167,318 B, 28 pages for payload
A), and pokes the pointer at it: the route ANALOG BD's builder
(`tools/build/ab_image.py`) takes for its X record. Stock bytes and
payload B stay where they are. A remix with a donor region places the
section there instead. USB's RX inject (29 words, `P:$1fdf..$1ffb`) is the one
user; `remixes/test/usb-io-stock14` builds it.
Not covered: the reprogram path above uploads from its immediates, so if
it ever ran it would load payload A without the tail record (ANALOG BD's
uploads have the same exposure); and tools that read a payload from the
image's own records (`dsp_modmap`) do not see the tail.

The OS-image edits every class needs (a detour at a stock instruction, a
poke, a grown table) are `Detour`, `Poke`, `TableGrow`, wired by symbol;
stock bytes a module relies on without writing are a `Keep`.
`tools/remix/ledger.py` refuses two modules that claim one byte before
a byte is written.

## Code in the shared window

A DSP core's P ends at `P:0x1fff` on the default map (`DSP.md` section 3), so
code that is not in the image's P records has to run from the shared window,
`P:0x30000..0x3ffff`. Both cores run code from it, core 1 included when the
code sits in payload A's half (`modules/pextprobe` checks this on a unit). The
window is one memory: the words are visible to both cores, so one copy of a
routine serves both.

The loader that copies effects into the window while a track uses them, the reverb guard and the window's
layout are in [DEMAND_LOADER.md](DEMAND_LOADER.md).

Which words are free, from `tools/remix/dsp_ranges.py` (the ledger's claims, not a
measurement):

| remix | payload A's half `0x30000..0x37fff` | payload B's half `0x38000..0x3ffff` |
|---|---|---|
| `octabam-bus` | free: `0x30048..0x30800` (1,976 words), `0x35800..0x36000` (2,048), `0x36402..0x36500` (254), `0x36700..0x37da3` (5,795); 10,073 in all. Owned: stock staging `0x30000..0x30048`, BusVerb `0x30800..0x35800`, the bus scratch `0x36000..0x36200`, AUX RETURNS' rings `0x36200..0x36402`, AUX FRAME `0x36500..0x36700`, the resident code from `0x37da3`, and from `0x37f00` the mailbox, LOAD METER's figures and FRAME RECOVERY's sums | BusDelay's LineL, all of it |

Running an effect from the window costs about one more cycle for every word it
fetches, so close to double for ordinary one-word instructions
(`CYCLE_SCAN.md` section 1). `CHIP.md` also records contention per 8 K block when
both cores use the same block. Not measured: whether the stock effects a remix keeps use any of the words
the ledger shows as free.

The other lever in `CHIP.md` is the OMR memory switch (MS, MSW1:MSW0), which would give
a core 16 K, 24 K or 32 K words of P at the cost of Y (48 K, 40 K, 32 K, 24 K);
nothing writes OMR in either payload and it has not been tried. The bus remix's
BusVerb and BusDelay own `Y:0x4000..0xc000` on each core.

## The 64-id layout

`Remix.id_space = 64` (`tools/build/idspace.py`). The build works on the stock
layout throughout, writes the tables it grows into a virtual window, and
`idspace.convert` turns the finished image into this layout:

- Each payload gets one more X load record at `X:0x8da0` (129 words:
  INIT[64], PROC[64], a spare), appended before its terminator (+396 B each).
  The six `move x:(r1+$215|$235),r2` words of the dispatcher (A `P:0x4b4`,
  `0x4cb`, `0x4ce`, `0x4ea`, `0x501`, `0x504`; B `0x2a9`, `0x2c0`, `0x2c3`,
  `0x2df`, `0x2f6`, `0x2f9`) are repointed. The old record stays, holding the
  entries for ids below 32, so tools that read `X:0x215` see them.
- B moves by A's growth. The boot copy sites take the new lengths and starts
  (`0x40000478`, `0x4000048a`, `0x400004d6`: A; `0x400004ac`, `0x400004fa`: B;
  `0x400004b2`, `0x40000502`, `0x40001ed4`: B's start). The image keeps its
  size: B's end now covers the head of the SRAM-init image (`0x401086f4`
  onward), whose first 792 bytes are zero but for eight at offset `0xe8`. The
  routine at `0x4000f938` that copies that image to SRAM is replaced by a
  60-byte cave at `0x400d797c` that zeroes the covered head, writes the eight
  bytes and copies from B's new end.
- `FX2_IDS` and `ID2POS` are written at `0x400d79bc` and `0x400d7abc` (256 B
  each, just below the long chooser list) and the nine stock `lea` sites that
  read them (`idspace.LEA_SITES`) are repointed. The three regions are
  reserved: the build ends its caves at `0x400d797c`. FX1's tables stay at
  their stock addresses.

- The stock Part validator (`0x40002318`) clamps each FX2 id byte to 31 as a
  project loads (`moveq #31` at `0x400023de` and `0x400023e4`).
  `idspace.convert` raises both to 63 ([TRAPS.md](TRAPS.md#trap-id-clamp)).

`X:0x8da0..0x8e20` behaves as X RAM on the chip; the 1,024 words above it do
not read back, so the record sits at the end of the X RAM that exists. Whether
stock uses those 129 words for something else is unconfirmed.

With the layout, BBD on id `0x25` loads from a project and runs on both cores,
and can be picked from the FX2 chooser (`verify_ids64_load`). Only the test
remixes `ids64` and `rs64` use it. Not checked: the FX1 side, and anything else
that reads or validates an FX2 id of 32 or more (scene and p-lock writes, Part
copy, the MIDI pages, `kill.s`).

## The free ROM

Zero runs inside the OS image (`0x400c0000..0x400d8000` scanned for runs
≥ 64 B). The region above `0x400d8000` reads zero but is the PROJECT
subsystem's RAM and is refused: octalab put a menu table in the 15 KB zero
run at `0x401087e4` and the unit raised `VEC:03` in the menu draw loop
(octalab).

```
0x400c45b0..0x400c4702     338 B
0x400d24d0..0x400d2ce0   2,064 B   (ALL of it is READ by the stock DELAY as table data: entries
                                    508..1023 of its coefficient table, the LP index reaching 1016
                                    and the boot init entry 1023; a cave there changes the DELAY's
                                    output. A remix that lists DELAY
                                    keeps 0x400d24d0..0x400d2ca8 zero; the tail is SCALE
                                    QUANTIZER's pinned qzs/qzk, a known exposure,
                                    stock.DELAY_KEEP_END)
0x400d2ee6..0x400d3020     314 B   (refused at placement by the build:
                                    a live descriptor, modules/midi-scenes' CAVE2 note)
0x400d64da..0x400d7c3c   5,986 B   (the FX2 chooser's NONE row + terminator sit at
                                    0x400d6b00 in every build; descriptor clones
                                    grow from 0x400d6b20)
```

## The DRAM

Measured with `tools/emu/ot_emu`: boot to the RTOS handoff, project load
and 300-2,000 frames of play, `--watch-pc` armed before boot, `--mem-dump`
at exit, the write watch folding the uncached alias.

| range | what |
|---|---|
| `0x40000000..0x47ffffff` | the cached SDRAM, 128 MB |
| `0x48000000..0x4fffffff` | the same memory uncached: `SDCS0 = 0x4000001b` is a 256 MB decode over a 128 MB part (NXP's own example uses `0x1a` for 128 MB); `CACR = 0xa50ce100` has `DDCM_P` (default data mode cache-inhibited) and `ACR0 = 0x4007e020` covers only the lower 128 MB copyback; no MMU |
| `0x40a955e0..0x46025de0` | the audio page arena: 14,602 × 6,144 B = 89,720,832 B = 85.56 MiB, Elektron's "85.5 MB" (cold init `0x40096f7a`: count `0x390a`, free-list fill to 14,603, `memset(0x40a955e0, 0x05590800)` at `0x40097006`; the Flex cap is the `0x04000000` literal at `0x40004028`). Octakit took the top 528 pages and octamax 2.0 the bottom 64 (base moved to `0x40af55e0`); octabam's platform reserve takes the bottom pages its remix claims (MEMORY) |
| `0x45d0dde0..0x46025de0` | Octakit's window ("reserved recorder pages"). Stock's engine zero-fills exactly this extent at project load, twice; her post-clear relocation re-depacks from a stage the OS never touches |
| `0x46025de0..0x4763d580` | zero-filled at boot by the loop after the boot detour (`0x40000518`); the base of stock's object pool (`pool_init(0x46025de0)` at `0x4002000e`): globals and heap. Not free; its first long is also zeroed by every clear that ends at the arena's top (the stock `memset` writes one long past a length that is a multiple of 16; `docs/firmware/STEM_REC.md` section 19.1) |
| `0x47500a10` | an 8,704 B sector bounce buffer just below the rings (`0x4f500a10 − (offset & 511)` at `0x40091f94`) |
| `0x47502c10..0x47fc7410` | the stock delay rings, 10.8 MB: eight rings of 1,411,200 B (wrap `cmpil #1411200` at `0x4000359e`) at a stride of 1,411,328 (`addil #1411328` at `0x40003386`; 128 B, one 16-sample frame, of pad); the boot memset at `0x40002fb4` (`lea 0x4f502c10`, 705,664 × 16 B) ends at `0x47fc7410`; the delay frame routine's four `#0x4f502c10` adds. Stock never names `0x47502c10`; every reference is through the alias. Cleared ~38 M instructions after the boot detour returns; live audio memory after that. Not free |
| `0x47fc7410..0x47fe0000` | 101,360 B between the end of the rings and the 128 KiB Octakit kept below the reset stack. Octakit keeps its boot-time stage (72,959 B) at the bottom of it. Not clean: stock's engine task names four buffers inside it through the alias (`0x4ffc7610`, `0x4ffc9010` sector bounce buffers; `0x4ffcb220`, `0x4ffce230` two arrays of 769 × 16 B descriptors), and with static samples in the project the port fills `0x47fc8fe4..0x47fcd9e4` (18,944 B, 37 sectors, the PIO sector loop `0x40015472..0x4001548e`) at project load, inside her stage from `+0x1bd4`. Nothing seen above `0x47fcd9e4`; no literal names anything above `0x47fd1240` |
| `0x46000000..0x47502c10` | ~21 MB outside both big clears |
| inside the row above | fixed firmware buffers named by static reads (addresses are the uncached alias; cached = minus `0x08000000`). Sizes unmeasured. `0x4ec94004`/`0x4ec94008`: READ CAPACITY(10) reply, 8 B (`0x4001e350`, `0x4001e35a`). `0x4ec94800`: USB dQH list (`usbaudio_in.s`). `0x4ec94900..`, `0x4ecc8000`, `0x4ecc9000`: EP2 dQHs, dTDs and buffers (`modules/usb/README.md`). `0x4ecb8000`: the USB mass-storage worker's sector buffer (`0x4001eed8`, `STEM_REC.md` section 7.7). `0x4ecd3000`: the buffered file layer's staging buffer (`STEM_REC.md` section 7.5) |

What the port cannot see: caches (it has none), the recorder, anything
after the handoff, and DMA traffic (the eDMA's descriptors and completions
are modelled but no bytes move, so a region only DMA writes to reads as
never written). The rings are known from the CPU's own memset.

### Octakit's DRAM (Em's own image, not octabam)

|  | range | bytes |
|---|---|---|
| runtime (code + data) | `0x45d0dde0..0x45d32675` | 149,653 |
| code budget (`0x25000`) | ends `0x45d32de0` | 1,899 spare |
| 256 Kits × 6,322 B (`PART_PAYLOAD_SIZE 0x18b2`) | `0x45d32de0..0x45ebdfe0` | 1,618,432 |
| 128 spill payloads (undo, clipboard, rollback) | `..0x45f838e0` | 809,216 |
| descriptors, bitmaps, names, UI rows, undo | `..0x45fb2f42` (`__gk_planned_end`) | ~190,050 |
| slack | `0x45fb2f42..0x4600154b` | 320,009 |
| backup copy of the runtime | `0x4600154b..0x46025de0` | 149,653 |
| the region (`RUNTIME_START..RUNTIME_END`) | `0x45d0dde0..0x46025de0` | 3,244,032 |
| the stage (signature + packed runtime) | `0x47fc7410..0x47fd910f` | 72,959 |

The sizes change with Octakit's version.

## The platform reserve

octabam's runtime and stage live in pages taken off the bottom of the
audio page arena at `0x40a955e0` (`tools/remix/arena.py`), the way
octamax 2.0 takes its 64. MEMORY (`modules/memory/README.md`) sizes the
reserve per remix from the claims: the linked runtime, its stage and
`.bss`, every DramRegion and every fixed-address ArenaReserve (a fixed
1,707 pages, 10,487,808 B, `0x40a955e0..0x41495de0`).
The base literal moves up by that much at its 23 sites (22 direct plus
`lea base+6144` at `0x40094a62`; the literal's other use, `cmpal` at
`0x400254f8`, is the end of PURGE SAMPLES' walk over the banks and stays
stock: moved, the walk ran off the end of RAM, `tools/remix/arena.py`), and the four geometry words (page count,
free-list fill limit, arena clear length, recorder page cap) are computed
from the reservation (`tools/remix/arena.py` stacks any number). `midi-scenes` yields base `0x41495de0` and 12,895 pages (75 MB)
left. The runtime is linked at the reserve's base; the stage follows it
page-aligned; the ceiling is the reserve's end; a unit's `.bss` must end
below it. KITS's library (1,622,944 B) and PLOCKS P2's table (1,572,864 B)
are `.bss` there.

**REMIX SWITCH's stage** (`modules/remix-switch`) is a fixed claim in this
reserve, its top unless a DRAM region needs more (STEM REC's 8 MiB ring
has no room below it and sits above),
`0x41200000..0x41495de0`: a 64-byte mailbox, a 40-byte copy stub at
`+0x100`, the staged image from `+0x1000` (2,706,400 B). The running OS
writes it just before a reset and the next boot's OS entry reads it before
anything else runs; nothing between a reset and the OS entry writes SDRAM
outside the image the bootstrap unpacks (`docs/firmware/ARCHITECTURE.md`
section 3a). In a remix carrying the module, `verify_remix_switch` refuses a
runtime and stage that reach the mailbox, and a DRAM region over the stage.

The OS never touches a reservation again: the arena clear starts at the
new base, the boot-time copies follow the literal, and the page allocator
hands out only indexes below the new count. The cost is 10 MB of an
85.5 MB pool, off the recorder share by default.

## The loader

`tools/remix/loader.S`, derived from Em's Octakit loader with attribution:
a stub at `0x4010fdf0` (the byte after the OS image) that the boot site's
`jsr 0x40001e50` is redirected into by octabam's three-byte poke. It
replays the boot-continue call, then for each payload in its table: copies
the staged blob (4-byte signature + `GKA3` stream) to its persistent stage
through the uncached alias, hash-gates the packed stream (rolling ×33, the
same function her OS-resident helper computes), checks the `GKA3` header,
depacks with the firmware's own aPLib routine at `0x400e0aca`, hash-gates
the result, and copies a backup if asked. Any mismatch hangs the boot
visibly.

`tools/verify/verify_dram_boot.py` (in `make verify`) boots the built image
under the port and checks that the loader ran once, never hit its hang,
and that every window reads back equal to its linked image except the
bytes a runtime writes about itself.

## Shared sites

A stock site claimed by two modules is refused by the ledger unless a platform module or a bridge carries it:
[SHARED_SITES.md](../specs/SHARED_SITES.md).

## Open

- The reserve is what the remix claims (MEMORY); the ledger refuses
  claims that leave fewer than 2,048 pages. The route that costs no sample memory (a remix with
  the stock DELAY off both choosers detouring its frame routine
  `0x400031a0` so the eight rings are never written, 10.8 MB) is
  unmeasured; whether the routine has duties beyond the delay is the
  question.
- `0x46000000..0x47502c10`: measure with samples loaded and the recorder
  running before placing there.
