# How the testing works

Every claim in this repository is checked without hardware against a copy
of OS 1.40C: by CI on every push, on runners that download it for the run
(section 11), and on the developer's own machine against their own copy, one
gate script at a time while they work. The whole-remix checks and
`make reach RUN=1` run locally only to reproduce a failure CI reported
(`CONTRIBUTING.md` "Before you open a PR"). This page
is the whole mechanism: what runs, what each gate proves, how a change is
routed to the gates it can affect, how the gates are made fast, how to
write one, and what none of it can see. `CONTRIBUTING.md` is the contract
a pull request signs; this page is how it is met.

```
make check REMIX=<name>          one remix: build, cycles, the shared gates, the remix's own gates
make reach [RUN=1] [FULL=1]      the gates this branch's diff reaches, in order; RUN=1 runs them; quick unless FULL=1
make accept REMIXES="..." ...    the same gates under a strict runner that writes a JSON report
make test-acceptance             the runner's, the classifier's and the shard runner's own tests, and the brain's
                                 (container corpus, settings, lock file, ot_brain round trip; no firmware)
make identity                    which remixes' images this branch moved, byte for byte
scripts/refhash.sh check         a build change produced bit-identical artifacts and reports
make ci                          the CI jobs that need no firmware; the `gates` jobs also run the units of `make reach RUN=1 KEEP=1` (`reach.py --json`, `--only`), one runner each, every runner fetching the 1.40C
```

## 1. The instruments

| instrument | what it runs | built by | used by |
|---|---|---|---|
| **the build** (`tools/build/build_bus.py`) | assembles every selected DSP module, links every ColdFire unit, places both, writes `out/mainos_bus.bin` and a build report; refuses on a collision, an overrun or oracle drift; round-trips every assembled DSP word through the disassembler | `make setup` | every gate |
| **`dsp_host`** (`tools/harness/dsp_host/`) | the assembled DSP code on the dsp56300 emulator: renders audio, meters instructions per block, polices memory (`-guard`, `-dirty`), both cores in one process with the shared window (`-memB`), instruction interleave fuzz (`-skew`) | `make setup` | render gates, bit-identity gates, the knob census, the dirty-state gate |
| **the port** (`tools/emu/ot_emu`) | the whole machine: the ColdFire firmware booting the built image, a staged CF card with a real project, the sequencer, both DSP cores, MIDI in and out, USB device and a scripted host, the panel link | `make emu-cf` (per worktree, ~1 min) | the DRAM boot, the set gates, USB, every ColdFire module's behaviour gate |
| **Tier-0** (`tools/emu/emu_bringup.py`, Unicorn with the EMAC patch) | boots the firmware to its scheduler handoff and calls its draw and formatter routines directly | `make emu-setup` (the `.venv`) | label gates, CC MAP, CC FEEDBACK, REPITCH's page gate |

Inputs every gate assumes: `out/raw/section_3_MAIN_OS.bin` (`make os && make
recon`, from your own 1.40C), the submodules (`git submodule update
--init`), and for the set gates a real project directory in `OT_PROJECT`
or `~/.octabam_project`. `tools/harness/README.md` is `dsp_host` in depth,
`tools/emu/README.md` the port and Tier-0.

**The hardware lab's MIDI.** The Rytm is clock master over its own USB port
(`ot_midi.py -p "Elektron Analog Rytm MKII" start|stop`); start/stop is
never sent to the OT's own port. A Midihub reverts to its stored preset on
a power or USB blip, so its session pipes are saved (FROM A →
drop-realtime-only → OCTATRACK).

**The one-cable rig.** The unit on USB and nothing else: program change
selects a layout, MIDI START and a host clock play it, the unit's USB audio
is the capture and LOAD METER (`tools/hw/load_meter.py`) the load readout.
`tools/hw/usb_transport_probe.py` shows START and STOP take effect;
`tools/hw/ot_matrix.py` stamps up to 32 layouts of a remix per project and
runs them (`docs/contributing/TOOLING.md`). `verify_usb_midi_clock` checks
under the port that START and STOP over USB drive the sequencer's transport
word as DIN's do. None of the three has run on a unit.

**The verdict vocabulary.** A gate prints `[ok]`/`[PASS]` per check and
exits non-zero on any `[FAIL]`. `[SKIP]` means an instrument, a project
or a toolchain is missing: `make check` still exits 0, `make accept`
refuses the run. `[ -- ]` or `[N/A]` means the gate's subject is not in the
remix (a MODE DEFAULTS gate on a remix without MODE DEFAULTS): passed, not
skipped.

## 2. `make check`: the two halves

`make check REMIX=<name>` is `bus`, `cycles`, then `verify`, and `verify`
is two halves (`Makefile`: `verify-shared`, `verify-remix`). No make target
has a default remix; `make reach` (QUICK) and CI take `octabam` (the golden
master, `reach.DEFAULT_REMIX`): a module it carries is checked on it alone, and
it is the floor for tool, build and unclassified changes. A module it does not
carry is checked on the remixes that do; FULL=1 checks every carrier and the
cover.

**The shared half** (`make check-shared REMIXES="a b c"`) does not depend
on which remix is selected, so a run over several remixes does it once:

Each step runs through `tools/verify/step.py`, which prints one line after the step's output (`step: 14:03:22 +   7.4 s  rc=0  <command>`), so a log of the shared half carries a time per step.

| step | proves |
|---|---|
| `tools/remix/selftest.py` | the ledger refuses every collision it claims to (FX2 id, declared conflict, cave, hook and detour span, poke, table and symbol ref, runtime write, kept bytes, grown table, private Y word, FX2 buffer region, DSP data range, DSP hook site), every shipped remix is clean, the placer fills non-contiguous runs in both payloads |
| `verify_slots` | no dead store in BusVerb's per-instance state block |
| `verify_replaces --static` | a declared replacement names a real stock effect and carries its id (the registry only) |
| `verify_docs` | the README module table and the remix index match the manifests and selections (`make docs`); every remix has a README; every relative Markdown link and anchor, and every `docs/…`, `tools/…`, `modules/…` or `remixes/….md` path written in a tracked text file, resolves (`tools/verify/doclinks.py`); no section sign in a `.md` |
| `verify_desc_defaults` (on demand: `python3 tools/verify/verify_desc_defaults.py [REMIX]`) | the FX2 and FX1 choosers' select lands the effect's descriptor defaults, and the poked bytes when those twelve are poked in RAM after the load: what the store's card-layer defaults rest on (`docs/specs/BRAIN.md` section 5.1); port, project |
| `brain.py check` | no two modules share a store id; every module with a `Store` or a keyed `Param` has a current `brain.lock` and breaks no released key; every remix's `settings` names a selected setting and a value inside its bounds, a module that `requires_brain` has the core, early settings fit the remix's free CS1 run (`docs/specs/BRAIN.md` section 4.3) |
| `verify_remixer` (`Makefile` verify-shared) | the remixer (`make remix`) opens and draws headless under Textual's test pilot for stock and every remix (three panes, cursor in each); `k` moves the cursor up in AVAILABLE and `K` resets to stock. SKIPs without textual |
| `tools/build/label_fmt.py` | the select formatter caves re-derive from their sources (with `m68k-elf-as` on PATH) |
| `verify_knob_clicks` | the knob census: every continuous knob of the fixture remix's DSP modules moved mid-render, the block-rate step in dBFS; a garbage start stays quiet. `make check-shared` runs it for the changed DSP modules only (`MODULES=`) and, with no module named (a build or tool change), `--sample`: two knobs per module and mode and the whole garbage start (19 s against 49 s. `make verify-knobs` is the full census |
| `module_gates.py --shared` | every manifest gate declared `remix_arg=False` by a module in the selection, once for the union; every `once=True` gate, once, on octabam when it is named and carries the module, else on the named remix with the fewest modules that does (a probe remix only when no other carries it) |

**The per-remix half** (`make check-remix REMIX=<name>`), in recipe order:

| step | proves | needs |
|---|---|---|
| `bus`, `cycles` | the image builds; static per-sample cycles of every module and the worst load one core can be asked for, against the measured wall; an insert is priced at four copies, or at its declared `max_per_core` (declared, not enforced by the unit) |  |
| `verify_dirty_state` | each DSP module rendered from a garbage-filled instance block on silence is silent or identical to the zeroed render | `dsp_host` |
| `verify_init_regs` | no module's `init` writes r1/n1/m1 (the dispatcher keeps the effect id there) |  |
| `verify_dsp_forms` | every instruction form of the remix's DSP modules has a site in a stock payload, a row of CHIP.md's instruction-form register, or a module whose `Evidence` is `Level.UNIT` or above; the control form `move a,y:(r3+$1)` is reported; a `bench_only` module's unproven forms are reported, not refused, in a remix under `remixes/test`. Cannot see: a stock listing decodes tables as code, so a form can have a site the chip never ran; a unit run proves the paths that ran, not every instruction of the source. The build's own window code (the demand stub, the reverb guard's trampolines and body, hook stubs: `out/dsp/window_records.json` of the last build, decoded from the placed words) has no module whose evidence could clear it, so its forms with no stock site or row are printed as `[info]` per record and not refused; on `octabam` that is 32 forms in 8 records. Its build must be the remix's | `dsp_asm`, `dsp56kDisassemble` |
| `verify_cf_forms` | every ColdFire instruction form of the remix's runtime units, read from the build's assembler listings (`out/platform/runtime/*.lst`, instruction lines only, each instruction's decoded length checked against the listing's), is reported when no analysed stock code has a site of it (`tools/build/cf_code_runs.tsv`, Ghidra's address runs, decoded from the user's own image) and neither its module's `Evidence` is `Level.UNIT` or above nor a row of `docs/contributing/COLDFIRE_FORMS.md` names it. It refuses nothing of that kind yet: FAILs are the control (`wddatal %a0@` must be reported, `moveq #1,%d0` not), an image other than the one the runs were written from, a unit with no listing or a listing of another build, an instruction objdump decodes at another length. Cannot see: ROM caves, detour stubs and the loader; an instruction a source writes as `.short`; a stock function Ghidra did not reach; a unit run proves the paths that ran; the port may shim a form that has a stock site | `m68k-elf-objdump`, `m68k-elf-as` |
| `tools/build/norep.py` (in every build, `assemble_syms`) | a DSP source with a `rep` is refused; a `do` loop is the form (FAILURE_MODES.md "Crackle on core B"); `tests/test_norep.py` plants one |  |
| `verify_dram_boot` | the image boots under the port; the loader runs once, its `fatal` never, every DRAM window reads back equal to the linked runtime | port |
| `verify_labels`, `verify_mode_names`, `verify_hidden` | the firmware's own formatter code prints each select's words; the MODE formatter renames its neighbours; a hidden engine is placed, dispatched, off the chooser and draws nothing | `.venv` |
| `module_gates.py --stage isolated --remix-only` | the manifest gates declared `remix_arg=True` and not `once` | per gate |
| `verify_menu` | the FX1/FX2 choosers and every cloned descriptor against the chooser logic decompiled from the firmware: row order, formatter vs value count, name-field lengths, link bits |  |
| `verify_replaces --image` | on this image, every stock effect id is stock's or declared by `replaces`, on both menus (until the shared half built all 35 remixes for this: 41 s warm, 402 s on a cold build memo) |  |
| `verify_set` | a real project on the image under the port: the load completes, live ids equal the part's, page-2 lanes reach the DSP record, every track with audio has chain output, CCs over MIDI IN move the right bytes, CC FEEDBACK's wire and cache, the load rewrote no project file, the firmware's log is clean | port, `.venv`, project |
| `verify_usb` | the image enumerates under the port with the descriptors its USB modules declare; the streams run at their cadence; mass storage still answers | port |
| `module_gates.py --stage image` | the manifest gates that read the finished image | per gate |

`make bus` runs again between steps that leave a probe build at
`out/mainos_bus.bin` and at the end, so the shipping image is on disk after
a green run.

## 3. Every gate

### Run by `make check` for every remix

The two tables above.

### Declared by modules (`schema.Gate`), run only for remixes that carry the module

| gate | owners | half | proves | needs |
|---|---|---|---|---|
| `verify_two_core` | REVERB SERVER, DELAY SERVER | shared | the servers on their real cores render bit-identical to the one-core DEV hatch, and under four interleave skews; fixture `remixes/test/bus` | `dsp_host` |
| `verify_one_bus` | REVERB SERVER, DELAY SERVER | shared | both sends on both cores: each host's wet print, WET passthrough sample-exact, the T8 refusal, stored old bytes inert, four skews | `dsp_host` |
| `verify_grains` | DELAY SERVER | per remix | `Remix.grains` changes GRAIN only: the pricer sees it, every other case bit-identical | `dsp_host` |
| `verify_tempo` | DELAY SERVER | per remix | the delay's tempo snap lands on the tempo word the frame builder publishes | `dsp_host` |
| `verify_character`, `verify_spectrum`, `verify_modulation` | the three stations | shared | each station against arithmetic you can predict or a float reference: bypass bit-exact, every mode, bounded resonance, the FX1-only promise | `dsp_host` |
| `verify_miniverb` | MINIVERB | image | eight instances isolated, dirty memory, buffer guards, audio gates | `dsp_host` |
| `verify_brain` | CORE | image | the card store under the port: card-layer defaults land on a chooser select (none, card.work, recovered, damaged, wrong layout, duplicate), a mode record through MODE DEFAULTS, SAVE AS DEFAULT as an engine job (records, kept bytes, card.strd, a fresh card's folder, the second boot), stock's load-time clamp; `generate_brain.py --check` | `.venv`, port, project |
| `verify_euclid` | EUCLID | image | control math, the ColdFire hooks, DSP renders, playback under the port | `.venv`, port, project |
| `verify_tapeecho_cpu` | TAPE ECHO | image | the C reference against the compiled ColdFire port, through the stock delay routine and its DMA protocol | `.venv`, `cc`, port |
| `verify_mode_defaults` | MODE DEFAULTS | per remix | a MODE turn through the panel's editor, and a MODE over CC MAP, lands that mode's view in the live lane (one boot, `--step`) | port, project |
| `verify_scenes_p2` | SCENES P2 | per remix | page-2 scene locks reach the DSP frame through the crossfader (snap for a select, lerp for a knob); a page-2 turn with a scene held writes the pool, not the Part (one load, four forked scenarios, `--scenario`) | port, project |
| `verify_scenes_p2_frame` | SCENES P2 | per remix | the linked frame pass over 2,048 frames of random Parts, scenes, fader positions and scene mutes: every byte of the frame's memory equals the formula's | port |
| `verify_tempo_bus` | TEMPO BUS | image | the TEMPO key opens the bus window, its rows edit the hosts, LEVEL and FUNC + LEVEL set the BPM, the window closes clean (a panel script, `--live-script`, on the image and card `verify_set` stages; `verify_set --stage-only` stages them without running) | port |
| `verify_repitch` | REPITCH | per remix | the hook contracts, the page (Tier-0), and playback pitch and position speed through a live tempo change, seven cases | port, `.venv`, project |
| `verify_granular` | GRANULAR | shared | serialized zero-initialized boot data, linked ColdFire descriptor retention/handlers, stock cursor ABI, every Q16 pitch coefficient and fractional carry, exact unity/fractional mono/stereo 16-/24-bit pool-page interpolation, grain overlap/tail and maximum-position overflow guard; synthetic pool/stock-call stubs, not playback proof | `.venv`, built runtime, stock image |
| `verify_granular_port` | GRANULAR | image | firmware-generated project and synthetic samples through actual FLEX pool, sequencer, both DSPs and MAIN: exact musical pitch, source formats, scan/size/density/scatter, pitch locks/scenes/LFO, retrigger/Stop, ordinary-source/post-FX identity, mixed and multiple tracks, dense two-track load, MAIN clipping/tone-integrity assertions, isolated FX1 versus unchanged FX2, isolated bus sends, bit-identical source under effects, demand-kernel checksum publication and built code words on both cores. Cannot see: chip cycles/cache/DMA deadlines, arbitrary controls or all module combinations; private WAVs/logs/JSON in `out/` | `.venv`, port, built image, stock image; no hardware/card input |
| `verify_cc_map` | CC MAP | shared | the CC cave re-assembles to its pinned bytes; CC 102-111, 14, 15 write page 2 and clamp to the count; every other CC (62-73 among them) reaches stock | `.venv` |
| `verify_ccfeedback` | CC FEEDBACK | shared | the knob-change sweep enters the stock CC emitter once per changed byte, gated as stock gates | `.venv` |
| `verify_kits` | KITS | once, on octabam or else the smallest carrier | staging through the Part slots, LOAD/SAVE KIT and the list ops, kits.work over a save, reboot and power cycle, migration, Octakit import, a rejected bank file | a project (OT_PROJECT), the port |
| `verify_quantizer_ui` | SCALE QUANTIZER | once, on octabam or else the smallest carrier | TRACK → CHROMATIC through the panel, audio and MIDI on MKI and MKII: the keyboard draws and returns with the mode selected; the MIDI path executes the stock stack push the audio detour must keep | port, project (empty fixture if none supplied) |
| `verify_scenes` | MIDI SCENES | once, on octabam or else the smallest carrier | MIDI lock scenarios (hold-to-lock, readout, unlock, XF morph, scene apply and release, Part clear / copy / paste) with MIDI OUT bytes and frames, against stock and, with `--oracle`, against bkkbrls-del's MIDISC2.1 image; `--persist` (final gate, not in `make check`): `scenes.work` / `.strd` over a save, reboot and power cycle with CS1, a refused file under IGNORE / OVERWRITE / BACKUP, a 2.x project read once, Kits carrying the locks. Cannot see: the hardware, the sequencer sites (phase 3) | port, project |
| `verify_usb_in` | USB INPUTS AB, CD, ABCD | image | the host's channels land bit-exact on their RX slots, the others stay the jacks', the recorder ring fills, the jacks return at alt 0 | port, `.venv` |
| `verify_usb_align` | USB LAYOUT TRACKS MAIN CUE | image | MAIN and CUE are in phase with the tracks in the twenty-channel stream (lag 0) | port, `.venv` |
| `verify_cfmeter` | CF METER | per remix | the DSP meter under the port with T8's FX2 = CF METER: frames counted within 8 of the frames run; spin min <= max and > 0; period min <= max and > 0; DBRN 40 lowers the spin minimum with the period maximum unchanged (within 10 %); DBRN 127 raises the period maximum past 1.5 x run 1's. Cannot see: the unit's cycle costs (the port prices each instruction at one step) and the ESAI's real underrun behaviour | `.venv`, port, project |
| `verify_usb_load_meter` | LOAD METER | image | the USB vendor request `0xc0/0x57` returns `lm_stats`, `lm_dsp` and `lm_ot` (20, 48, 256 bytes) equal to the cells at their symbols, seq rising, a 0.5 s window on timer 3, plausible period and busy, sampled slots; wValue 3 STALLs. Cannot see: the unit's timers (the port's timer 0 moves in 1,024-count steps), a project playing | `.venv`, port |
| `verify_remote` | REMOTE | image | the ring's header, request sizes and bounds; a project load, PLAY, STOP and a program change read back through `tools/hw/ot_events.py`'s `wait_for`; the screen count; consecutive record numbers; PEEK and its refused windows; the last 64 frame-interrupt PCs; the card log's `RMT` lines equal to the records after the load and after a SAVE PROJECT; COMMAND ids 1 to 4 (disk mode entered, left and the project reloaded; the REMIX SWITCH list read over PEEK; wrong hash, index and name refused; a listed file staged), the command table free of OS UPGRADE's routines. Cannot see: the unit's timer, a host's USB stack, the frame interrupt's added time, the boot of the staged image (the port does not reset) | `.venv`, port, project |
| `verify_stems` | STEM REC | per remix | static: MAIN MENU's root and PROJECT as the remix's claims leave them (stock, or BRAIN's root), CONTROL stock, the STEMS rows as shipped, the three detours, the DRAM regions above the runtime's stage; under the port on the THRU fixtures: each track's file equals its read-back after the fader at one fixed lag, MAIN minus the sum of the eight stems is 0 to 7, headers and lengths at 16 and 24 bits, masks, a ring wrap and overflow, RING FULL, SAME MINUTE and a refused card write, the writer's stack peak. Cannot see: the unit's card speed (the port's card latency is a model), the hook's cost in microseconds, the chip's order of the level-6 transfer chain against the frame interrupt, how a take plays back | `.venv`, port, project (`STEMS_TEMPLATE`) |
| `verify_stems_menu` | STEM REC | per remix | UP+REC opens STEMS as its own window on an MKII and an MKI, and closes it; MAIN MENU's root and PROJECT stay as they were; the cursor's rules (PEAK skipped, the pane's scroll, LEFT and RIGHT on a pair row); the source, pair and format rows; the last source stays on; STEM REC arms and cancels; a take from the keys holds the files its rows chose; the window redraws itself while recording; and, on the MKII, STEMS pixel for pixel against stock PERSONALIZE drawn by the firmware with STEMS's rows in place, in six states. Cannot see: the unit's key timing, how often the unit's UI task redraws, the MKII's own LCD | `.venv`, port, project (`STEMS_TEMPLATE`) |
| `verify_card_reader` | STEM REC | shared | `emu_card.extract_image`, which reads every STEM REC take back, returns the builder's files byte for byte (empty, one byte, one cluster and one more, many clusters, a long name, nested folders); an empty folder reads as absent; the FAT16 image is pinned by hash; the same files on a FAT32 image, files above cluster 65,535 included, and a too-small FAT32 image refused. Cannot see: how the firmware reads a card | `.venv` |
| `verify_remix_switch` | REMIX SWITCH | per remix | layout (the runtime, its stage and `.bss` below the mailbox, no DRAM region over the image stage, the reserve past it); BRAIN's REMIXES list, the dialog, the deferred load and the reset sequence; the chainload; every refusal (no mailbox, hash, bootstrap version, size, body); the power-on restore, STARTUP MENU's escape, the DSP park; `osw_quiesce` refusing with the frames stopped. Cannot see: the reset itself, SDRAM across it, caches, the DSP after a chainload, the chain's step reaching 7 (the port's never does), a short card read | `.venv`, port |
| `verify_boot_trace` | BOOT TRACE | per remix | a normal MKII boot sends notes 1 and 12 (with REMIX SWITCH), then 9, 2 to 8, the PLL byte 22, never 10 or 11, the uploads' 14 and 15 per core and the final echoes 18 = 3, 3; the run goes on past the port's M6a gate, which note 6 races. Cannot see: the MIDI OUT wire (the notes are read from the calls), the unit's own interrupt timing | port |
| `verify_char_keybus` | CHARACTER | `character-key` | KEY = T1..T8 read from SIDECHAIN_COMPRESSOR's keybus (words planted with `-pokey`; `sctap` does not run under dsp_host): same-core and cross-core slots duck 9.3 dB, unplanted and own-core-window cases hold, KLVL, SELF and KEY 9 bit-identical with SELF. Not the master, `sctap`'s writes or a unit |
| `verify_char_key` | CHARACTER | shared | KEY = T1 on both cores: a host-fed T3 (core 1) and T6 (core 0, also under four skews) duck in a burst; KEY = T1 with the host unfed holds no gain reduction; no host holds none; SELF is bit-identical fed or not; the master at KEY = T1 equals KEY = SELF; the host's own output is unchanged by Characters reading it. Cannot see: the chip's timing, anything the ColdFire does (knobs are poked into r6) | `dsp_host` |
| `verify_character_txtr`, `verify_charkey_txtr` (`modules/character-txtr/`) | CHARACTER TXTR | shared | `verify_character` and `verify_char_key` run on the TXTR module (a `Gate` takes no arguments, so each names the module) | `dsp_host` |
| `verify_fx2_lock` | FX2 LOCK | image | T2, FX2 twice, DOWN, YES leaves the live FX2 ids (`0x80000ec4`) as a run that pressed nothing; with the poke undone in RAM the ids change; the poke is in the image. Without the module the same sequence turns T2's SEND into the stock DELAY | `.venv`, port, project |
| `verify_plocks_p2` | PLOCKS P2 | per remix | under the port: page-2 locks recorded from the panel (record, copy and paste, clear, pattern copy / paste / clear, undo), played on trigs, saved to the card (`p2lkNN.work`, `.strd`) and loaded back, including a power-up load from CS1 (`--cs1-in`, `--no-post`). Cannot see: the dial draw (the LCD is not decoded), the hardware, a slide trig | port, project |
| `verify_testgen` | TESTGEN | shared | SINE against `sin(2 pi n inc / 2^24)` within 4 LSB, frequency within 0.003 Hz, FINE within 1 ppm, THD below −120 dB, LEVL steps of 0.5 dB within 0.01 dB, CHAN; SWEEP, WHITE, PINK, IMPULSE, NEEDLE and DC against `testgen_ref.py`; silent at LEVL 0; an invalid MODE byte is SINE | `dsp_host` |
| `verify_transient` | TRANSIENT | shared | defaults and MIX 0 bit-exact passthrough; a negated input gives the negated output within 4 LSB; the per-sample gain matches the float reference within 0.1 dB across ATCK and SUST extremes and three levels; SUST +63 raises no onset peak and steps under 0.5 dB between samples on a decaying tail; a steady 1 kHz tone moves under 0.25 dB | `dsp_host` |
| `verify_analog_bassdrum` | ANALOG BD | shared | the generated descriptor helpers |  |
| `bd909.py`, `bd808.py` (`tools/harness/`) | ANALOG BD | shared | the 909 engine in `bd909_host` against `dsp909.Voice` (a mismatch is a DSP bug; a mismatch with Drumazon is a model limit); the 808 reference, retrigger, automation and desk stability | `bd909_host` built into `out/bd909` |
| `verify_analog_bd_exact.py`, `verify_analog_bd_levels.py` (`tools/harness/`) | ANALOG BD | shared | the original DSP output and state pinned by hash (all trigger offsets, rapid retriggers, long tails, control extremes, random block-rate automation) with both post-desk output gains verified; the shipped 808/909 defaults compared by fixed-window hit RMS | `dsp_host` |
| `verify_analog_bd_reverbs.py` (`tools/harness/`) | ANALOG BD | image | PLATE and DARK stay bit-identical to stock after SPRING is harvested, on both cores, with fixed and moving controls, at the hardware audio address X:0 | `dsp_host` |
| `verify_analog_bassdrum_cf` | ANALOG BD | image | the built ColdFire control transport and source setup ABI. Instruction counts are diagnostics, not hardware timing | `.venv` |
| `verify_analog_bassdrum_port` | ANALOG BD | image | the real source transport and main output, 808 on T1 and 909 on T5, with no audio sample staged: integration, not 808/909 timbre | port |
| `verify_analog_bassdrum_ui` | ANALOG BD | image | choosing Analog Bassdrum and selecting its engine with actual stock panel events | port |

`verify_repitch_ui` is called by `verify_repitch`; `verify_repitch_reference`
is an offline specification test nothing runs.

### On demand (own `make` target, not in `make check`)

| target | proves |
|---|---|
| `make verify-bus` (`SAVE=1` first), `verify_bus.py --base REF` | a bus-layout change is behaviour-preserving over every layout in its case list: stamp, edit, compare; or, with `--base`, the merge-base's DEV hatch against this tree's, no stamp (`make reach` runs this form for a change to the build, the DSP toolchain, a module of remix `bus` or the gate). Always remix `bus`: a remix with locked servers renders every layout that moves a server dry. Its `--selftest` injects a send-level nudge and a SEND client at position 0 that registers and sends silence; both change every case. (An extra SEND carrying the same tone as the others is invisible by design: the auto-gain divides N identical sends by N.) A change that alters a case's sound on purpose names the case in the script's `VOICED`, with the sha256 of the BusVerb source it changes from: against that base the case has to differ, and every other case still has to match. |
| `make verify-delay CAND=...`, `make verify-roll CAND=...` | an alternate delay or reverb engine is bit-identical to the shipping one |
| `make verify-ident MOD=<insert>`, `make verify-spectrum-ident` (`SAVE=1` first) | a rewritten insert is bit-identical across a knob matrix. `verify_ident.py` renders on the module's own slot (`schema.render_slot`) and adds the other FX slot, payload B (core 1), the unit's 16-sample block, a 2 s run, a ramp of every knob with the select stepping, different L and R inputs and the split call. It also compares the instance block (r7 `$00..$83`) after every block: a word the rewrite stopped writing on purpose is named with `--scratch` (call the script directly for that). A control fails the run when `defaults` and `max` render the same audio, which means the render never reached the module. |
| `verify_cf_ident.py BASE CAND CARD` (`--self BASE CARD` first) | a ColdFire change leaves what a listener and a MIDI device receive as it was, for one scenario: both images on the same staged card, both DSP cores' audio compared channel by channel up to time shifts (the port runs the DSP in step with the ColdFire, so fewer instructions move the transport start by a few samples), the MIDI byte for byte. `--self` is the control: an image against itself must be IDENTICAL. Cannot see: state that never reaches the outputs in the run, a path the scenario does not take, the unit's timing ([CF_SCAN.md](CF_SCAN.md)) |
| `make verify-midi` | the note to PITCH path, through a build override |
| `make verify-two-core`, `make verify-one-bus`, `make verify-knobs`, `make verify-miniverb` | the gates of the tables above, alone |

### The port's own tests

`tools/emu/ot_emu` carries unit tests (`ctest --test-dir out/emu`): `emac`
(both ACCext layouts, the fractional modes, MAC-with-load), `periph`, and
three that read the stock OS (`rtos`, `dsp`, `repitch-stock`/`-patch`).
`make ci-emu` runs the two that need no firmware.

## 4. Module gates: a module carries its own tests

A module declares its gates in its manifest:

```python
gates=(Gate("tools/verify/verify_character.py", remix_arg=False),          # shared half, once
       Gate("tools/verify/verify_grains.py"),                              # per remix, gets the remix name as argv[1]
       Gate("tools/verify/verify_euclid.py", venv=True, stage="image"),    # per remix, after the image is final
)
dear={"DRV": 127, "FOLD": 127, "COMP": 127, "MIX": 127, "WDTH": 127, "SAT": 0},
```

- `remix_arg=False`: the gate builds its own fixture (`registry.fixture`,
  the smallest remix carrying what it needs) and runs once in the shared
  half. `True` (the default): it takes the remix name and runs in the
  per-remix half.
- `stage="isolated"` (default) runs before the menu and set gates;
  `"image"` runs last, on the finished `out/mainos_bus.bin` (and after
  `verify_set` has staged its card).
- `venv=True` runs it under `.venv/bin/python3` when the venv exists.
- `project=True`: the gate prints `[SKIP] ... no project` and exits 0 without `OT_PROJECT`. `reach` gives its unit a project made
  by `tools/hw/ot_fresh.py` (the plan job makes one per remix and the unit downloads it): a per-remix gate is the unit
  `check-remix <remix> (<job>)` (the job's name is the gate's, `image:` in front for the image stage); a `once` gate or an
  isolated `remix_arg=False` one, which runs in the shared half, is `check-shared (<gate>)` with the project made on the remix it
  runs on (the carrier of a `once` gate, the first remix of the line otherwise). `test_reach` refuses a gate that has the SKIP line
  and no flag, except those with a job of `reach.SPLIT_EXTRA_UNITS` (BRAIN, MIDI SCENES). `KNOWN_RED` in `test_reach` lists
  any gate that fails with a generated project and is left unflagged until fixed; it is empty. A job that fails in one remix's project unit and passes in others is left out
  of the project there (`reach.PROJECT_GATE_SKIP`, empty) and runs without one. `set` runs with the project on the remixes of `reach.PROJECT_SET`
  (`octabam`). A job that exited 0 with `[SKIP]` lines reads `ok, N SKIP` in `check_shards`'s table.
- `once=True` (with `remix_arg=True`, isolated): the gate checks the
  module's own code, the same in every carrier, so it runs once per run
  in the shared half, not once per carrying remix: on octabam when it is
  named and carries the module, else on the named remix with the fewest
  modules that does. A probe remix
  (`family="probes"`) is the carrier only when no other named remix carries
  the module (`cfmeter` leaves the set unmounted under the port). `make check REMIX=x`
  on its own still runs it on x. For a ColdFire module's port scenarios
  (KITS: 29 scenarios, 371 s emulated, two carriers).
- A missing script is `[FAIL]`. The same script may not be listed twice.
- `dear` is every knob at its dearest setting by name; the stress fixture
  and the pressure render read it, and `make accept` is blocked by name for
  a DSP module without it.

### Mutable data during boot

A DRAM `Linked` unit may declare `boot_mutable=(("state_symbol", byte_count),)`
for zero-initialized data that legitimately changes before the boot verifier's
RTOS handoff. Declare this in the owning module, alongside a gate that checks
its expected values. The declaration changes verification only, not firmware
layout or startup behavior.

`verify_dram_boot` resolves symbols from the owning object and link map. It
rejects missing/ambiguous owners or symbols, ranges outside their owning section
or runtime payload, overlapping ranges and nonzero initial contents. A zero run
alone does not prove that memory is data: the module declares that contract and
must test it. Changes within declared ranges are counted separately; the
existing 64-byte allowance for other startup writes remains unchanged. This
shared check verifies payload placement, not the correctness of mutable values.

## 5. Writing a gate

1. **Say what it proves and what it cannot see** in the docstring's first
   paragraph and a closing "What it cannot see" line. The catalogue above
   is built from those.
2. **Print a verdict per check** (`[ok]`/`[FAIL]`), a summary line, and
   exit non-zero on any failure. `[SKIP]` only for a missing instrument,
   project or toolchain, naming what to install; `[ -- ]` when the subject
   is absent from the remix. `tools/verify/gatekit.py` writes these lines
   (`Gate.check`, `skip`, `na`, `exit_code`) and reads a symbol from the
   runtime map (`runtime_symbol`).
3. **Pin arithmetic you can predict.** A render gate compares against a
   number derived from the algorithm or a float reference, never against
   "it sounds right". Prove the gate can fail: a positive control that
   makes the forbidden write, or an input that must change the output.
4. **Build into your own scratch** (`tempfile.mkdtemp` or `out/<gate>/`),
   never fixed `/tmp` names: two builds on one machine read each other's
   files ([TRAPS.md](TRAPS.md#trap-tmp-race)).
5. **Under the port, load as few times as you can.** An Octakit project
   load is ~32 s emulated, about a minute of wall time. Three port features
   exist so a gate pays for one:

| need | option | example |
|---|---|---|
| several calls, pokes and memory dumps on one load | `--step FRAME:call\ | poke\ | dump:SPEC`, repeatable; `-` = after the load before the transport, `N` = frame N after the transport start | `verify_mode_defaults`: two editor calls, their lane dumps and a MIDI case on one load |
| a panel sequence (keys, encoders, the level pot) | `--live-script FILE`: lines of `<emulated ms> key\ | enc\ | pot\ | midi\ | audio start\ | quit ...`, transport stopped, applied at emulated times | `verify_tempo_bus`: 65 panel lines, 7.1 s emulated, no wall-clock sleeps, the same on a loaded machine |
| several runs that each need the machine exactly as it was after the load | `--scenario "LOG ARGS..."`, repeatable, `--scenario-jobs N` (default 3): the port loads once and forks one child per scenario; each child writes its stdout to LOG and takes ARGS as its post-load options (`--sequencer`, `--frames`, `--step`, `--poke`, `--call`, `--midi`, `--mem-dump`, `--live-script`, ...) | `verify_scenes_p2`: three frame runs and the editor pass from one load |

   Boot-time options (`--dsp`, `--audio-in`, `--audio-out`'s capture, the
   image, the card) belong in the shared part of a `--scenario` command,
   not inside a scenario. `--block-dump` is opened at boot: the scenario
   that names the same path keeps writing it, every other child closes its
   copy. A scenario inherits the DSP cores: a panel-only run forked from a
   `--dsp` load emulates both cores throughout, which cost more than a
   separate load for `verify_tempo_bus`, and detaching the cores after the fork stalls the frame engine. The fork is the snapshot: after `fork()` the port
   copies the DSP cores' shared memory into private objects
   (`unshareRanges` in `tools/emu/ot_emu/main.cpp`; the vendored DSP memory
   is a `shm` object mapped several times, which forked children would
   otherwise share), so each child starts from the identical loaded state
   and none sees another's writes.
6. **Declare it** in the owning module's manifest (`Gate(...)`), or, for a
   gate every remix needs, in the Makefile's `verify-shared` or
   `verify-remix` recipe. `make reach` and `check_shards --by-gate` read
   both; `test_check_shards` refuses a recipe script the shard runner does
   not cover.

## 6. `make reach`: which gates a change reaches

**QUICK skips three `verify_kits` scenarios.** `make reach RUN=1` without `FULL=1` sets `OCTABAM_QUICK=1`; `verify_kits` (also `--quick`) then skips `unattended` (60 s emulated of BCR2000 CCs on a 120 BPM clock), `presses` (250 track presses) and `strand` (the rejected bank file, with the DSP) and prints `FULL only (skipped by --quick): unattended, presses, strand` at the start and the end of its output. `make reach FULL=1`, a direct `python3 tools/verify/verify_kits.py REMIX` and `make check` run them. A green QUICK run is not a pass of those three.

**The test remixes are left out**: no remix under
`remixes/test/` is picked by `make reach` in either tier, as a carrier, the
floor, the cover or identity. A change to a module that only test remixes
carry (CF METER, EUCLID, MINIVERB, TAPE ECHO, most USB variants)
reaches that module's own gates on its test remixes (`check-shared` for the
module, `check-remix` with the module's gates), not the selftest alone: before
 it reached the selftest and a green run read as a checked
module. Other changes to a test remix, and the cover and identity,
still leave the test remixes out; `TESTS=1` brings them back.

**Two tiers.** The default is QUICK, for working without losing the
machine: a module change checks the remixes users flash that carry it
(`remixes/`), or the smallest test remix when only test remixes do; the
floor for tool and build changes is the one cover remix carrying the most
modules; a build change runs refhash but not `make identity`; no
`make accept`; a shard per gate slot no other session holds (at least
two; a fixed two); every command at nice 10 (the performance cores,
below the desktop; measured on the M3: a CPU task 2.8 s at nice 0 and at
nice 10, 19.9 s under background QoS, `taskpolicy -b`). `FULL=1` is everything below at
full speed. What QUICK gives up: the pressure stages (the dearest layouts
priced and rendered, which catch a module that overruns beside others),
identity's image comparison, and the test remixes and other cover remixes
a change also reaches. `FULL=1` is a manual choice, never required: use it
when you want those, before a flash for instance.

`tools/verify/reach.py` reads the branch's diff against `origin/main`
(`BASE=` for another base) and prints the gates in run order. `RUN=1` runs
them, `KEEP=1` runs every one and prints a table instead of stopping at
the first failure, `JOBS=n` runs the per-remix work over n worktrees.
`REACHARGS=--json` (`reach.py --json`) prints the plan as one JSON object on
stdout (base, merge-base, tier, jobs, remixes, and per gate its kind,
command and the paths that put it there; the report goes to stderr) and
runs nothing. It
refuses a tree that is not rebased onto the base, and before running it
rebuilds `out/emu/ot_emu` when a source under `tools/emu/ot_emu` is newer
than the binary.

| changed | reaches |
|---|---|
| `modules/<name>/` | the shared half scoped to the module (`MODULES=<key>`: its own shared module gates and its knob census, plus the registry steps), the per-remix half and `make accept` for every remix that carries the module |
| `modules/<name>/README.md`, or a manifest edit to display fields only (`doc`, `evidence`, `author`, `author_url`, `category`, docstrings) | `verify_docs` |
| `remixes/<name>/remix.py` (or `remixes/test/...`) | `make check` and `make accept` for that remix; an edit to `doc`, `evidence` or a docstring only, or a README alone, reaches `verify_docs`; a removed remix the selftest and `verify_docs`; in QUICK, a user remix other than `octabam` whose change only adds or removes modules, that remix's floor and those modules' gates (`MODULES=`): `octabam` carries the test load, and the others are checked where they differ |
| the build (`build_bus.py`, `cycle_count.py`, `dsp/`) or anything it imports | `scripts/refhash.sh check`, `make identity`, `make test-acceptance`, `make check-shared` for the cover |
| `tools/remix/selftest.py` | the registry selftest once, included in any shared check already selected |
| another gate of the shared half | `make check-shared` for the cover |
| a gate of the per-remix half | `make check-remix` for the cover |
| a manifest gate, or a helper under `tools/verify/` that only gates use | that gate's own jobs alone, on its owners' remixes: `remix_arg=False` or `once=True` in the shared half (`SHARED_PART=modules MODULE_GATES_ONLY=<script>`), otherwise the per-remix gate jobs that run it (`check_shards --gates <script>`), without the remix's floor or the rest of the shared half. A module's own gate script that imports the file joins it. A gate carried only by test remixes runs on a test remix that installs it. |
| a manifest gate that something else depends on (a recipe script, the runner, a file outside `tools/verify/` such as `ot_fresh.py`, or a module file other than a gate) | `remix_arg=False` or `once=True`: the shared half scoped to its owners; otherwise the per-remix half of its owners' remixes |
| the acceptance runner, the stress generator, `pressure.py` | `make test-acceptance`, the cover, `make accept` on the cover |
| `tools/harness/dsp_host/`, `tools/patches/`, `scripts/setup.sh`, `scripts/vendor.sh` | `make ci-dsp`, then the cover (rebuild the toolchain first) |
| `tools/emu/ot_emu/` | `make ci-emu`, `make emu-cf`, the cover's per-remix half |
| `Makefile` | by target: the check graph reaches identity, the cover and `make ci`; the runner targets `test-acceptance`; others nothing |
| `*.md`, `docs/` | `verify_docs` |
| `.github/` | `make ci` |
| a file no gate depends on | nothing, and the listing says so |

Files under `tools/` are placed by dependency: the Python imports and the
`tools/x/y.py` paths the code runs or reads form a graph; a path in a
comment, docstring or message is not an edge.

**The cover** is the fewest remixes that between them carry every module,
computed from the registry each run (9 of 35: bottleservice,
cfmeter, euclid, miniverb, mods, tapeecho, usb-io-main-ab,
usb-io-main-cue-abcd, usb-io-tracks-ab). `REACHARGS=--all` makes the floor
every remix.

**Identity** (`make identity`, `tools/verify/image_identity.py`) builds
every remix from the merge-base (a kept worktree under `out/identity/base`)
and from this tree with the shipping flags and compares image and report
byte for byte. With `RUN=1`, the remixes whose bytes moved are planned into
the same accept line and the same shards as the rest.

With `STRESS_SOURCE=<a local project>` the accept lines run and replace the
check lines for the same remixes. Without it, accept is listed as blocked
and the check lines stay.

**Scoped shared half**. `make check-shared MODULES="A,B"`
runs the selftest, slots, replaces, docs, the remixer and `label_fmt` as
always (about 45 s together, measured under load 10-36), and the knob
census and the shared module gates for those modules only: the census
says "not reached" when none of them is a DSP module of its fixture. The
whole shared half for bottleservice runs nine module gates (twocore,
onebus, spectrum, character, charkey, modulation, ccmap, ccfeedback,
kits) and the 90 s census; a KITS change needs one of them. Two scoped
lines merge into one with the union of their modules; an unscoped line
stands for every module of its own remixes.

**Scoped per-remix half**. `make check-remix REMIX=r
MODULES="A,B"` (and `check_shards.py --modules`) runs the remix's floor
as always (the build, cycles, dirty-state, init-regs, dram-boot, labels,
mode-names, hidden, menu, the set and USB) and the module gates of every
module the keys reach (`module_gates.reached`): the keys and, transitively,
every selected module coupled to one of them by `requires`, `conflicts`
or an override in either direction, a formatter registered in its
descriptor, the bus, a fixed write span both claim, or a DRAM unit linking
a global the other defines. On bottleservice a RIG HOSTS change runs no
module gate, a KITS change runs SCENES P2's and PLOCKS P2's. What it cannot
see: two modules coupled through a stock routine both call (TEMPO BUS and
MODE DEFAULTS share the page writer `0x40054cd8`), or through state one
reads and the other writes at run time; the floor's set gate boots the
whole image under the port for every carrying remix.
Each remix keeps its own scope: `reach` writes one `check_shards` line per scope,
so a remix checked whole does not widen the others.

In QUICK, `octabam`'s check stands for the couplings it carries. On another
user remix a scoped line follows a coupling only when `octabam` lacks one of the
two modules, or has it in another variant; `reach` writes the result as
`MODULES="=A,=B"`, where `=KEY` is that module's own gates and nothing it is
coupled to. WAVE CF added to octabam-verbs runs the floor and WAVE CF's gates
there. What this cannot see: a fault that needs two modules `octabam` also
carries together with that remix's own layout; the floor builds the layout and
the set gate boots it. `FULL=1` follows every coupling.

**One remix splits too.** With `JOBS` above 1 (QUICK's default is 2), a
change that reaches one remix runs its shared half and then its per-remix
half through `check_shards.py` split by gate, instead of a serial
`make check` in this tree.

**Cached passes** (`tools/verify/gate_cache.py`). Planning and execution
use the same `BUILD` override or the Makefile default. Each key covers
the built image, the job and its arguments, its scripts and their dependencies,
the Makefile, the port sources, the DSP tools, the Python interpreter, the
project, `BUILD` and `OT_BANK`.

Most keys also cover the remix and its selected modules, every module
manifest and the data files in `tools/remix/`. The WAVE CF and OCTA303
panel checks use the linked symbols, machine row inputs, selected module
keys, gate definition and fixture helpers instead. A local image, emulator
or symbol override disables reuse for those checks.

A hit replays the recorded skips and identifies the original commit.
Passes live in `<git common dir>/octabam-gate-cache/` across worktrees.
`CACHE=0` (`--no-cache`) runs every job. The
key cannot see a file a gate reads through a path built at run time, or
anything outside the repository other than the toolchain and the project.
`make accept` is not cached. Of the shared half, `module_gates --shared`
caches the gates that take no remix (`gate_cache.shared_key`): the key has no
image or remix and covers the gate's script closure, the files of `dsp/`,
`tools/build/`, `tools/remix/` and `tools/harness/` (of their Python, only what
the build reaches from `reach.BUILD_ROOTS`: a tool or gate there, such as
`selftest.py`, is in the key only through a gate's own closure; a
one-line `selftest.py` edit on main moved every shared gate's key), the directories of the gate's module and of
every module `reached()` from it (their manifests with them), the stock OS slice, the
port, the toolchain, the project, `BUILD` and `OT_BANK`. Each gate prints
`gate: <s> s` when it runs. The `rest` steps of `check-shared`, the
once-per-run gates and `refhash` itself are not cached; in CI `refhash`'s
baseline (`refhash_store.py`, the 24 builds of the merge-base) is restored
from the actions cache by `refhash_store.py key`.

**CI units** (`reach.entries`). Each unit of the CI matrix is a runner with its own setup. A remix's per-remix half is one
unit per gate job, `check-remix <remix> (<job>)`, which runs `check_shards --only-jobs <job> <remix>`; the job names are
`check_shards.job_names` (the `verify-remix` recipe's scripts, `cycles`, every module gate, `set`, `usb`, and the jobs of
`reach.SPLIT_EXTRA_UNITS`). A gate with sections is one job per section (`reach.SPLIT_GATE_SECTIONS`: `scales:mki` and
`scales:mkii`, `verify_scales.py --section`, one model's port runs each; run 43734790095: `scales` alone was
3630 s on octabam, 4430 s on octabam-verbs and 2687 s on octabam-bus, each unit's whole wall time; `dlload:core`, `:guard`,
`:pick`, `:pick-move`, `:pick-stuck` and `:runs`, `verify_dlload.py --section`, at most three chooser scenarios to a
pick section so each is one wave of the port's forked runs; `image:load-meter:open`, `:wrap`, `:calibrate` and `:usb`,
`verify_load_meter.py --section`, which an image-stage job passes through `module_gates.py --section`). Whole,
`dlload` took about 30 minutes and `image:load-meter` about 38, and one of them set the wall time of every run that
reached octabam. A section that needs a project (`Gate.project`) is a project unit itself. A name that is no gate job is
refused, so the units always cover every gate job once. The shared half is `check-shared` (`SHARED_PART=rest`) and one
unit per shared module gate, `check-shared (<gate>)` (`SHARED_PART=modules MODULE_GATES_ONLY=<script>`; two modules'
`verify.py` are `<module dir>/verify`). The CI plan (`--lookup`) keeps every gate job a unit of its own until it has
packed them by time (below). Without the store, past `reach.MATRIX_LIMIT` (250; a GitHub matrix holds 256) a remix's gate
jobs share units in list order, as few to a unit as fits: `check-remix <remix> (<job> +<n>)`.

The plan job lists the matrix longest first (`reach.longest_first`), by the seconds the gate store recorded for each
unit's jobs, with an unrecorded unit first: GitHub starts a matrix's jobs about in list order, and a wide plan is past
the account's 40 concurrent runners, so a slow unit at the end of the list started late and set the run's wall time.

Before that it packs the small units (`reach.pack_small`): units whose recorded gate time is under `PACK_SMALL_S` (4
minutes) share a unit, up to `PACK_TARGET_S` (10 minutes) of recorded time and `PACK_MAX` (8) units, when they differ only
in their job list and have the same project flag. A pack is `check-remix <remix> (pack: <first> +<n>)`, one
`check_shards --only-jobs a,b,...` line whose shards run the jobs side by side, or `check-shared (pack: <first> +<n>)`,
one `MODULE_GATES_ONLY=a,b,...`. Each unit costs a runner about 1.5 minutes of setup and an image build before its gate
starts, so a unit of a few seconds' gate work cost minutes and a place among the 40. A unit's own job plans again
without the store, so the matrix carries a pack's members (`pack`, `REACH_PACK`) and `reach --only` rebuilds the pack
from them.

Then it packs further by time (`reach.fit_runners`): it merges the two shortest units that can share a runner, again and
again, while the pair's recorded time stays within the plan's longest unit (or `PACK_TARGET_S`), and past that only while
the plan holds more than `MATRIX_LIMIT` units. A pack no longer than the plan's longest unit leaves the run's wall time
where it was, and every unit it saves is a runner's setup and a place among the 40. Pairing by list order instead put two
long jobs on one runner and made the runs' longest units (26 to 29 minutes, where the longest single job is about 22).

An unrecorded unit is never packed. A gate whose own script the change edits counts as unrecorded
(`reach.stale_times`): its past times say nothing of what it runs now, so it is neither packed nor ordered by them.
A job's record counts the shared gates `module_gates` skipped on their own pass (`check_shards.inner_cached_seconds`):
a shared gate is keyed on its modules, not the image, so an image job that skipped it this time runs it in full when
those modules change, and its record is that longer time.

Each PR run uses the base SHA from the pull request event for classification,
planning, refhash and execution. Before merging, compare that base with
current main and apply the branch update rules in `AGENTS.md`.

The plan job builds each reached remix's image and leaves out of the matrix every unit whose gate jobs all have a pass recorded
for the same image and inputs (`reach.py --json --lookup`; the key is `gate_cache.key`, the one the unit computes). The
omitted units are in the plan's `cached` and on its summary page. A `once` shared gate has no key (`module_gates` caches only
`remix_arg=False` gates), so its unit always runs. The passes are one actions-cache entry (`gate-store-@<run id>`): each
unit uploads the passes it recorded as an artifact and `gates-result` merges them into the entry; a pass unused for 14 days is
dropped (a cache hit refreshes the file's mtime).

An actions cache is read only by the ref that saved it and by the refs that branch from it, so a pull request's passes
never reach main's store that way. A push to main also copies in the passes of the pull requests it merged
(`tools/verify/pr_passes.py`): the `passes-*` artifacts of each one's CI runs, kept 7 days. Only pull requests whose head
branch is in this repository are read, because a fork's run executes the fork's workflow. A pull request merged on the base
its CI ran against builds the same images on main, so main's run finds every gate passed and runs none of them. When main
moved under it, a gate whose inputs moved has a new key and runs: that run is the check of a pull request merged without
updating its branch (`CONTRIBUTING.md`, "Before you open a PR").

The build's memo, `out/cache/` (`tools/remix/pack.py`), is carried the same way: the plan job restores the newest
`build-memo-@<run id>` entry before it builds and saves its own after, and every unit restores this run's entry before it
builds its remix. An entry is keyed by the sha256 of its whole input, so a stale one is never hit; cold, the packer is most
of an octabam build (about 150 s cold, 20 s warm). An entry no plan has read for 14 days is dropped.

The submodules and the vendored pins (`scripts/vendor.sh`) come from one git mirror, `.git/octabam-pins`
(`scripts/git_pins.py`, `.github/actions/submodules`): a bare repository per upstream holding each pinned commit at
depth 1. Its actions-cache key is the pin set, every upstream URL and commit, so a changed pin or URL is a new key. On a
miss the newest older mirror is restored and only the pins it lacks are fetched, one `git fetch` per upstream, each
attempt under 90 s and retried up to five times with backoff. `classify` fills and saves the mirror, so the run's other
jobs restore it and fetch nothing. Each job checks its submodules out from the mirror over `file://` into its own
`.git/modules/<name>`, with the upstream as origin, and `git_pins.py` checks each against its gitlink. A PR's cache entry
is visible to that PR's runs only, so no PR writes a mirror main restores. `git_pins.py` refuses a pinned tree holding a
`.syx` file, an Elektron SysEx message, an OS container or a stock image `scripts/fetch-os.sh` pins, so no firmware can
reach the cache.

The units that read `OT_PROJECT` get a project: `tools/hw/ot_fresh.py` boots the port and creates one with the panel script
(100 s locally, 255 s in CI) in the plan job, once per remix with such a unit, and keeps it in
`<git common dir>/octabam-fresh-cache/<sha256 of image, port sources, script>` (CI: an actions-cache entry, `fresh-@<run id>`),
so a rerun for the same inputs is the image build alone (41 s locally). The plan builds the remixes' images at once
(`tools/verify/plan_images.py`: the first in its own tree, each other in a worktree of its own, sharing the build memo)
and boots a copy of each as soon as it is built (`--image <copy> --name <remix>`). The units download it as the artifact
`fresh-projects`. The `image:` jobs without `Gate.project` have none: with a project `verify_brain` failed and the one `image` job ran
2869 s on cxosc-core.
Each image-stage module gate is a job of its own, `image:<script>` (until 
one `image` job ran them in turn: 2723 s of a 3031 s unit); a gate whose script names
`verify_set` stages its card first. `brain`, `brain-stores`, `brain-templates`, `brain-panes` and
`brain-screens` (`reach.SPLIT_EXTRA_UNITS`) are gate jobs of `octabam` only, each its own
`check-remix octabam (brain...)` unit with a generated project; they are cached like the others. Each is `verify_brain.py octabam --section <group>`:
`cards` is the eight card cases and the .data checks, `stores` is the stock clamps, the saves, the
project load, the menu, the settings and the USB pair rule; `templates` is SAVE and LOAD TEMPLATE, the AMP, LFO and
SRC targets; `panes` is the BRAIN > TEMPLATES screens, the PART templates and the PART default;
`screens` is the knob names, the project settings, the live screens, the debug log and MODE
DEFAULTS. No `--section` runs all five (about 830 s on an M-series Mac). Measured in CI (runs 41730853350
and 41744406390), cold, three jobs to a 4-vCPU runner: `image:buffer-saver`
1426-1646 s, `image:rec-threshold` 840-1002 s (its per-run timeout is 3600 s),
`image:usb-load-meter` 242-469 s, `usb` 257-336 s, every other `image:` job 12-233 s;
`check-remix octabam` 1646-1737 s wall. `module_gates --shared`: `test_morph` 373-578 s,
`test_octa303` 266-416 s, `verify_quantizer_ui` 123-155 s, `modules/memory/gate.py` 54-65 s,
every other gate 22 s or less.
`check-shared` runs as two units: `make check-shared SHARED_PART=modules`
(`module_gates --shared`) and `SHARED_PART=rest` (every other step of
`verify-shared`); a bare `make verify-shared` runs both, in that order. A
part's gate durations are recorded per job; the remix's total is not (it
would be the part's). A shard's submodules are cloned from the copy of the tree
that makes it (`check_shards.local_submodule_update`): 3 s, against 41 s from
GitHub.

**Virtual card retention (enabled by default).** `make check`,
`make check-remix`, `make verify-shared`, `make verify-remix`, the split
`check_shards` jobs and `make accept` remove generated `out/**/*.img` cards
when their owning gate passes. A passing module gate removes only cards it
created; cards already staged by `verify_set` remain available to later image
gates. The complete check removes cards it created or changed after all
dependent gates finish. Failed or interrupted gates retain their cards for
diagnosis; cards already removed by earlier passing gates stay removed.

Use `KEEP_CARDS=1 make check REMIX=<name>` to keep successful-run cards too.
Cleanup only considers ignored, single-link regular files in the current
worktree's `out/`, never `.keep-cards` trees, symlinks or nested Git worktrees.
Untouched cards left by earlier runs are not swept. Scripts run directly are
not automatically wrapped: for a sequence with shared intermediate cards,
wrap the **whole sequence** with
`python3 tools/verify/card_retention.py run -- sh -c 'command1 && command2'`.

`lsof` is required unless `KEEP_CARDS=1`: `make setup-linux` installs it;
macOS provides it in `/usr/sbin` and `make setup-mac` checks it. A missing
dependency or another gate run owning the same worktree stops execution.
Nested runners inherit ownership; independent parallel runs need separate
worktrees. Shard ownership includes setup and lasts through the last job.
Direct scripts and manual builds must not write to a worktree with running
gates. Serial Make targets force one job internally; use the shard runner
for parallel checks.

An unsafe cleanup (open card, changed manifest, or failed inspection) makes
the runner fail and prints `[FAIL] card retention`. Acceptance reports keep
`gate_status` and `exit_code` alongside the cleanup outcome. Successful
removals print a count/size and append filenames and bytes to
`out/card-retention.jsonl`; `out/card-retention.json` holds the last removal.

**Gate slots** ( `tools/verify/slots.py`). Each `check_shards`
job and each command `reach` runs in its own tree holds one of the
machine's slots (`OCTABAM_SLOTS`, default 3) while it runs; the rest wait
and print who holds the slots. `python3 tools/verify/slots.py` lists the
holders. The same gate measured 35.7 s to 395 s across runs that shared
the machine (`verify_set` on bottleservice, `times.json` of eight
worktrees, 29 Sep-; the Rosetta port accounts for up to 1.75x
of that before 6 Oct). A `make check` run by hand takes no slot.

**Every failure is recorded.** `module_gates.py` (each module gate),
`check_shards.py` (each failed remix half or gate job) and `reach.py`
(each failed step) append one JSON line to
`<git common dir>/octabam-gate-failures.jsonl`: the time, the commit (and
whether the tree had uncommitted changes), the worktree, the gate, the
remix and the first `[FAIL]` line. `python3 tools/verify/gate_ledger.py`
counts them per gate (`--all` lists every record). The gate cache keeps
only passes, so nothing said which gates ever caught
anything. A failed module gate inside a remix half appears twice, once
under its script and once under `check-remix` or its `job:` name.

## 7. Parallel runs: shards

`tools/verify/check_shards.py` (`make check-remixes REMIXES="a b" JOBS=4`,
and what `make reach` uses) runs each remix's per-remix half in its
own worktree under `out/shards/<i>`: a detached checkout of HEAD with this
tree's uncommitted diff applied, `vendor/` and `.venv/` symlinked, the
stock slice copied in, submodules initialised, its own port built. Shards
are kept between runs and refreshed in place (seconds; `--fresh`
recreates, `--rm` removes). Remixes are handed out from one queue. Logs:
`out/check_shards/<remix>.log`.

**The long pole is split.** A remix whose half would set the wall time
runs as its gate jobs in the same queue as the other remixes' whole
halves, and the queue runs longest first (local runs; CI runs one gate job a runner). check_shards records every job's
duration in `<git common dir>/octabam-gate-times.json` after each run,
one record for every worktree (`out/check_shards/times.json`, so a fresh worktree's first run split nothing); `--split auto`
(the default) splits a remix run alone, and a remix whose last time
exceeds both 300 s and the run's total over the shard count. A split
remix's gate jobs leave out the `once=True` module gates, as `make
check-remix` does: the shared half runs them (until a split
bottleservice ran `verify_kits` twice, 625-1,172 s each). `--split none` or `--split a,b` overrides. Measured on the cover
with three shards: 681 s whole, 574 s split, for 1,621 s of
work (the floor for three shards is 540 s). The image-stage module gates
then became their own job (`verify_set.py --stage-only` stages the image and
card without running; TEMPO BUS reads its host ids from its own run): 530 s
for 1,585 s of work, at the three-shard floor of 528 s.

`make check-remix-gates REMIX=<name>` (`--by-gate`) splits one remix's
half into one job per gate over the shards and prints each gate's time:
the instrument for finding the expensive gate.

**Cores.** The development Mac has four performance cores. Four port
boots at once contend and run slower than three;
`JOBS=3` is the better default when another run shares the machine.

## 8. `make accept`: the strict runner

`make accept` (`tools/verify/acceptance.py`) runs the same gates as `make
check` and refuses missing evidence, writing a versioned JSON report
(`out/acceptance/<timestamp>/`, schema `tools/verify/acceptance.schema.json`,
validated by `make test-acceptance`).

`make check REMIX=<name>` is the development floor. It can skip checks
when local prerequisites are absent. `make accept` is the stricter
evidence-producing workflow: a nonzero command, failure marker, timeout,
missing prerequisite, or applicable `[SKIP]` prevents acceptance.
A verifier's explicit `[N/A]` means the tested behavior is absent, not
that its tools or fixture are missing.

### Run locally

Use your own stock 1.40C, initialized submodules, the documented assembler
toolchain, DSP host, emulator venv and a worktree-local `make emu-cf`
build. Nothing flashes hardware. Any remix:

```sh
make accept REMIX=<name> STRESS_SOURCE="/path/to/local/project"
# Several remixes in one run: the remix-independent half of make check once
make accept REMIXES="<name> <name> ..." STRESS_SOURCE="/path/to/local/project"
# Or supply a project you prepared for this remix:
make accept REMIX=<name> OT_PROJECT="/path/to/local/project"
# Optional fresh destination and per-command timeout:
make accept REMIX=<name> OT_PROJECT="/path/to/local/project" \
  ACCEPTARGS='--out out/acceptance/review-1 --timeout 3600'
```

`STRESS_SOURCE` names a locally saved project whose `.work`/`.strd`
files seed the fixture; `tools/harness/stress_project.py` derives the
placement from the remix's selection and writes eight FLEX tracks, three
LFOs per track, dense parameter locks and four Parts/patterns
([tools/harness/README.md](../../tools/harness/README.md), stress_project.py). FX2 slot 0
on T2 and on every server's track carries no lock or LFO: `verify_set`
sends CC 40 there and reads the value back. The generated fixture is the
pressure fixture: a remix with no DSP module of ours has nothing to
place, and one whose profile is blocked (below) has a module with no
`dear` to place it at, so either takes the source project as-is (the
report says so). Only the generator is
distributed; project bytes stay local. The sample path is
project-relative, so `verify_set` can find and stage the generated audio.

Acceptance runs these stages, serially:

1. `preflight`, per remix: prerequisites and the pressure profile (below).
2. `fixture`, per remix: generate or fingerprint the project fixture.
3. `check_shared`, ONCE for every remix past stage 2: `make check-shared`,
   the remix-independent half of `make check` (the ledger selftest, the
   knob census, the isolated module gates that build their own image);
   its one result is every report's `check_shared` gate and its log sits
   above the reports.
4. `check_remix`, per remix: `make check-remix` with the exact remix, build
   and project (its build, cycles, dirty state, init regs, DRAM boot,
   labels, its own module gates, menu, the set under the port, USB);
   refuse missing evidence even when a verifier returns zero.
5. `cycles`: save the restored shipping image's fingerprint and price the
   selected remix. Reject a static estimate above its declared DSP wall.
6. `pressure_price`: price the selection's layouts; reject any layout
   over the wall.
7. `pressure_render`: render the six dearest and four seeded random
   layouts per core using deterministic input on all eight tracks, dirty
   memory and write guards, `--jobs` layouts side by side (the cores, at
   most 8; the meter is an instruction count, so a loaded machine changes
   no result). Record the per-layout flags and instruction meters.

A failed stage stops that remix's dependent stages, which stay `not_run`
in its report; a failed or skipped `check_shared` stops every remix. Use
a fresh output directory for each run; old output is never accepted as
new evidence. Existing checks and pressure tools still use their
worktree's `out/`, so run one acceptance job per worktree.

### Coverage is explicit

The pressure stages (5, 6) and the fixture's knob values read each
module's dearest settings from its manifest (`schema.Module.dear`: the
mode the pricer calls the worst loop, work-gating knobs at maximum,
checked against the module's own knobs when the manifest loads). The
profile is **ready** when every DSP module in the selection declares
one, **blocked** with the missing modules' names otherwise (the check,
cycles and project stages still run and their evidence is in the report;
the two pressure stages are recorded `blocked` by name), and
**not applicable** for a selection with no DSP module (the image, oracle
and project gates still apply). A module is never rendered at default
settings and called covered; a module PR that wants the pressure stages
adds `dear` beside its gates.

Declared: SEND, DELAY SERVER, REVERB SERVER, CHARACTER,
SPECTRUM, MODULATION. Blocked until their authors declare one: MINIVERB,
TAPE ECHO, EUCLID, CF METER.

A generated project's automated playback checks A01 through the existing
`verify_set`. A02-A04 exist for further testing; this workflow does not
claim automated pattern/Part transitions, long soaks, or recording/storage
stress. Operator-supplied projects are fingerprinted but their workload
coverage is the operator's responsibility.

A result below the static DSP wall is not proof of real-time headroom.
The counter omits contention and has known error. ColdFire instruction
counts, DSP static costs and emulator meters are different measurements.
No calibrated CPU deadline or storage budget is introduced by this PR.

`passed` means the required local stages passed for these inputs.
It does not mean safe on every combination or verified on hardware.
Reports always carry `hardware_validated: false` and the known
limitations. Hardware captures, listening and timing remain separate
evidence; unresolved upstream burst failures are not waived.

### Report v2

A run of one remix writes `out/acceptance/<timestamp>/report.json`, logs
and local artifacts; a run of several writes
`out/acceptance/<timestamp>/<remix>/report.json` each, the shared half's
`check_shared.log` beside them and `summary.json` (remix to status) over
all. [acceptance.schema.json](../../tools/verify/acceptance.schema.json) defines the
versioned interchange envelope. Consumers must check `schema_version`
before reading it: v1 had one `check` gate where v2 has `check_shared`
and `check_remix`.

- `status`: `running` until finalization, then `passed`, `blocked`, or
  `failed`. A pass is published only after the measurement files validate.
- `gates`: command, exit code, elapsed time, log references, skip/N/A
  messages and one of `passed`, `failed`, `blocked`, `not_applicable`,
  `not_run`. Stages without a command carry their reason instead.
- `provenance`: repository revision, dirty state, source/diff hashes,
  submodule revisions, tool fingerprints, Python/platform, stock and
  tested image hashes. Uncommitted source is identifiable too.
- `modules`: selected keys, kinds and manifest hashes.
- `fixtures`: relative filenames and hashes, never project/audio bytes.
  Referenced samples outside the project (including their `.ot` metadata)
  are fingerprinted too; missing referenced files have null hashes.
- `parameters`: build/bank and pressure sampling settings.
- `measurements`: existing cycle/price/render JSON, preserving its units
  and per-layout findings rather than translating it to a CPU percentage.

Firmware, generated projects, audio and raw logs remain local in ignored
`out/`. Do not attach the output directory to a PR. Review reports/logs
before sharing: filenames and paths can reveal local project information.

### PR checks

`make test-acceptance` runs firmware-free negative controls: successful
commands that skip, stderr skips, swallowed failures, timeouts, a module
without `dear`, missing prerequisites, stale destinations, absent
meters, incomplete sampling and budget overruns; and the `make reach`
path classifier against a fake registry. The CI job tests this machinery
only; a green job does not replace a local acceptance report. CI also
prints `make reach`'s gate list for every pull request.

Submit the command, source revision, report status, coverage, skipped or
blocked stages, and outstanding hardware evidence with a module PR.
A new module's gates, `dear` and behavioral tests belong in that same PR.

## 9. Bit-identity: proving a change changed nothing

- **`scripts/refhash.sh check`**: 24 build configurations of
  `remixes/test/bus` (the shipping flags, the plain build, the DEV hatch,
  the probes, the overrides); every artifact and every build report
  hashed, against the baseline of the branch's merge-base with origin/main.
  `tools/verify/refhash_store.py` saves that baseline once per merge-base
  into `<git common dir>/octabam-refhash/` (a temporary detached worktree
  at the merge-base, under an flock; keyed by the merge-base, the stock
  slice, `dsp_asm`/`dsp_host` and the assembler version; the newest eight
  kept) and `check` copies it in: 137 s for the first check after a main
  merge (save plus check), 56 s for every later one. The 24 builds run over `REFHASH_JOBS`
  trees (default 4: this one and three kept scratch worktrees,
  `tools/verify/refhash_run.py`): 22 s, 40 s when the scratch trees are
  created. `save` stays sequential. `save` is a local baseline for
  `REFHASH_LOCAL=1 scripts/refhash.sh check`. A path in the report is part
  of the report. Three cases (`probe`, `xprobe`, `tprobe`: the probes in a plain
  layout, where the real delay overruns the region) refuse to build and the
  refusal is pinned the same way (`scripts/refhash.sh`).
- **`make identity`**: every remix, base against head.
- **`make verify-bus`, `verify-ident`, `verify-roll`, `verify-delay`,
  `verify-spectrum-ident`**: a rewrite against a saved reference.

## 10. What it costs

Measured on the development Mac (8 cores, 4 of them performance cores),
with the load average noted because it moves every number:

| run | wall |
|---|---|
| `make check-shared` for a cover | 250-375 s |
| per-remix half, a USB test remix | 115-260 s |
| per-remix half, bottleservice | 468 s, 3 shards; 788 s before the scenesp2 fork, 1,143 s on 27 Sep) |
| per-remix half, mods | 432-627 s (2,580 s before `verify_repitch` stopped loading seven times) |
| the cover's per-remix halves, `JOBS=3` | 530 s (574 s before the image job was split out, 681 s whole, 986 s before the scenesp2 fork) |
| `verify_scenes_p2` on bottleservice, quiet machine | 109-111 s one load per run, 73-74 s one load and forked scenarios |
| `verify_tempo_bus`, quiet machine | 49 s wall-clock paced, 34 s scripted |
| `verify_kits` on bottleservice, quiet machine | 630 s: 29 scenarios, 371 s emulated, no DSP cores, 3 at a time, native binary; the first reach run took 3,375 s for the whole per-remix half with the cores on, 6 at a time on two shards, under Rosetta) |

Typical changes (with `JOBS=4`, kept shards):

| change | remixes | wall |
|---|---|---|
| a module or remix README, or a manifest's or `remix.py`'s display fields | none | seconds (`verify_docs`) |
| one USB LAYOUT or INPUTS | its few `usb-io-*` remixes (+ bottleservice if it carries it) | 5-15 min |
| USB (every USB remix) | ~24 | 15-20 min, floored by bottleservice |
| the build | the cover + identity's moved remixes | 25-40 min |

The floor of most runs is bottleservice's half, and inside it the Octakit
project loads (`verify_set`, `verify_tempo_bus`, `verify_mode_defaults`,
`verify_scenes_p2`).

## 11. What GitHub Actions checks

`.github/workflows/ci.yml` runs on every PR, on `main` and by hand. Each job
is one `make` target (`make ci` runs them all locally, unfiltered). All jobs
but `Gates — make reach` need no Elektron bytes; that job downloads the 1.40C
into the runner each run (section 6) and runs for pushes to `main` and every
PR; a first-time contributor's run waits for maintainer approval:

| job | target | proves |
|---|---|---|
| 🔍 Classify Changes | `tools/verify/ci_paths.py` on the diff | each job below runs only when the diff touches its inputs (the map is `JOB_PREFIXES` there); a skipped job is a grey check, not a pass. No usable diff (a manual run) and workflow, Makefile and `scripts/` changes run everything; `make ci` locally still runs everything |
| 🗺️ Plan Gates | `reach.py --json --lookup --jobs 3` | the units the diff's gates split into, without the ones with a recorded pass; builds each reached remix's image and makes the generated projects (the 1.40C on the runner) |
| 🧪 Gates — `<unit>` | `make reach RUN=1 KEEP=1 JOBS=3 REACHARGS='--only "<unit>"'` | one unit of the plan, on the stock 1.40C fetched into its own runner (Ubuntu) |
| 🧪 Gates — make reach | `needs` the two above | green when the plan ran and every unit passed (or the plan had none); the one check that stands for all of them; writes the pass store |
| 🎛️ DSP Toolchain — dsp56300 | `make ci-dsp` | the vendored DSP emulator at its pin takes our patch, builds, passes upstream's runner; `dsp_asm` emits the one-word displaced move (Ubuntu only) |
| 🔌 ColdFire Port Unit Tests | `make ci-emu` | `ot_emu` builds on both hosts (the fork unshare has a macOS and a Linux path) and passes `emac` and `periph` |
| 📚 Docs, Site and Web Patches | `make verify-docs`; `make test-acceptance` when `acceptance` is affected (the runner refuses skipped, failed, incomplete and over-budget evidence; `reach` routes as documented; the shard runner covers the recipe); `tools/web/stale.py`; on a PR that reaches the site, `mkdocs build --strict` | the rendered tables are current, every remix has a README, every link between tracked files resolves; the web builder's patch manifest matches its patch files; the manual site builds |

**Units.** `reach.py --json` prints `matrix`, the plan as units (`entries()`): `selftest` (last), one
`check-remix <remix> (<job>)` per gate job of each remix (`check_shards.py --jobs 3 --only-jobs <job>` on that runner),
`check-shared` and one `check-shared (<gate>)` per shared module gate, and every other command as its own unit (`refhash`,
`verify-bus`, `identity`, ...). `verify_docs`, `test-acceptance`, `ci-dsp`, `ci-emu` and `ci` are no unit: Docs, DSP
Toolchain and ColdFire Port Unit Tests run them for every diff that plans them (`reach.DEDICATED`; a local
`make reach RUN=1` still runs them). `--lookup` leaves out the units with a recorded pass (the plan's `cached`). `--only <unit>`
plans again from the same diff, without the lookup, and keeps that unit, so the plan job and the unit jobs must pass the same
`--jobs`. A unit's setup is the whole job's (checkout, caches, `make os`, `make recon`, `make emu-setup`, the port from the
cache; `.github/actions/gates-setup`): 47-94 s without a project and 248-411 s with the fresh project step it had before the
plan made them (run 43811384156). The gate cache and the slots are per machine; the pass store is how a runner
sees another's passes. `identity` queues the checks of the remixes it names inside its own unit.

The run's summary page has one section per unit (its `check_shards` and `reach` result tables, and the failure excerpts when a gate failed) and the `Gates — make reach` table of units with result, time and a link to each job.

**A green CI run says nothing about a remix unless `Gates — make reach` ran.**
Building, booting and playing one needs 1.40C, which that job fetches into
the runner.

Two more workflows: `.github/workflows/pages.yml` (`📖 Pages`) builds the
manual site and deploys it to
[sambanks.github.io/octabam](https://sambanks.github.io/octabam/) on every push
to `main` (the same `gen_pages.py` and `mkdocs build --strict` as the Docs
job); `.github/workflows/fuzz.yml` (`🎲 Port stress`, by hand only) replays
stress sequences of program changes and CCs under the port over many runners
(`docs/contributing/HARDWARE_MATRIX.md`).

## 12. What none of this can see

- **Hardware timing between the two DSP cores.** `dsp_host` runs them
  lock-step or under a chosen interleave; a clean result under every skew
  is not evidence a race is gone. A local red is a defect.
- **The cycle budget.** The emulator renders an engine the chip cannot
  afford; `make cycles` bounds it statically (instructions, no contention).
  Hook-only DSP sections (USB's audio-in inject) are not in the price.
- **The dispatcher's facts.** `dsp_host` hands each effect an r7 and r6 it
  computes; logic keyed on them is measured under the port
  (`--dsp-pcwatch`).
- **The panel against the DSP.** `dsp_host` pokes knob values directly; a
  slot can draw a knob and publish nothing. `verify_menu` and the Tier-0
  gates cover the descriptor side, `verify_set` the delivery.
- **Stored project data.** A part saved under an older layout feeds the new
  one its old bytes. Stamp projects after a layout change.
- **The port's audio and DMA gaps.** The stock DELAY's rings and the
  recorder's DMA are not modelled; the port's main mixdown reads a gain of
  0, so playback gates skip their audio checks (`tools/emu/README.md`).
- **The bench's clock under load.** `verify_usb` and `verify_usb_in` count
  overruns and underruns against a scripted host; with shards and another
  run on the machine the host falls behind and a remix fails that passes
  alone. Rerun a USB red alone before believing it.
- **The USB stream's timing on a unit.** The port runs the frame
  interrupt and the eDMA in lock-step, so `verify_usb_align` and
  `usb_align.py` give the alignment the producer's code makes, not the
  unit's. On a unit: a click on one track, a `tools/rec` take, and
  `tools/hw/usb_offset.py` for the offset between its channel and MAIN's.
- **Whatever the metric cannot represent.** A harmonic metric cannot see
  an inharmonic block-rate step; an AC-coupled capture cannot see DC; a
  reverb smears a per-sample fault. Ask what the instrument cannot see
  before trusting a null result.
- **Ears.** GRAIN's right-channel hiss passed every gate and was found by
  listening (`tools/harness/README.md`, the listening protocol).

`docs/contributing/FAILURE_MODES.md` is the register of what has gone wrong on a
unit; `TRAPS.md` the traps that produced clean assembly of wrong machine
code.

## 13. Before a pull request

[CONTRIBUTING.md "Before you open a PR"](../../CONTRIBUTING.md#before-you-open-a-pr)
is the list. Flashing your own unit is a separate step:
[BUILDING.md section 5](../guide/BUILDING.md#5-flash-from-the-card).
