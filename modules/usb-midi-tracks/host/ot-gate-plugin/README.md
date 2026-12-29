# OT Gate plugins (AU, VST3)

Native plugins for macOS: one Octatrack track's
audio comes into the DAW as one channel pair, and an OT Gate on each of several audio tracks lets through only
the slots you choose, so each sound gets its own EQ, effects and mix. They use the notes that
[USB MIDI TRACKS](../../README.md) sends (note = the playing slot, 0-based; menus show slot numbers).
The split is by note only: a gate follows which slots play, not CC values.

**Tested in Ableton Live only** (12.2, AU, macOS). Reports from other DAWs (Logic, Bitwig, Reaper,
Cubase, ...) are welcome on the PR or an issue: whether both plugins load, whether the gates follow the
notes, and whether Gate records as automation.

By siddely. MIT, as the rest of the repository.

## The two plugins

| plugin | goes on | does |
|---|---|---|
| OT Gate Source | the MIDI track whose input is the Octatrack (Monitor In), as an instrument | hands every note-on to the gates, by MIDI channel; makes no sound. **Offset** (ms) is here, one for every gate: how much later the audio arrives than its note. **Lane delay** (ms, -300..200, default -76): when the gates write each switch to Gate, relative to its audio |
| OT Gate | each split audio track (input: that OT track's USB pair) | **Track** = the OT track's TRIG CHANNEL; **Slot 1..8** (- = unused; none chosen = open on every note); **Learn** fills the next empty slot with the next note; **Fade In / Fade Out**; **Follow** and **Gate** (below) |

The gate opens on a note-on of one of its slots and closes on a note-on of any other slot on its Track.
One Source serves every gate. **Save as default** on the Source writes its Offset and Lane delay to
`~/Library/Application Support/siddely/OT Gate/defaults.xml`: every new Source starts from there, while
a Source already in a set keeps the values saved with it. Both depend on the machine (interface, USB
path, buffer size), not on the project, so each setup sets them once. When Offset is below one audio block (or negative), each gate delays its audio
by what it needs and reports it as latency, so the host keeps the tracks in time; the gate shows it.

**Memory.** While the transport plays with **Follow notes**, each gate remembers its switches by song
position (saved with the set; playing a stretch again replaces what it held there; **Forget** clears it;
the gate shows how many it holds). An offline render (Bounce, Freeze, Export), where the Source does not
run, plays that memory, so a bounce is what was heard. Moving clips or changing the tempo afterwards needs
the stretch played again.

**Gate** is an automatable parameter. With **Follow automation** the gate plays its Gate lane only (no
Source, no latency), and an offline render plays the lane too. With **Follow notes** the gate writes Gate
whenever the transport plays, so arming the lane records the switches as automation. Live never reported
recording to the AU, so the writes do not wait for it, and Live records a plugin's own writes late by a
steady amount per setup (76 to 92 ms measured here); a change sent as a touch recorded nothing. The gates
know each switch when its note arrives, Offset ahead of its audio, so **Lane delay** can be negative: on
the owner's setup -92 ms puts the recorded lanes on the audio. Bounces use the memory, not the lane.

They share the notes through a POSIX shared-memory block (`/otgate.v2`), so they need the host to run
them on the same machine (Live runs every plugin in its own process; a host that sandboxes each plugin in a separate process would keep them apart). While the transport plays, notes are
matched by song position; stopped, by the time.

## Build

```bash
cmake -S . -B build -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=Release
cmake --build build -j 8        # installs into ~/Library/Audio/Plug-Ins/{Components,VST3}
```

JUCE 8.0.4 is fetched by CMake. `-DOTGATE_TEST=ON` adds `OTGateHostTest`, a host that loads the two
installed VST3s in one process and prints the gate edges for Offsets 0, +31, -30 and +302 ms (playing)
and 0 ms (stopped), and the cost of ten idle gates.

The note ring has a test of its own that needs no JUCE and also builds on Linux. It holds a reader up while
the ring wraps, holds a writer up the same way, and gives the block's mapping files it cannot use:

```bash
cmake -S . -B build-ring -DOTGATE_RING_ONLY=ON
cmake --build build-ring && ctest --test-dir build-ring --output-on-failure
```

## Status

Measured on the build machine (Apple silicon, 48 kHz, 256-sample blocks), 20 Dec 2026: `auval` passes both
AUs; the test host's edges land on note + Offset + latency, exactly while playing and within about 1 ms
stopped; ten gates take 0.4 % of one core; a gate played once in real time and then rendered offline with
no notes gives the same output sample for sample, also after its state is saved and loaded into a new
instance.

In Ableton Live 12.2 (AU, MKII with USB MIDI TRACKS), owner reports, 20-21 Dec 2026: the gates split and
monitor as expected; Bounce is tested and works well (it plays each gate's memory, so the bounce is what
was heard); and with Lane delay at -92 ms the recorded Gate lanes line
up with the waveform by eye. The recording measured there had its audio 311 ms after its notes; 280 ms of
that was the audio clip's warp against its unwarped MIDI clip (the OT was the clock source), the raw file
has 31 ms, so the default Offset and Lane delay are still to settle.

Not tried: any other DAW, the VST3s in a host (only in the test host), Windows or Linux (the CMake build
is macOS only as written). Several Sources share one Offset, the last one's.
