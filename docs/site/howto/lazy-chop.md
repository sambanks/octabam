# Chop a break with Lazy Chop

This page chops a drum loop by ear, puts the slices on steps, and fixes a slice
that starts in the wrong place. Then it does the same to a recording while it
is being made. It works on octabam, octabam-verbs and octabam-bus.

You need a loop on a FLEX track. Any sample works, up to 64 slices.

## 1. Open it

1. Hold the track's key and press **BANK**. The audio editor opens on its
   sample.
2. Press **AMP** for the SLICE page.
3. Press **FUNC + BANK**, then **YES** on **LAZY CHOP**, the first row.

![The SLICE menu, with LAZY CHOP at the top.](../img/lazy-chop/menu.png)

The message should say `LAZY CHOP: STUDIO`. If it says `LIVE`, press **CUE**.

## 2. Tap the cuts

1. Press **TRIG 1**. The loop plays, and slice 1 starts there.
2. Press **TRIG 2** on the next hit, then **TRIG 3**, and so on. Each press ends
   one slice and starts the next. The green key is the one to press next.
3. After **TRIG 16** the keys start again at **TRIG 1**, for slice 17.

Missed one? Hold the last red key for about a second and that cut is gone. Press
the green key to play from the slice before it, then press it again on the hit.

A short press on any red key plays its slice.

If the slices click, press **PAGE** (MKI: **SCALE**) for `ZERO SNAP ON` before
you cut. Each cut then moves to the nearest point where the wave crosses zero.

## 3. Keep them

Press **YES**. The screen shows how many slices you made, then the tempo they
suggest, with the other likely one in brackets. Press any key to clear it. That key also
does its usual job, so **NO** closes the editor too.

![The tempo Lazy Chop works out from the cuts.](../img/lazy-chop/tempo.png)

**NO** instead of **YES** puts back the slices you had before.

![The loop, cut into slices.](../img/lazy-chop/slices.png)

## 4. Play the slices

1. Press **SRC** twice for SRC SETUP and turn **B** (SLIC) to **ON**. Press
   **NO** to close it.
2. Hold **FUNC** and press **DOWN** until **SLICES** is chosen.
3. Play the trig keys. To record what you play, hold **REC** and press **PLAY**
   first.

To place them by hand, turn on grid recording (**REC**), hold a trig and turn
**B** (STRT) to pick its slice.

To run through the slices in order, place your trigs first. Then open the SLICE
menu again, choose **CREATE LINEAR LOCKS** and press **YES** twice. The first
trig gets slice 1, the second slice 2, and so on. CREATE RANDOM LOCKS shuffles
them.

## 5. Fix one slice

When a step sounds late or catches the hit before it:

1. In grid recording, hold that step's trig and press **BANK**. The editor opens
   on the slice the step plays.
2. Keep holding the trig. Turn **A** to move the start and **C** to move the
   end. **F** zooms.
3. Let go, and press **NO** to close the editor.

![The slice that step 5 plays, open in the editor.](../img/lock-edit/slice.png)

Every step that uses the slice gets the fix.

## Chop while you record

1. Hold **REC AB** (MKII: **REC1**) and press **BANK**. The editor opens on the
   track's recording.
2. Open **LAZY CHOP** as before, and press **CUE** for `LIVE CHOP`.
3. Press **TRIG 1** to start recording, then a trig for each cut.
4. Press **YES** to stop the recording and keep the slices.

SAVE PROJECT asks whether to keep a new recording. Press **YES**, or it is gone
after a power cycle.

## Nothing happens

| what you see | why |
| --- | --- |
| Every trig plays the start of the loop | SLIC is OFF in SRC SETUP. |
| A key does not cut | it is not the next one. Press the green key. |
| The tempo is wrong | the cuts are not on a steady beat, or it is the number in brackets. Nothing is written to the sample. |
| Slice 1 starts a little late | timestretch is on. It needs a few milliseconds before the slice. Turn TSTR OFF if you don't need it. |

The full list of keys is in [Lazy Chop](../reference/manual/sampling/lazy-chop.md).
[Lock Edit](../reference/manual/sampling/lock-edit.md) has more on step 5.
