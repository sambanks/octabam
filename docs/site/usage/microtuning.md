MICROTUNING replaces equal-tempered pitch scaling on audio sample tracks (`STATIC`,
`FLEX`, and `PICKUP`) with pure Just Intonation, overtone-locked harmonic ratios,
traditional Arabic Maqam intervals, or non-octave scales. Choose the active
tuning and root note under **PROJ > BRAIN > SETTINGS**; changes take effect
immediately on playing audio without retriggering.

## Tunings

| TUNE | Scale structure | Musical character |
|---|---|---|
| 12-TET | 12 equal semitones per 2:1 octave (100.0 cents/step) | Stock equal temperament |
| 5-LIM JI | `1/1, 16/15, 9/8, 6/5, 5/4, 4/3, 45/32, 3/2, 8/5, 5/3, 9/5, 15/8` | Pure, beatless major (`4:5:6`) and minor (`10:12:15`) triads |
| 7-LIM HARM | `1/1, 15/14, 9/8, 7/6, 5/4, 4/3, 7/5, 3/2, 8/5, 5/3, 7/4, 15/8` | Strict 7-limit septimal consonances (`15/14`, `7/6`, `7/5`, `7/4`) with minimal beating roughness |
| PYTHAG | Pure `3:2` fifths chain (`701.96` cents) | Bright melodic thirds (`81/64`) and crystalline open fifths and fourths |
| MAQAM RAST | Neutral third `11/9` (~347 cents) and neutral seventh `11/6` (~1049 cents) | Classic Maqam Rast intervals mapped onto the major-scale degrees |
| MAQAM BAYT | Three-quarter-tone second `12/11` (~151 cents) and neutral sixth `18/11` (~853 cents) | Classic Maqam Bayati and Huseyni intervals mapped onto the minor-scale degrees |
| BOHLEN-PRC | 13 equal steps per `3:1` tritave (146.3 cents/step) | Non-octave odd-harmonic scale suited to hollow, clarinet-like and FM timbres |
| CARLOS ALP | 9 equal steps per pure `3:2` fifth (~78.0 cents/step) | Wendy Carlos's non-octave Alpha scale with near-pure thirds and exact fifths |

## Operation

Under **PROJ > BRAIN > SETTINGS**, two settings appear under the **MICROTUNING**
heading:

- **TUNE** selects the tuning table (`12-TET` is stock).
- **ROOT** (`C` to `B`, default `C`) sets the reference pitch class around which
  the tuning's intervals are built, assuming a C-tuned sample at `PTCH = 0`.

![BRAIN > SETTINGS: MICROTUNING with default ROOT C and TUNE 12-TET.](../../img/microtuning/settings.png)

The selected tuning retunes `PTCH` everywhere it acts on audio sample tracks:
the PLAYBACK knob, parameter locks, CHROMATIC trig keys, LFO pitch modulation,
crossfader scene morphing, and `TSTR = NORM` or `BEAT` pitch-shifted loops.

![BRAIN > SETTINGS: MICROTUNING set to ROOT D and TUNE 7-LIM HARM.](../../img/microtuning/active.png)

**Playing Maqam Rast and Bayati with scale quantization.** When paired with
[scales.md](scales.md) or [quantizer.md](quantizer.md), choosing Ionian (Major)
with **MAQAM RAST** places the neutral third and neutral seventh directly under
degrees 3 and 7, while choosing Aeolian (Natural Minor) or Dorian with **MAQAM
BAYT** places Bayati's three-quarter-tone second on degree 2.

**Playing the Bohlen–Pierce tritave.** In **BOHLEN-PRC** with **ROOT** set to
`C`, `PTCH = 0` (`TRIG 13` in the default CHROMATIC keyboard position) remains
`1.0x` unison, and 13 semitone steps span a `3:1` tritave (`3.0x` frequency). On
the default 16-key CHROMATIC keyboard (`TRIG 1` at `-12` semitones through
`TRIG 16` at `+3` semitones), `TRIG 1` to `TRIG 14` plays one complete 13-step
`3:1` tritave. Choosing a different **ROOT** anchors that root's semitone step
to its 12-TET reference pitch and measures Bohlen–Pierce steps from there, which
shifts the pitch at `PTCH = 0`.

## Limits

- Sample playback speed on the Octatrack cannot exceed `2.0x` (one octave above
  a sample's native rate). In **BOHLEN-PRC** or high **ROOT** settings, upper
  `PTCH` positions whose ratio reaches `2.0x` (above `+8` steps at `ROOT = C`)
  clamp at `2.0x`; full 13-step `3:1` tritaves are available from `-12` to `+1`
  steps through `-5` to `+8` steps.
- Only sample-playback audio machines (`STATIC`, `FLEX`, and `PICKUP`) are
  retuned. MIDI tracks send standard MIDI note numbers, and internal synthesizer
  machines keep their own pitch curves.
