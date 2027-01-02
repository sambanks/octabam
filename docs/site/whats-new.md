# What's New

What changed for a player in each release since v0.7. Your build shows its
version under **SYSTEM STATUS → OS VERSION**. To update,
[build and install](web-builder.md) again.

## v0.8.3

One fix, to [CHARACTER](reference/manual/effects/character.md)'s FOLD.

- **FOLD folds quiet tracks as much as loud ones**, from the first step of the knob. Before,
  it followed the track's level, so at the default AMP VOL it did little until near the top.

!!! warning "Kits that use FOLD sound different"
    They sound more folded. Turn FOLD down if it's too much. With FOLD at 0 nothing changes.

## v0.8.2

Three more effects in Octabam Verbs, simpler sends in Octabam Bus, and fixes.

- **Octabam Verbs has [LOFI2](reference/manual/effects/lofi2.md),
  [TUNED COMB](reference/manual/effects/tuned-comb.md) and
  [ROLLOFF](reference/manual/effects/rolloff.md)** on FX1 and FX2. Each loads when a
  track first uses it, and four different loaded effects can run at once.
- **Octabam Bus has one send per track.** The [sends page](reference/manual/bus/tempo-bus.md)
  (TEMPO twice) and SEND's own knobs are the same DEL and REV. LEFT and RIGHT pick the
  track. TAP on POST now makes SEND follow the track's level and mute.
- **CHARACTER:** COMP stays down on loud sounds, FOLD no longer turns the sound down, and
  KEY follows the track you pick in Octabam Bus too.
- **Scene locks on page 2:** hold a scene and press a knob in FX1 or FX2 SETUP to clear
  its lock ([how it works](reference/manual/parts/scenes-p2.md)).
- **Copying a pattern with its [kit](reference/manual/parts/kits.md)** (PTN + FUNC + RIGHT)
  numbers the copy: KICK1 becomes KICK2, or the next free number.
- **Copying an OCTA-303 or WAVE track's SRC page** copies the machine too. AMP and LFO
  start from that machine's defaults.
- **VIBRATO** in Octabam Verbs shows Hz, cents and degrees, and uses less of the audio
  processor.
- **Less work for the main processor** with USB audio on MAIN and CUE.

!!! warning "Some kits sound different"
    CHARACTER changes with COMP on loud sounds or FOLD up. In Octabam Bus, SEND
    with TAP on POST is about 3 dB quieter in the delay and reverb at the default track
    level. Set TAP to PRE for the old sound.

## v0.8.1

Two fixes for v0.8.

- **Browsing the machine list no longer changes the sound.** In SRC SETUP, the
  OCTA-303, WAVE and CX OSC knobs edit a machine only on a track that uses it.
- **MIDI SCENES keeps up with the crossfader.** After a fast move, a
  synth on a DIN cable no longer trails behind, and neither do its notes
  ([how it sends](reference/manual/parts/midi-scenes.md)).
- **Less work for the main processor** while samples play.

## v0.8

Scales, chords and arps have one place each, and WAVE, CX OSC and OCTA-303 tracks
get a chord and an arp of their own.

- **One scale for each Kit.** Press FUNC + PART (MKI: FUNC + MIDI, then FUNC +
  BANK) for EDIT KIT, which was SAVE KIT, and set KEY and SCAL. Every track plays
  in it until you take it off ([how to](howto/kit-scale.md)).
- **16 saved chords for each Kit.** Press RIGHT in EDIT KIT for CHORD FACTORY, and
  YES to fill all 16 from the scale.
- **Chords and arps on WAVE, CX OSC and OCTA-303.** Press FUNC + AMP for the CHORD
  and ARP rows ([how to](howto/machine-chords-arps.md)).
- **MIDI tracks** can play chords from one key
  ([how to](howto/midi-chords-scales.md)), move their notes with the scale (HARM),
  and follow another track's notes ([how to](howto/midi-tracks.md)).
- **LFOs:** [twelve more waveforms](reference/manual/sequencer/lfo-waves.md), and a
  [start phase and smoothing](reference/manual/sequencer/lfo-phase-smooth.md) for
  each LFO. Press LFO twice.
- **WAVE and OCTA-303** play MIDI notes in semitones. WAVE's CHROMATIC keys start
  from TUNE, where they used to start from C.
- **Moved:** the scale window was on FUNC + encoder F, and the chords page on a
  second press of SRC. Both are in EDIT KIT.
- **Removed:** MIDI LOOPBACK. MIDI tracks no longer play or control the audio
  tracks from inside the Octatrack.
- **Fixes:** LOAD KIT brings back the Kit's scale. A recording that is still
  running can be viewed and saved with another track selected.

!!! warning "Back up your projects first"
    v0.7.4 and earlier show no Kits for a project made in v0.8, or saved in it with
    chord or arp settings. If you open one there, choose KEEP FILE: the Kits are
    there again in v0.8. START FRESH replaces them.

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
