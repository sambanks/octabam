With this module, muting a track that a [side-chain compressor](sidechain-compressor.md)
uses as its **KEY** stops it ducking. On stock firmware, and with the setting off, a
muted key keeps driving the compressor, because a mute cuts the track's output after
its effects while the side-chain listens before them.

## Access

BRAIN > SETTINGS > **SC MUTE KEY** > **MUTE STOPS**. It is off by default, and a
change takes effect at once.

## Operation

- With **MUTE STOPS** on, muting the KEY track fades its key out quickly: down by
  40 dB in about 25 ms. The compressor then releases at its own release time, as if
  the key had gone quiet.
- Unmuting brings the key straight back.
- A KEY track silenced by another track's solo counts as muted. A soloed KEY track
  keeps keying, even when it is muted too, matching how stock decides what is heard.
- A track's mute affects every COMPRESSOR that uses it as KEY, on FX1 or FX2.
- **MON** follows the key, so with the KEY track muted, MON plays silence.
- To duck from a sound you do not want to hear (a "ghost kick"), turn the KEY track's
  level down instead of muting it. The level does not affect the key.
- With [mute modes](mute-modes.md), a KEY track still mutes with OT's cut, so its
  effect tails stop with it.
