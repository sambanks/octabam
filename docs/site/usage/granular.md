Play a FLEX sample as a cloud of four overlapping grains.

## Access

Name a stereo or mono 16- or 24-bit sample so its file name begins `GRAN` (for example `GRAN-PAD.wav`), load it into a FLEX slot, and play it on a FLEX track. The track's playback page becomes GRANULAR. The standard `octabam` and `octabam-bus` selections are unchanged; optional test presets are `granular`, `granular-octabam` (replacing OCTA303, WAVE CF and CX OSC), and `granular-bus` (replacing OCTA303 and CX OSC). It cannot share an image with SYNTH MACHINE, OCTA303, WAVE CF, SAWWW, BLACKPYRAMIDS_303, ANALOG BD, CX OSC or USB MIDI TRACKS.

## Operation

| knob | does |
|---|---|
| PTCH | Stock FLEX pitch, -12 to +12 semitones; one octave is exactly half/double the grain rate |
| SCAN | Initial scan position at the next trigger |
| SIZE | Grain length, 64 to 8192 samples (about 1.45 to 185.76 ms at 44.1 kHz) |
| SPEED | Forward scan rate; 0 frozen, 64 unity, 127 about 1.98x |
| DENS | One to four overlapping grains |
| SCAT | Random start offset, up to one eighth of sample length either side |

A trig restarts the scan. Grains keep starting while the FLEX voice plays; those already started finish after it stops, with a tail bounded by 8192 samples plus transport latency. Parameter locks, scenes and LFOs drive the same six controls through the FLEX playback record. SCAN applies at the next trig, and PTCH/SCAT apply to newly spawned grains rather than retuning those already playing.

An existing FLEX Part retains its stock control bytes when a GRAN sample is selected; renaming a sample does not stamp new defaults. A useful starting point is raw `PTCH 64, SCAN 0, SIZE 48, SPEED 64, DENS 80, SCAT 0`. Normal samples use the stock FLEX meanings for those same bytes.

Use overlap for smoother clouds: one-grain, frozen or scattered playback can expose grain boundaries.

## Limits

- Four grains per track, read from the already loaded FLEX pool; live recorder-buffer and STATIC streaming are not supported.
- Mono and stereo 16- and 24-bit pool layouts are accepted; interpolation uses signed 16-bit precision.
- The source window is the first 16,777,215 frames (about 6 minutes 20 seconds at 44.1 kHz); longer samples are cropped to that window.
- Each active grain track adds ColdFire rendering cost on top of the stock FLEX voice; heavy multi-track maximum-density clouds share the frame budget with other ColdFire modules.
