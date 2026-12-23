# GRANULAR with octabam-bus

This optional qualification preset derives from `octabam-bus`, replacing the
mutually exclusive OCTA303, WAVE CF and CX OSC source modules with GRANULAR (and
dropping CX OSC's `ilia.cxosc` setting). The upstream standard preset is
unchanged. All other settings, fixed window homes, hidden/locked FX2 hosts and
FX1 rows are preserved.

It carries BRAIN/STORE, KITS, MIDI scenes, page-2 scenes/locks and CCs,
USB tracks/MAIN/CUE, the recorder/bug fixes and core utilities. BusDelay is
T1 FX2, BusVerb T5 FX2, SEND the other FX2 slots except stock DELAY on T8.
FX1 offers SPECTRUM, CHARACTER, MODULATION and ten stock effects. The three
stock reverbs have no chooser row; BusVerb replaces their bus role.

## Verification

The selected-module ledger is clean and every remaining base setting is
preserved. The linked initialization/ABI gate, DRAM boot, menu gate and USB
enumeration/settings matrix pass; counted new DSP work is within budget.

The firmware subset passes 14 cases: two dry reference tracks, isolated
bus sends, isolated CHARACTER, ordinary FLEX identity, octave-up, mono24,
stereo24, pitch locks, scene endpoints, pitch LFO, mixed stock/GRAN,
two dense tracks, four ordinary tracks and four reference clouds.
All captures have zero clipped MAIN samples. Two/four reference clouds
measure 37,519/53,596 average emulator instructions per frame, with about
0.000028 relative RMS tone residual. Two dense tracks measure 42,081,
but their source ends during capture: not a sustained/peak-load bound.

The dry reference keeps both hosts and SEND with zero sends. `bus-sends`
enables only DEL/REV 50 on the hosts, requiring changed MAIN and post-FX
audio on both cores with bit-identical source streams. `effects` adds
CHARACTER DRV 32/MIX 80 on T1/T5 FX1 against **those same nonzero sends**.
Both post-FX streams change again while their sources remain bit-identical;
the comparison cannot pass merely because a send was enabled.

```bash
make bus REMIX=granular-bus
REMIX=granular-bus .venv/bin/python3 tools/verify/verify_granular.py
REMIX=granular-bus .venv/bin/python3 tools/verify/verify_dram_boot.py --existing-image
REMIX=granular-bus .venv/bin/python3 tools/verify/verify_menu.py
REMIX=granular-bus .venv/bin/python3 tools/build/cycle_count.py --verify --json
REMIX=granular-bus .venv/bin/python3 tools/verify/verify_usb.py
.venv/bin/python3 tools/verify/verify_granular_port.py granular-bus \
  --case effects --case passthrough --case pitch-up --case mono24 --case stereo24 \
  --case locks --case scenes --case lfo --case mixed --case two-dense \
  --case four-stock --case four-tracks
```

Every command above passed locally. JSON cycle mode exits zero even for
an over-budget report: compare `worst_core` with `usable`. The module
registry also runs the firmware gate in the image stage; its `--modules`
reach filter includes dependent utility gates, so it is not an exact
one-gate selector.

Private reports/audio are under `out/granular-bus/port-gate/`. See
[GRANULAR](../../../modules/granular/README.md) for source, control and
lifecycle limits. Standard presets remain unchanged.

GRANULAR excludes SYNTH MACHINE, OCTA303, WAVE CF, SAWWW, BLACKPYRAMIDS_303,
ANALOG BD, CX OSC and USB MIDI TRACKS because they share FLEX source hooks.
