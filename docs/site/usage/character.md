CHARACTER is a channel strip effect that processes audio in the order fold, texture, saturate, tilt, compress, width, and mix, placing distortion before dynamics. At its default settings, the signal passes through unchanged.

## Access

Press FX1 or FX2 on a track; CHARACTER appears in the effect chooser alongside the stock effects.

## Operation

- SAT on page 2 selects the saturation model: TAPE, TUBE, or INFL. DRV controls saturation drive and adds up to +12 dB of input gain at 127 on top of each model's transfer curve.
- FOLD controls the wavefolder, introducing stronger overtones as you turn it up. It folds a quiet track as much as a loud one, from the first step of the knob. The level stays close to the input's, so a loud track stays loud and a decaying note still decays.
- TXTR on page 2 adds lo-fi texture after the wavefolder: turning it up lowers the bit depth from 16 to about 4 bits and holds each sample for longer, up to 31 samples. 0 turns it off. It uses the most DSP between 1 and 50.
- COMP compresses the signal after the distortion stage. Reduction starts at about -15 dBFS, is at its deepest from about -9 dBFS and stays there for anything louder. In Octabam Bus, T8 uses a slower, soft-knee glue response; every other track, and T8 in the other remixes, uses a faster one. There is no knob to switch between them.
- KEY on page 2 selects the compressor's sidechain key. SELF uses the track's own input; T1–T8 duck this track from another track's level, taken before that track's effects. KLVL sets how hard the key drives the compressor: turn it up for a quiet key. In Octabam Bus, T8 ignores KEY.
- TONE tilts the tonal balance: 0 (center) is flat, positive values brighten the signal, and negative values darken it.
- WDTH adjusts stereo width: 0 leaves stereo unchanged, −64 sums to mono, and +63 doubles the side signal. MIX at 127 is 100% wet.
- With CHARACTER loaded on all eight tracks, DSP load sits at about 36% at default settings and rises to about 68% at maximum settings with TXTR off (compared to about 31% for an empty project). TXTR adds to that, most between 1 and 50: about 81% with everything else at maximum, and about 58% with everything else at default. Tracks 1–4 share one DSP core and tracks 5–8 the other, so what you add on the other FX slots of the same four tracks counts on top. Exceeding 100% stalls the unit until you power-cycle it.
- Opening and saving a project in an OCTABAM release without TXTR can reset the knob, so check it when you come back.

## Parameters

| Page | Knob | Range | Default | What it does |
|---|---|---|---|---|
| 1 | DRV | 0–127 | 0 | Saturation drive; 0 bypasses the stage |
| 1 | FOLD | 0–127 | 0 | Wavefolder amount |
| 1 | WDTH | bipolar | 64 | Mid/side width: 64 unchanged, 0 mono, 127 double sides |
| 1 | COMP | 0–127 | 0 | Compression amount; 0 bypasses the stage |
| 1 | TONE | bipolar | 64 | Tilt EQ: +3.5 dB above and -6 dB below 1.2 kHz at 127, mirrored at 0; 64 is flat |
| 1 | MIX | 0–127 | 127 | Dry/wet blend |
| 2 | SAT | TAPE / TUBE / INFL | — | Saturation model |
| 2 | KEY | SELF / T1–T8 | — | Compressor key: this track's input, or another track's level. In `octabam-bus`, T8 always uses its own input |
| 2 | KLVL | 0–127 | 64 | Scales the keyed track's level; 64 is unity |
| 2 | TXTR | 0–127 | 0 | Texture: bit reduction and sample hold; 0 bypasses the stage |
