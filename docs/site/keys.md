# Key Combinations

The keys Octabam %VERSION% adds or changes, by what you want to do. Hold the
first key and press the next. Everything is in all three remixes unless the row
says otherwise.

On the MKI, **PAGE** is the key labelled **SCALE**.

## Open a window

| Keys | Opens |
|---|---|
| **DOWN + TEMPO** | [SCOPE](reference/manual/utilities/scope.md) |
| **UP + TEMPO** | [TUNER](reference/manual/utilities/tuner.md) |
| **UP + REC** | [STEMS](reference/manual/sampling/stems.md), the multitrack recorder |
| **FUNC + AMP** | the track's [chord and arp](reference/manual/machines/machine-arp.md), on WAVE, CX OSC and OCTA-303 |
| **LFO**, pressed twice | [start phase and smoothing](reference/manual/sequencer/lfo-phase-smooth.md) for each LFO |
| **TRACK + PAGE** | [SEQ](reference/manual/sequencer/seq.md) on that track |
| **TRACK + UP** | [MORPH](reference/manual/parts/morph.md) for the held tracks |
| **TEMPO** | the delay and reverb settings; again for the [sends page](reference/manual/bus/tempo-bus.md) (Octabam Bus) |
| **PROJ**, then BRAIN | [BRAIN](reference/manual/brain/index.md) |

## Kits

| To | MKII | MKI |
|---|---|---|
| Load a Kit | **PART** | **FUNC + MIDI** |
| Save a Kit | **FUNC + PART** | **FUNC + MIDI**, then **FUNC + BANK** |
| [Set the Kit's scale](howto/kit-scale.md) | **FUNC + PART**, then encoders **A** and **B** | **FUNC + MIDI**, then **FUNC + BANK**, then encoders **A** and **B** |
| [Edit the Kit's 16 chords](reference/manual/midi-usb/chords.md#the-kits-16-chords) | **FUNC + PART**, then **RIGHT** | **FUNC + MIDI**, then **FUNC + BANK**, then **RIGHT** |
| Reload the Kit | **FUNC + CUE** | **FUNC + CUE** |
| Copy the Kit and pattern to the next empty slots, and switch to the copy | **PTN + FUNC + RIGHT** | **PTN + FUNC + RIGHT** |

The [Kits](reference/manual/parts/kits.md#the-keys) page has the rest.

## Patterns and tracks

| Keys | Does |
|---|---|
| **PTN + YES** | [Direct Jump](reference/manual/sequencer/direct-jump-kyoti.md) on or off |
| **PTN + TRACK** | [reloads](reference/manual/sequencer/reload-from-project.md) that track's sequence from the saved project |
| **BANK + TRACK** | reloads that track's sequence, machine, effects and scene locks |
| **PTN + BANK + trig** | reloads that pattern and its Part |
| **PAGE**, held alone | plays [FILL](reference/manual/sequencer/onehandfill.md) |
| **FUNC**, pressed twice | switches between global and [pattern mutes](reference/manual/sequencer/pattern-mute.md), once it is on in BRAIN |
| **TRACK**, held about 1 s | [Morph](reference/manual/parts/morph.md) on or off, on an armed track |
| **TRACK + DOWN** | ends the Morph on scene A |

## Scenes and locks

| Keys | Does |
|---|---|
| **trig held**, turn a knob on an FX SETUP page | [locks that page-2 knob](reference/manual/parts/plocks-p2.md) on the step |
| **trig held**, press the knob or **FUNC** + turn it | removes that lock |
| **SCENE A** or **B held**, turn a knob on an FX SETUP page | [locks it in the scene](reference/manual/parts/scenes-p2.md) |
| **SCENE A** or **B held**, **FUNC** + turn the knob | removes that lock |
| **SCENE A** or **B + YES** | [makes the scene the Part's own sound](reference/manual/parts/apply-scene.md). The scene loses those locks |
| **SCENE A + SCENE B + YES** | does the same with the crossfader's blend |
| **SCENE A + SCENE B + trig** | saves the blend as a scene. It replaces the scene on that trig |
| **SCENE A** or **B held**, turn a knob on a MIDI track | [locks it in the scene](reference/manual/parts/midi-scenes.md) |

**FUNC + CUE** reloads the Part, which undoes **SCENE + YES** and every other
unsaved edit to the Part.

## Sampling

| Keys | Does |
|---|---|
| **TRACK + REC** | [mutes that track's recorder trigs](reference/manual/sampling/rec-trig-mute.md); again to unmute |
| **trig + BANK**, in grid recording | [opens that step's slice](reference/manual/sampling/lock-edit.md) in the audio editor |
| **MIDI**, in the audio editor (MKI) | [records SRC3](reference/manual/sampling/src3-key.md); again to stop |
| **FUNC + CUE**, in a name editor | [writes a random name](reference/manual/utilities/rnd-name.md) |

LAZY CHOP is in the audio editor's slice menu, and has
[its own keys](reference/manual/sampling/lazy-chop.md#while-chopping).

## In the TEMPO window

Octabam Bus only.

| Keys | Does |
|---|---|
| **LEFT / RIGHT** | picks DELAY or REVERB; on the sends page, the track |
| **UP / DOWN** | picks a setting; **A** or **B** changes it |
| **FUNC + REC** | copies both effects' settings |
| **FUNC + STOP** | pastes them; again to undo |
| **SCENE A** or **B held**, turn **A** or **B** | locks the setting in that scene |
| **SCENE A** or **B held**, press **A** or **B** | removes that lock |
