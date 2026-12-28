# `scene-rest` — SCENE REST

Frees ColdFire time every frame. The crossfader's maths runs only on the
parameters your scenes lock, not on every parameter of every track.
Nothing on the panel changes, and nothing you hear changes.

`Kind.CF_PATCH`: four detours into the frame interrupt, no setting.

## What you hear

Nothing different. A parameter locked in a scene still morphs with the
crossfader, from scene A's value to scene B's, exactly as in stock. A
parameter no scene locks keeps the track's value, as it always did.

## How it works

Every frame the frame builder mixes 30 parameters on each of the eight
audio tracks between scene A and scene B
([MIDI_SCENES.md](../../docs/firmware/MIDI_SCENES.md) section 3). A side
with no lock stands for the track's own value, and the two weights add up
to one. So a parameter with no lock on either side is multiplied, added
and rounded back to the value it had.

`rest.s` reads a track's scene bytes in one pass. When none of them is a
lock it goes on to the next track. Otherwise it takes the parameters two at
a time: a pair with no lock is passed over, a pair locked throughout is
mixed in one go, and any other pair is mixed one parameter at a time. The
multiplies are stock's. Stock has
three copies of the loop, and each has its detour:

| entry | when | site |
|---|---|---|
| `sr_morph` | both scenes on | `0x4000ce42` |
| `sr_bonly` | scene A muted | `0x4000cc96` |
| `sr_aonly` | scene B muted | `0x4000cd7a` |

With no scene locks the loops take about 350 instructions a frame, where
stock takes about 2,270.

The fourth detour, `sr_part` (`0x4000c0b4`), is the copy a track's first
trig makes after its Part has changed: the track's values, its setup bytes
and its rows of the two scenes. Stock works out both scene rows' addresses
again for each of the 64 bytes. `sr_part` works them out once and copies
the same bytes in about 250 instructions, not 1,230. With eight tracks
starting together in a new Part, that is about 7,900 fewer in one frame.

## Limits

- Two scenes that lock every parameter on all eight tracks cost about 200
  instructions a frame less than stock. The case that costs more than stock
  is locks scattered so that neighbouring parameters differ, in more than
  about 4 in 10 of the pairs of neighbours, with both scenes on: up to about
  900 instructions a frame when every track is like that.

<!-- no-screen: The frame interrupt skips unlocked parameters without changing the scene editor or its display. -->
