# Turn one pattern into a set with Kits

This page starts from one pattern you like and builds a second one from it, with
its own sounds. Repeat it and you have a set. It works on octabam, octabam-verbs
and octabam-bus.

A Kit is a saved Part with a name: machines, effects, levels, scenes, scale and
chords. Stock gives you four Parts in each bank. Kits give you 255 in each
project, and every pattern remembers which one it plays. When two patterns play
the same Kit, changing it changes both.

## 1. Name your first Kit

1. Press **FUNC + PART** (MKI: **FUNC + MIDI**, then **FUNC + BANK**). EDIT KIT
   opens.
2. Press **DOWN** to the Kit you are on. Its number and name are on the main
   screen, above the sample's name.
3. Press **YES**, type a name, and press **YES** again. **FUNC + CUE** writes a
   random name.

The Kit is saved with the sounds as they are now.

## 2. Copy the pattern and its Kit together

Hold **PTN**, then **FUNC**, and press **RIGHT**.

![The pattern and its Kit, copied.](../img/kits/copied.png)

This saves the Kit you were on, copies it and the pattern to the next empty
slots, and moves you to the copy. Whatever you change now, the first pattern
stays as it was.

If the Kit's name ends in a number, the copy gets the next one: the copy of
`KICK1` is `KICK2`, or `KICK3` if you already have a `KICK2`. Without a number,
the copy has the same name as the original. To give it its own, open EDIT KIT,
turn **LEVEL** to its number (push it in while you turn to go faster), and press
**YES**.

## 3. Change the sound

Swap a machine, change an effect, set new scenes. Then:

- **To keep it,** press **FUNC + PART**, then **YES** on **SAVE ALL**. This saves
  the Kits in the bank's four Parts. On the MKI, press **FUNC + MIDI**,
  **FUNC + BANK**, then **YES**.
- **To go back** to the last save, press **FUNC + CUE**. This drops every unsaved
  change to the Kit.

If you already have the new sound in a scene, hold **SCENE A** and press **YES**
to make it the new Kit's own sound. See [Get more from scenes](scenes.md#make-a-scene-the-kits-own-sound).

## 4. Try another Kit under the pattern

1. Press **PART** (MKI: **FUNC + MIDI**). LOAD KIT opens.
2. Choose a Kit and press **YES**. The pattern plays with the new sounds, and
   remembers them.
3. Don't like it? Open LOAD KIT again and choose **UNDO KIT**, the top row.

Save first if you have changes you want to keep.

A `*` marks a Kit that no pattern plays, so you can see which are spare.

## 5. Save the project

Use **SAVE PROJECT** at the end. It writes the patterns and the Kits to the card.

## Good to know

- A Kit does not hold samples, only the slot numbers. If you change the sample in
  a slot, every Kit that uses the slot changes.
- Trigs, parameter locks and track lengths belong to the pattern. The scale and
  the chords belong to the Kit.
- Two patterns can share a Kit. Load the same Kit on both, and save it once.

The full list of keys is in [Kits](../reference/manual/parts/kits.md).

Next: [change things live without stopping](live.md).
