# Testing a change: where to look

A map for whoever tests a change here, a person or a coding agent: which
instrument answers which question, what to run for each kind of change,
and how to drive a unit over USB without touching the panel. It points at
the docs that hold the details; [TESTING.md](TESTING.md) is the whole
mechanism and [TOOLING.md](TOOLING.md) every tool.

## The rules that save the most time

- **Work in a worktree**, with `vendor/`, `.venv/` and
  `out/raw/section_3_MAIN_OS.bin` in place and the submodules initialised
  ([AGENTS.md](../../AGENTS.md) "Worktrees and the shared checkout"). A gate
  that reports "remix X does not build" is usually a missing input.
- **Build the port in the worktree** (`make emu-cf`, about a minute). A
  symlinked `out/emu` runs another checkout's port. The same holds for
  `dsp_host` when your branch changes it.
- **Run one gate script locally, and let CI run the rest.**
  `python3 tools/verify/verify_<name>.py <remix>` for the property you
  changed, then push and read `gh pr checks`. A whole-remix `make check`,
  `make reach RUN=1` or `refhash` pass takes hours; run one locally only to
  reproduce a failure CI reported that the single script cannot. A
  community remix is the exception: its author runs `make check` on it.
- **Read the exit status, not the tail.** `make … > log; echo $?`
  ([trap-pipe-exit](TRAPS.md#trap-pipe-exit)).
- **Under the port, wait on emulated time or an event**, never on the wall
  clock ([trap-wall-timeout](TRAPS.md#trap-wall-timeout)).
- **Before you believe a pass, ask what the instrument cannot see**
  ([trap-blind-instrument](TRAPS.md#trap-blind-instrument),
  [TESTING.md](TESTING.md) section 12). Every gate that has passed a broken
  change had a blind spot, not a bug.

## Which instrument answers which question

| question | instrument | doc |
|---|---|---|
| Does it build, and does the ledger accept it? | `make bus REMIX=<name>` (the build refuses collisions, overruns, oracle drift, new DSP forms, `rep` in proc, unaudited `mpysu`) | [MODULES.md](MODULES.md) |
| What does a DSP effect sound like? | `dsp_host` through `send_probe` (`make render`), `rig_render.py` for all eight tracks, `make reverb` | [tools/harness/README.md](../../tools/harness/README.md) |
| Is a DSP rewrite bit-identical? | `tools/verify/verify_ident.py <module> ref` on main, then `check` | [DSP_OPTIMIZATION.md](DSP_OPTIMIZATION.md) section 5 |
| What does a DSP effect cost? | `interlock_scan.py "EFFECT" --sweep` (cycles), `make cycles REMIX=<name>` (the remix's static bound), `dsp_host -meter` (instructions per block) | [CYCLE_SCAN.md](CYCLE_SCAN.md), [COSTS.md](COSTS.md) |
| Does the image boot, and does a ColdFire module behave? | the port, `out/emu/ot_emu`: the firmware on a staged card with a project, both DSP cores, MIDI, USB, the panel link | [tools/emu/README.md](../../tools/emu/README.md) |
| What does a page or a select print? | Tier-0 (`emu_bringup`, Unicorn): the firmware's own draw and formatter code | [tools/emu/README.md](../../tools/emu/README.md) "Tier-0" |
| What does the screen look like, and do the keys work? | `make panel REMIX=<name>` (browser, with sound) or `make emu-live` | [tools/panel/README.md](../../tools/panel/README.md) |
| Who writes this memory, and when? | `ot_emu --watch-mem` (one comma-joined string), `--dsp-pcwatch` for the dispatcher's facts | [tools/emu/README.md](../../tools/emu/README.md), [trap-watchmem](TRAPS.md#trap-watchmem) |
| Where does the ColdFire's time go? | `cf_scan.py profile` and `price`; `make frames PROJECT=<dir>` for the hottest and calmest windows of a project | [CF_SCAN.md](CF_SCAN.md) |
| Is a ColdFire rewrite output-identical? | `tools/verify/verify_cf_ident.py` | [CF_SCAN.md](CF_SCAN.md) |
| Which gates does my diff reach? | `make reach` (the plan; CI runs it) | [TESTING.md](TESTING.md) section 6 |
| Did a build change change nothing? | `scripts/refhash.sh check` | [AGENTS.md](../../AGENTS.md) |
| Which images did my branch move? | `make identity` | [TESTING.md](TESTING.md) |
| What does a ColdFire address do, and who cites it? | `make where A=0x400…` | [TOOLING.md](TOOLING.md) |
| Does it work on a unit? | the tools below, over one USB cable | [HARDWARE_TESTING.md](HARDWARE_TESTING.md) |

## What to run, by kind of change

- **A DSP effect's sound.** The module's own gate (its manifest's
  `schema.Gate`, usually `verify_<module>.py`), a render with `make render`
  or `send_probe --direct`, and a listen. Run it on both payloads: track 5
  is core A, track 1 core B ([trap-track-core](TRAPS.md#trap-track-core)).
  `verify_dirty_state` and `verify_init_regs` cover every module from a
  garbage block.
- **A DSP effect made cheaper.** [DSP_OPTIMIZATION.md](DSP_OPTIMIZATION.md):
  scan, stamp `verify_ident`, change, check, rescan.
- **A ColdFire module's behaviour.** Its port gate under `ot_emu` with a
  panel script or MIDI in; a real project with `OT_PROJECT=<dir>`
  (`verify_set`). Seed fixtures in every Part of every bank
  ([trap-otemu-part](TRAPS.md#trap-otemu-part)), and make sure the port
  plays sound before an audio check
  ([trap-port-xfader](TRAPS.md#trap-port-xfader)).
- **ColdFire time.** `cf_scan.py profile` before and after, `make frames`
  on a heavy project, `verify_cf_ident` for the output.
- **A menu, a label or a screen.** `verify_menu`, the Tier-0 label gates
  (`verify_labels`, `verify_mode_names`, `verify_hidden`), and the screenshot
  check in [SCREENSHOTS.md](SCREENSHOTS.md).
- **Card and project files.** Mark, load, save and diff before trusting a
  byte ([trap-unused-bytes](TRAPS.md#trap-unused-bytes)); check both files
  after a save ([trap-file-two-writes](TRAPS.md#trap-file-two-writes)).
- **USB and MIDI.** `verify_usb`, `verify_usb_in`, `verify_remote` under the
  port with a scripted host (`ot_emu --usb-host` and
  `tools/harness/usb_host.py`). A USB red on a loaded machine: rerun it alone
  before believing it.
- **The build itself.** `refhash`, and nothing else touched in the same PR.
- **A remix's selection.** `make bus` for the ledger, then CI's reach run.
- **Docs.** `make verify-docs` (generated tables current, every link
  resolves).

## With a unit on USB

Most of a unit run needs no hands. An image carrying REMOTE, STORE, USB,
REMIX SWITCH and LOAD METER (`octabam`, `octabam-bus` and `octabam-verbs`
do) lets a host switch images, load projects, play, and read the result.
The card tools use macOS's `diskutil`; all of them need `pyusb` and
libusb.

| to | run | doc |
|---|---|---|
| try a build without flashing | `make image REMIX=<name> BUILD=<nn>` writes an `.RMX` beside the `.bin`; `ot_card.py copy "<NAME>.RMX"`, then `ot_card.py boot --once "<NAME>.RMX"` | [modules/remix-switch](../../modules/remix-switch/README.md), [HARDWARE_TESTING.md](HARDWARE_TESTING.md) "Without the panel" |
| know which image is running | `ot_card.py image` | the same |
| put a project and its samples on the card | `ot_card.py load <project-dir> [--audio DIR]` (enters and leaves USB DISK MODE itself) | the same |
| wait for what you caused, not for a time | `tools/hw/ot_events.py` (REMOTE's event ring: `--wait KIND`, `Events.wait_for`, `peek`, `trace`, `command`) | [modules/remote](../../modules/remote/README.md) |
| read the processors' load | `tools/hw/load_meter.py --for 20 --json out.json` (the frame interrupt's share, each DSP core's busy time and peak, each effect slot's cost) | [modules/load-meter](../../modules/load-meter/README.md) |
| play the unit | `tools/hw/ot_midi.py` for MIDI; START needs a host clock with it | [HARDWARE_TESTING.md](HARDWARE_TESTING.md) "Facts that cost time" |
| run a remix in many layouts | `tools/hw/ot_matrix.py plan`, `proj`, `run` (captures USB audio, polls LOAD METER, flags CRASH, FREEZE, CLICKS, LEVEL, LOAD) | [HARDWARE_MATRIX.md](HARDWARE_MATRIX.md) |
| run the release checks | `tools/hw/ot_suite.py run <label> --auto` | [HARDWARE_SUITE.md](HARDWARE_SUITE.md) |
| stress it | `tools/hw/ot_fuzz.py` (seeded MIDI sequences, stops at the first failure) | [HARDWARE_TESTING.md](HARDWARE_TESTING.md) "Stress sequences" |
| catch a freeze | `tools/hw/freeze_watch.py probe`, then run it beside the unit | [HARDWARE_TESTING.md](HARDWARE_TESTING.md) "When it fails" |
| check USB audio | `usb_soak.py`, `usb_in_tones.py`, `usb_counters.py`, `usb_transport_probe.py` | [TOOLING.md](TOOLING.md) section 7 |

Use `boot --once` for a test image, so a power-cycle returns to the saved
one. Some steps still need a person at the unit: flashing with OS UPGRADE,
loading a project from the panel the first time, a power-cycle after a
freeze, and anything [HARDWARE_MANUAL.md](HARDWARE_MANUAL.md) lists. Ask for
them plainly and say what you will run once they are done.

## Comparing two images

A change meant to leave the output alone and cost less is proved in two
steps: the same output, then the lower cost.

- **The same output.** For the DSP, `verify_ident` (above). For the
  ColdFire, `verify_cf_ident.py` runs both images on one staged card and a
  scripted project (crossfader moves, pattern changes) and compares the
  audio and MIDI they send; a constant shift of a few samples is a timing
  change, not a different output. A detour that replaces a stock loop also
  gets a randomised gate against stock: many random states run through
  both, and the memory they leave compared (`verify_scene_rest`,
  `verify_frame_shortcuts`).
- **The lower cost under the port.** Instructions in the frame interrupt
  on a heavy project: the mean frame, the longest frame, and how many frames
  pass a threshold (`make frames`, `cf_scan.py profile`;
  [CF_SCAN.md](CF_SCAN.md)). For the DSP, the cycle scan.
- **The lower cost on a unit.** Alternate the two images (A, B, A, B) on
  the same project and pattern, so drift in the unit or the host lands on
  both, and read LOAD METER for each take: the ColdFire share playing and
  stopped, the longest frame interrupt per window, and each DSP core's busy
  time. Keep the MIDI clock steady: a host whose ticks stall and arrive
  together makes the unit's tempo jump, and a timestretched sample then
  jumps position in both images alike. A saving smaller than the spread
  between takes of one image is not a saving yet.

## When something fails

1. [FAILURE_MODES.md](FAILURE_MODES.md) first: what has gone wrong on a unit,
   its cause and its fix.
2. [TRAPS.md](TRAPS.md): the traps that produced clean builds of wrong code,
   each with the gate that now catches it. `AGENTS.md` lists them in one
   line each; search it for the symptom.
3. A gate that passed before and fails now: run the old commit under
   today's tools first ([trap-in-slot](TRAPS.md#trap-in-slot)). A port
   change is every port gate's instrument
   ([trap-dma-arm](TRAPS.md#trap-dma-arm)).
4. On a unit, read LOAD METER before calling it a freeze: a frame count that
   stopped is a stopped frame engine; a healthy count with silent audio is
   another cause.
5. Record a new failure in FAILURE_MODES.md, and a new trap in TRAPS.md
   with its line in AGENTS.md, the moment it costs real work.
