# The one-cable hardware matrix

One remix, many configurations, on a unit with a single USB cable to a Mac and
nothing else: program change over USB MIDI selects a layout, MIDI START and a
host clock play it, the unit's USB audio stream is the capture, and LOAD METER
(vendor request `0xc0/0x57`) is the load readout.
A step-by-step session guide is [HARDWARE_TESTING.md](HARDWARE_TESTING.md).
Tools: `tools/hw/ot_matrix.py`, `ot_stimuli.py`, `load_meter.py`,
`usb_transport_probe.py`, `usb_counters.py`. What none of it proves is under
"Limits".

## Once

- A fresh project made on the unit (PROJECT > NEW), copied off the card, and
  `python3 tools/hw/ot_matrix.py audit <dir>` finding nothing. Projects that
  descend from a working project fail the audit and are refused by `--clean`.
- `.venv/bin/python3 -m pip install pyusb libusb-package sounddevice numpy`
  (`brew install portaudio` for `sounddevice`).
- The unit's image: `make image REMIX=<remix> BUILD=<tag>`, the `.bin` on the
  card root, PROJECT > SYSTEM > OS UPGRADE (BUILDING.md section 5). Leave one
  `.bin` on the root: the upgrade took the first by name when there were
  several.

## Per remix

```bash
python3 tools/hw/ot_matrix.py plan <remix>                 # the layouts, and how many projects
python3 tools/hw/ot_matrix.py proj <fresh> <dest-prefix> <remix> --clean \
        --stimuli hits,pink,two_tones,sweep                # <dest-prefix>_01 ... up to 31 layouts each
```

Copy each `<dest-prefix>_NN` to the card (PRESETS/), load it on the unit, then:

```bash
python3 tools/hw/ot_matrix.py run <dest-prefix>_NN <label> [--only 0,5-9]
python3 tools/hw/usb_transport_probe.py      # START / STOP over USB, one layout, before a long run
python3 tools/hw/load_meter.py --for 10      # LOAD METER summary
```

`python3 tools/hw/ot_matrix.py report out/hw/matrix/<label>/report.json ...` prints a Markdown table per run.
`run` adds layout 0 (BASE) when `--only` leaves it out. Reports go to
`out/hw/matrix/<label>/report.json`: per layout the flags, the audio metrics,
LOAD METER's summary and its per-reading series; flagged layouts also leave a
WAV. A run holds the unit on one layout per 12 s of play, 3 s of tail and any
wait for the previous tail to fade (up to 15 s).

`plan <remix>` prints the number of layouts, projects and minutes. Two
cautions before a run: the `dear` settings can put a constant, up to full-scale
DC on MAIN, CUE and the headphones after STOP (below), so mute or turn down
what is connected; and when the card is mounted on the Mac, unmount it (not
eject) before leaving DISK MODE on the unit, since a read/write mount with
pending Mac writes has frozen the unit
(`FAILURE_MODES.md`).

## Predicting the combinations

A pair (an FX1 and an FX2 effect on the same track) or a split (one effect on
tracks 1-4, another on 5-8) is not run by default. LOAD METER reports each of
the 16 effect slots' cost, and a core's busy time is its base plus the sum of
its slots' costs: over 97 layouts the sum matched the measured per-core busy to 0.14
points at the 95th percentile; the worst misses were layouts with one of 16
slots missing from the window. The same effect costs the same on either core's
slots (within 1.5 %) and on FX1 or FX2 (within 0.1 point).

```bash
python3 tools/hw/ot_matrix.py predict octabam \
        --reports out/hw/matrix/ins01/report.json out/hw/matrix/ins02/report.json out/hw/matrix/ins03/report.json \
        --select pick.json
python3 tools/hw/ot_matrix.py proj <fresh> <dest-prefix> octabam --clean --stimuli ... \
        --pairs --split --select pick.json
```

`predict` ranks every pair and split layout by predicted core busy and writes
the ones at or above `--threshold` (0.85) plus `--validate` (6) spread over the
rest, to check on the unit that the sum holds. It does not predict the
ColdFire's share (EUCLID's hook adds about 7 points), audio faults that need
the combination, or what the unit does past 100 % busy. A layout predicted
over 100 % overloaded the unit (SPECTRUM FX1 + LOFI2 FX2 `dear`, predicted 105 %; the frame
interrupt fell to half rate and stayed there), so `predict` leaves those out unless `--include-overload`.

## What the runs have shown

**Slot costs of the stock effects.** The test remixes `stock-meter-a` and `-b`
carry LOAD METER and 13 of the 14 stock effects each (`a` lacks PHASER, `b` lacks
SPATIALIZER). At default settings, the share of a DSP core one instance takes, the
same on both cores and on FX1 and FX2:

| effect | per slot | effect | per slot |
|---|---|---|---|
| DJ EQ | 7.30 % | FILTER | 5.10 % |
| LO-FI | 6.65 % | EQUALIZER | 4.10 % |
| SPRING REV | 6.38 % | FLANGER | 3.12 % |
| CHORUS | 6.28 % | COMB FILTER | 2.72 % |
| DARK REV | 5.47 % | COMPRESSOR | 2.17 % |
| PLATE REV | 5.28 % | SPATIALIZER | 1.28 % |
| PHASER | 5.18 % | DELAY | 0 (it runs on the ColdFire) |

With no effects, core 0 is at 22.5 % and core 1 at 14.9 %. The combinations have not
been run; `predict` ranks them from these costs.

**A program change during play** takes effect at the end of the pattern. The frame
interrupt's longest run rises for that one switch, to between 420 and 490 µs against
a 362.8 µs frame, with no silence and no bad records. Send program changes between two
different layouts (`--pairs`): one to the layout already playing can leave the next start
on the wrong layout.

**Where the frame budget ends.** Layouts up to about 98 % busy run clean; 105 % and
above overload the unit. EUCLID on FX1 with LOFI2 on FX2 drops frames at 95.8 %, so
DSP busy is not the only limit. The edge between 96 and 105 % is not mapped.

**What the cable can drive for the panel-heavy modules**

| feature | over the cable | needs the panel |
|---|---|---|
| KITS | a program change loads the pattern's Kit into the Part slot; LOAD METER's per-slot costs show which effects it put where; `switch` gives audio and load around the change | LOAD KIT, SAVE KIT, the list's copy / paste / clear / undo, assigning a Kit to a pattern |
| MIDI SCENES | scene A / B select (CC 55 / 56) and the crossfader (CC 48), with locks stamped by `ot_scenes.py stamp`; a MIDI track's notes and lock CCs come back over USB | setting a lock (hold a scene, turn a knob), copy / paste a scene |
| DIRECT_JUMP_KYOTI | once the toggle is on, a program change cues a jump at the next step; the note-ons show the landing step and the phase | the toggle ([PTN] + [YES], off at every power-on) |

## Stress sequences

`tools/hw/ot_fuzz.py` plays seeded random sequences of the things a person does over MIDI (program changes, START /
STOP, a moving tempo, the crossfader, scene select, mutes, levels, FX knobs) against one of the generated projects,
with health checks every 0.5 s, and stops on the first failure with the operation index and the last 40
operations; `run SEQ LABEL --until N` replays up to it. It does not drive the panel, so a Kit, a scene lock or
the direct-jump toggle has to be set up by hand. The generator is tested (`tools/verify/tests/test_fuzz.py`).

The audio check reads USB channels 0/1 (MAIN on an image whose TRACKS setting is OFF; TRACKS PRE puts T1 there)
and fails the run when their rms over 3 s is below -80 dB while the transport plays and at least three tracks are
unmuted by the sequence's own mute operations. It assumes every track starts unmuted: load a fresh project.

`ot_fuzz.py port REMIX PROJECT LABEL --seeds 1-8 --seconds 30` replays the program changes and CCs of the same
sequences under the ColdFire port (`--sequencer --internal-clock --midi`, one load forked into one child per seed,
`tools/emu/README.md`; START, STOP and tempo have no counterpart there). A seed passes when its run reaches all its
frames, the firmware takes every MIDI byte, and the final live effect ids are those of the layout the model
predicts: a program change lands at the next pattern end and the last one received before it wins.

**With Kits in play.** The generated projects carry a blank `kits.work`, so KITS is idle in them. Without that file
the firmware migrates the stock Parts at the first load (Kit `4 * bank + part` is that Part, and each pattern with
content plays its Part's Kit). `ot_kits.py migrate` does this under the port, `from-card` reads the file the firmware
wrote and `rotate 1` points every pattern at the next Kit.

A project to start from needs no unit: `ot_fresh.py --remix octabam` has the port create one, and `proj --clean`
builds the stimuli projects from it.

`.github/workflows/fuzz.yml` runs the same chain on runners, by hand (`workflow_dispatch`: remix, Kits none / identity /
rotated, profile, seconds, seeds per shard; 8 shards). Each shard fetches the stock OS as the `gates`
job does, makes its own fresh project, builds the stimuli project, migrates the Kits when
asked, and replays its seeds; it uploads the verdict
text and each seed's sequence and MIDI script and nothing derived from the OS. A red shard reproduces locally with the
same seed.

## MIDI SCENES on a unit

The project is a fresh one stamped with `ot_scenes.py stamp` (banks 1-2: MIDI track 1 on channel 11, CC1..CC10
enabled, scene A = scene 1, scene B = scene 9, MIDI trigs on steps 4, 8, 12 and 16, CC 1 locks in `scenes.work`,
`ot_matrix.py`'s run settings in `project.work`).

- **What comes back over USB.** Note-ons as `9a 30 64`, and `ba 01 vv` (channel 11, CC 1) when the crossfader moves.
  The unit sends no clock and no active sensing on that port.
- **Project settings.** A fresh project has `MIDI_CLOCK_RECEIVE=0` and `MIDI_TRANSPORT_RECEIVE=0`; with them the host
  clock and START do not play the sequencer and no track notes are sent.
- **Scene select range.** CC 55 / 56 clamp the value to 0..15 (`docs/firmware/MIDI.md`), so random values over 0..127
  mostly pick scene 15. The `scenes` profile draws 0..15; `ot_scenes.py stamp --all-scenes` locks all 16 scenes.
- **Crossfader to CC latency** (`ot_xflag.py`): about 0.7 ms at the median, stopped or playing, and under 3 ms at worst
  with 200 other CCs a second arriving.
- **ColdFire load.** Scene and crossfader stress does not move the frame interrupt's share (28.9 %) or its longest run.
  The lock CCs are computed in the main loop, which LOAD METER does not cover.
- Poll LOAD METER from its own thread. `load_meter.healthy()` takes 0.4 s, and calling it between operations delays
  and thins the sweeps.

Record a MIDI track's output alongside a run with `python3 tools/hw/ot_midi.py -p "Elektron Octatrack DPS-1" listen <seconds>`.

## DIRECT_JUMP_KYOTI on a unit

`ot_djump.py` runs on a fresh project stamped with
`ot_scenes.py stamp --banks 1-2 --pattern-steps 2=1,2,4,7,8,11,13` (MIDI track 1 on channel 11; pattern 1 notes on
steps 4, 8, 12, 16, pattern 2 on steps 1, 2, 4, 7, 8, 11, 13; both 16 steps). The host sends START with a clock at
120 BPM and a program change to pattern 2 at a different point in the pattern each trial. The note-ons are fitted
against the landing step and the two positions pattern 2 may play from (`since-start`: step mod 16; `restart`: from the
landing step).

| toggle ([PTN] + [YES]) | expected landing | expected position |
|---|---|---|
| off (power-up state) | the pattern end | `since-start` and `restart` coincide |
| on | the first step after the program change arrives | `since-start` |

The landing prints as a range where the two patterns play the same steps between the program change and the first
differing note. A trial that lands on step 16 cannot tell the two positions apart. In a burst of program changes with
the toggle on, a few notes near each landing can be missing or doubled.

## Flags

Every flag is against BASE of the same project; thresholds are the constants at
the top of `ot_matrix.py`, first guesses not validated on a unit. A flag means
"differs from BASE past a threshold", not "broken". A program change sent while stopped takes effect 0.26 to
0.77 s after START (48 layouts), one sent during play at the end of the pattern; the audio figures start 1 s into
play and the load statistics 2 s in.

| flag | meaning |
|---|---|
| CRASH | no audio in the first 2 s of play where BASE had some (sequencer stuck); the run stops |
| FREEZE | every channel silent for 1 s where BASE was not |
| CLICKS | isolated discontinuities: more events than BASE, in at most 10 % of the 512-sample blocks |
| ROUGH | the same events in more of the blocks: a rough or heavily modulated signal |
| STATIC | 8-16 kHz power 6 dB or more above BASE's |
| LEVEL | rms 3 dB or more from BASE's |
| CLIP | samples at full scale |
| DC / RINGS | the last half second of the tail is above -70 dBFS and BASE's is not; DC when the level is a held constant |
| DROPS | LOAD METER's DSP record failed its checks more than 20 times in the play window: frames were skipped. 0 in every layout except EUCLID FX1 + LOFI2 FX2 (about 2,950 each of four runs) |
| OVERLOAD | the frame interrupt ran under 80 % of 2,756 a second: the DSP missed its frames; the unit stays degraded and the run stops (power-cycle) |
| LOAD | frame-interrupt share or a DSP core's busy/period at 90 % or more, from 2 s into play |

## Limits

- LOAD METER counts timer ticks; none of its figures has been compared with an
  independent measurement. A remix without it gets audio flags only.
- All eight voices start on step 1, so the ColdFire's longest run (about 93 % of
  a frame) is the start-up spike, and the ColdFire share is the same in every
  layout. DSP figures are the discriminating ones.
- BASE is one baseline per project; a fault BASE has too is invisible.
- The stimuli are synthetic (`ot_stimuli.py`): a fault that needs real material
  to show (a smeared transient in a reverb tail) may not.
- MODULATION on all eight tracks reaches about 99 % busy on DSP core 0, and four of its `dear`
  layouts hold DC after STOP.
