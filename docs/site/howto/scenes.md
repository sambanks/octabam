# Get more from scenes

This page takes scenes further than stock: more knobs to lock, MIDI tracks on the
crossfader, a way to keep a fader position you like, and a crossfader that moves
by itself. It works on octabam, octabam-verbs and octabam-bus.

If scenes are new to you: hold **SCENE A** and turn a knob, then hold **SCENE B**
and turn the same knob the other way. The crossfader now moves between the two.

## Lock the second page of an effect

Stock scenes reach only the first page of FX1 and FX2.

1. Press **FX1** or **FX2** twice. The SETUP page opens.
2. Hold **SCENE A** or **SCENE B** and turn a knob.
3. To take the lock off, hold the scene and **FUNC**, and turn the knob.

![FX2 SETUP with scene A held.](../img/scenes-p2/lock.png)

A scene holds eight of these locks, across all its tracks. A mode or an on/off
setting does not fade: it switches in the middle of the crossfader.

## Put a MIDI track on the crossfader

1. Press **MIDI** and choose a track.
2. Hold a scene and turn a knob on any of its pages: a CC, the arp, an LFO.
3. Move the crossfader. The synth hears each CC as it changes.

To take a lock off, hold the scene and press the knob.

Audio and MIDI locks share the scene, so one move of the crossfader can open a
filter on the Octatrack and on a synth.

## Keep a crossfader position

You stop halfway and it sounds better than either end.

Hold **SCENE A** and **SCENE B**, and press a trig key.

![The blend, saved as a scene.](../img/apply-scene/blend.png)

That scene now holds the position you were at. It replaces what was there, so
pick a trig whose scene you don't need. To play it, hold **SCENE A** or
**SCENE B** and press the same trig, as you do for any scene.

## Make a scene the Kit's own sound

1. Save the Kit first: **FUNC + PART**, then **YES** (MKI: **FUNC + MIDI**,
   **FUNC + BANK**, then **YES**).
2. Hold **SCENE A** (or **SCENE B**) and press **YES**. The track you are on now
   sounds like that scene, wherever the crossfader is.

![Scene A, made the Kit's own sound.](../img/apply-scene/commit.png)

Hold both scene keys and press **YES** to do it with the crossfader's position.

The scene loses the locks you applied, which leaves it free for something new.
If you change your mind, **FUNC + CUE** goes back to the Kit as you saved it.
That is why you save first.

To do every audio track at once, set **TRACKS** to **ALL** in **PROJ > BRAIN >
SETTINGS**.

## Put a scene on one step

Turn on grid recording (**REC**), hold a trig and press **SCENE A**. That step
now locks everything scene A locks on that track, on page 1. The scene keeps its
locks.

## Let a track move by itself

Morph sweeps one track from scene A to scene B and back, in time, while the
crossfader stays with the others.

1. Hold the track's key and press **UP**. The MORPH window opens.
2. Turn **A** (STEPS) and **B** (x) for the length. 16 and 8 is 128 steps, there
   and back.
3. For a riser, turn **D** (RET) to **CUT**. It climbs for half that length, 64
   steps, then drops straight back to scene A.
4. Press **YES**. It starts on the next step.

![The MORPH window.](../img/morph/window.png)

To stop it, hold the track's key until the screen shows `MORPH OFF`. It finishes
its sweep and rests on scene A. Hold the key again to start it.

If the track then ignores the crossfader, move the crossfader all the way to
scene A once. The track picks it up from there without a jump.

## More on each

[Scenes on page 2](../reference/manual/parts/scenes-p2.md),
[MIDI Scenes](../reference/manual/parts/midi-scenes.md),
[Apply Scene](../reference/manual/parts/apply-scene.md) and
[Morph](../reference/manual/parts/morph.md).
