# What's New

What changed for a player in each release since v0.7. Your build shows its
version under **SYSTEM STATUS → OS VERSION**. To update,
[build and install](web-builder.md) again.

## v0.7.4

Heavy projects get more room again, and CHARACTER gets its texture knob back.

- **CHARACTER has TXTR again.** One knob on
  [page 2](reference/manual/effects/character.md) adds lo-fi texture: lower bit
  depth and held samples. 0 turns it off.
- **More effects at once.** MODULATION and CHARACTER use much less of the audio
  processor, and so does RESONATOR in Octabam Verbs. SHATTER, TRANSIENT and
  VIBRATO use a little less.
- **Less work for the main processor** from scenes, parameter locks and sample
  playback.
- **Octabam Bus** plays its delay and reverb at the same level every time you
  switch on. On some boots they were a little quieter.
- **Bus Reverb:** SHMR holds a note steady and on pitch, so a project with SHMR up
  sounds different.
- **Fixes:** a late MIDI clock tick over USB no longer makes the tempo jump. An FX2
  delay or reverb on track 4 no longer disturbs SHATTER.

!!! warning "Before you go back to an older version"
    Opening and saving a project in an older version can reset TXTR. Check the
    knob when you come back.

## v0.7.3

Heavy projects run out of room less often, and projects move between the three
remixes.

- **More effects at once.** VERBERATION and the bus delay and reverb use much
  less of the audio processor, with the same sound. SPECTRUM, MODULATION and
  CHARACTER use a little less.
- **Projects move between remixes.** Kits load in all three, and a reverb the
  remix lacks becomes the nearest one it has
  ([what changes](choose-remix.md#moving-a-project-between-remixes)).
- **Fewer stops.** Fixes for playback pausing or stopping on external MIDI clock,
  in heavy projects, when effects load in a full project, and after USB DISK
  MODE.
- **Less work for the main processor** when patterns and samples start, and from
  parameter locks, LFOs, VARISPEED, CX OSC and USB audio.
- **Bus Reverb:** SHMR is a steady tone. It used to pulse, so a project with SHMR
  up sounds different.
- **Fixes:** pop-ups and meters keep redrawing after you tap the tempo and hold
  FUNC. A page-2 lock can be removed on a step that has a sample lock.

!!! warning "Before you go back to an older version"
    A Kit saved in Octabam Bus v0.7.3 with changed bus settings cannot be read by
    Octabam or Octabam Verbs v0.7.2 or earlier.

## v0.7.2

- **Part changes keep their trigs.** When a pattern change selects another Part,
  every track starts on the new Part's sounds. Before, a track could play the
  previous sample or miss its start.
- **Less work for the main processor** while a delay fades to silence.

## v0.7.1

- **A new Octabam Bus.** The delay and reverb run outside the tracks, every track
  has its own sends, and the bus can be controlled over MIDI. Press
  [TEMPO twice](reference/manual/bus/tempo-bus.md) for the sends page.
- **Less work for the main processor** when several VARISPEED tracks start
  together.
- **Fixes:** Kits survive SAVE TO NEW when a file name is long. FX knob locks work
  on a step with a sample lock. A muted scene no longer affects MIDI tracks. BRAIN
  menus keep redrawing after a template's screen.

## v0.7

- **Softer dropouts.** When the unit is overloaded, it repeats the last moment of
  sound instead of a loud burst.
- **Machines:** changing a track's machine starts it on that machine's defaults
  and keeps its effects. WAVE and CX OSC notes end when they should.
- **[SCOPE](reference/manual/utilities/scope.md)** is in all three remixes.

## Older releases

The [releases on GitHub](https://github.com/sambanks/octabam/releases) have the
full notes for every version.
