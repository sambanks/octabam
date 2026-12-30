# Change things live without stopping

This page covers four things to do while the sequencer runs: jump to another
pattern at once, give one track a different pattern, mute tracks in one pattern
only, and get back what you saved when it goes wrong. All of it works on octabam,
octabam-verbs and octabam-bus.

## Before you play

**Use SAVE PROJECT.** The last part of this page brings back what is on the card,
so save when the set sounds right.

## Jump to a pattern now

A pattern change normally waits for the pattern to end. Direct Jump makes it
happen on the next step.

1. Press **PTN + YES**. The screen shows `DIRECT JUMP ON`.
2. Hold **PTN** and press a trig key. The new pattern takes over on the next
   step. It comes in where it would have been had it been playing all along, so
   the beat holds.
3. Press **PTN + YES** again to go back to normal changes.

A sample that is still ringing keeps its sound until its track's next trig. That
makes quick jumps back and forth useful for fills.

Direct Jump is off each time you switch on.

## Give one track another pattern

Keep the drums going and move only the bass to its next part.

1. Hold the track's key, then hold **PTN**, and press a trig key. Hold the track
   key first.
2. The change comes in when that track reaches step 1. The other tracks carry on.

![Track 2 plays pattern A03.](../img/trackpatterns/track.png)

To bring the track back, do the same with the trig of the main pattern: the
screen shows `T2 FOLLOWS`. Any normal pattern change brings every track back.

The track keeps its own sound, because the Kit does not change. The patterns must
be in the same bank.

## Mute in one pattern only

Stock mutes apply to every pattern. With Pattern Mute a track can be silent in
the intro and playing in the drop, with no keys to press at the change.

1. Turn it on once: **PROJ > BRAIN > SETTINGS**, then **YES** on **ENABLED**
   under PATTERN MUTE.
2. Press **FUNC** twice. The screen shows `PATTERN MUTE`.
3. Mute tracks as usual, for example **FUNC** + a track key. These mutes belong to
   this pattern.
4. Press **FUNC** twice again for `GLOBAL MUTE`, which works on every pattern.

A track is silent if either one mutes it. If a track will not unmute, press
**FUNC** twice and look at the other one.

## Get it back

These keys reload what you last saved, while everything keeps playing:

| you want back | press |
| --- | --- |
| one track's trigs and locks | **PTN** + its track key |
| one track's trigs, locks, machine, effects and scene locks | **BANK** + its track key |
| the whole pattern and its sounds | **PTN + BANK** + the pattern's trig |
| the Kit's sounds only, as last saved in the Kit | **FUNC + CUE** |

The track or pattern comes back in time with the rest. So you can tear a track
apart on purpose, then bring it home with two keys.

!!! warning "Reloading drops your changes"
    There is no undo. Anything you recorded since the last SAVE PROJECT is lost
    on the tracks you reload.

## More on each

[Direct Jump](../reference/manual/sequencer/direct-jump-kyoti.md),
[Track Patterns](../reference/manual/sequencer/trackpatterns.md),
[Pattern Mute](../reference/manual/sequencer/pattern-mute.md) and
[Reload from Project](../reference/manual/sequencer/reload-from-project.md).
