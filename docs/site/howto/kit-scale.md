# Put a Kit in one scale

This page gives a Kit a scale, so that every track you play stays in it, and
takes the drum tracks off it. It works on octabam, octabam-verbs and
octabam-bus.

## 1. Choose the scale

1. Press **FUNC + PART** (MKI: **FUNC + MIDI**, then **FUNC + BANK**). EDIT KIT
   opens.
2. Turn **A** (KEY) to the tonic, for example **D**.
3. Turn **B** (SCAL) to the scale, or push **B** to choose it from a list by
   family.
4. Press **NO** to close.

![EDIT KIT: the Kit's scale beside the list.](../img/kits/scale.png)

The scale is on every track of the Kit from the next key you press.

## 2. Take the drums off it

A track that plays in the scale moves the notes you play onto it. That is
wrong for a drum loop or a kick you tune by ear.

1. Press the track's key, then **FUNC + AMP**. AMP SETUP opens.
2. On a FLEX or STATIC track press **DOWN** to **SCALE**. On a WAVE, CX OSC or
   OCTA-303 track press **DOWN** to **CHORD**.
3. Turn **D** (SCAL) from **KIT** to **OFF**.
4. Press **NO** to close.

On a MIDI track the same setting is in NOTE SETUP (**FUNC + SRC**), on the
CHORD row.

## 3. Play in it

Hold the track's key and choose **CHROMATIC** in the trig-mode list (**FUNC +
DOWN**). The trig keys light the scale: the tonic yellow, its other notes red.
A key outside the scale plays the nearest note in it.

## 4. Save it with the Kit

Press **FUNC + PART**, then **YES** on **SAVE ALL**. Every Kit in the bank is
saved, with its scale. The scale changes with the Kit when a pattern plays
another one.

## Good to know

- Notes already on steps stay where they are when you change the scale, on a
  Kit or track that starts new. Notes you play afterwards follow it.
- On a MIDI track, **HARM** ON makes the placed notes move with the scale. See
  [Make MIDI tracks work together](midi-tracks.md).

Next: [play chords and arps on WAVE, CX OSC and OCTA-303](machine-chords-arps.md),
or [chords on a MIDI track](midi-chords-scales.md).
