**OCTA-303** is a circuit-modelled Roland TB-303 synthesizer machine (one
voice per track). It requires no sample, replaces no stock effect, and is
based on the TB-303's circuit (Roland's service notes) and fitted to recordings of two real
TB-303s (Din Sync's x0xb0x reference set, tinyloops' accents, rolandclan's one-shots).

## Limit

A Part supports at most two OCTA-303 tracks (or two tracks total across
OCTA-303 and the other synth machines installed: [WAVE](wavecf.md),
[SAWWW](sawww.md), [BLKPYRAMD](blackpyramids-303.md) and
[GRANULAR](granular.md)). Choosing OCTA-303 for
a third track displays `MACHINE LIMIT` and assigns FLEX instead. Pasting a
track, a Part or an OCTA-303 SRC page (or undoing a paste) that would bring a third
is refused the same way: nothing is pasted and the clipboard is kept. If a
loaded project has more than two, the extra tracks load as FLEX. Each playing voice uses a large share of the CPU,
and running more than two causes the front panel to stop responding while
audio keeps playing. On a track without an active OCTA-303 voice,
OCTA-303 checks the machine assignment only when a voice starts.

On an image without OCTA-303, an OCTA-303 track plays as FLEX. If that image
has VARISPEED, a track with DRIV at 4 opens on VARI and its TUNE is reset
([VARISPEED](varispeed.md#notes)).

## Access

Double-tap [TRACK] to open the machine list, select **OCTA-303** (below
PICKUP, or below ANALOG BD when [Analog BD](analog-bassdrum.md) is also
installed, with the list scrolling to it), and press [YES]. [FUNC] + [SRC]
opens the same list; on a track with a sample it opens the sample list first,
and pressing [LEFT] switches to the machine list. Double-tapping [TRACK] on an
OCTA-303 track opens the machine list on OCTA-303, not the FLEX slot list, and
the side columns mark the track **O** where a FLEX track shows F. A new
OCTA-303 track starts
with TUNE at C3, CUT/RES/ENV/DEC at 64, and ACC at 0.

Changing a track to or from OCTA-303 starts it fresh, as a new track: its SRC, SRC SETUP, AMP, AMP
SETUP, LFO and LFO SETUP values go to their defaults, so a track set back to FLEX never keeps OCTA-303's
knob values. FX1, FX2 and trig locks are kept. Choosing OCTA-303 again on a OCTA-303 track keeps its settings.

Copying an OCTA-303 track's SRC page copies the machine, as a stock machine's page does. Pasted onto another track, it makes that track an OCTA-303 track with the copied values. Its AMP and LFO pages get OCTA-303's starting values, as choosing OCTA-303 from the list does. Another machine's SRC page pasted onto an OCTA-303 track makes it that machine. An undo puts the page and the machine back, and AMP and LFO start again from that machine's starting values; an undo that would bring a third machine into the Part shows `MACHINE LIMIT` and changes nothing.

Where OCTA-303 shares the machine list with DRUMMER, ANALOG BD, GRANULAR or
BLKPYRAMD, each machine keeps its own knobs instead: a track switched from OCTA-303
to FLEX and back finds OCTA-303's SRC and SRC SETUP values as you left them, and FLEX's
too. The track remembers the last added machine it left. AMP, AMP SETUP, LFO
and LFO SETUP still go to their defaults.

In SRC SETUP, the knobs edit OCTA-303 only when the track is an OCTA-303 track. While you browse the machine
list they do nothing on the OCTA-303 row of another track, or on another machine's row of an OCTA-303 track, so
browsing never changes the sound. Press [YES] to choose the machine first.

![SRC SETUP with OCTA-303: WAVE, GATE, FINE, SLID, DRIV, ACCV.](../../img/octa303/setup.png)

## Controls

![OCTA-303 source controls: TUNE, CUT, RES, ENV, DEC, ACC.](../../img/octa303/source.png)

| Page | Knob | What it does |
|---|---|---|
| SRC | TUNE | note pitch, C1–C5 by name |
| SRC | CUT | filter cutoff (TB-303 CUTOFF FREQ law) |
| SRC | RES | filter resonance |
| SRC | ENV | envelope modulation depth |
| SRC | DEC | decay time, ~0.16–2.5 s |
| SRC | ACC | accent amount, applied on steps with an ACC lock |
| SETUP | WAVE | SAW, SQR, SAW+D, SQR+D, RSAW, RSQR, RSAWD, RSQRD (+D adds a distortion pedal after the VCA; R: the filter as Roland's factory trims it, +0.575 octave; without R, Din Sync's 303) |
| SETUP | GATE | OFF lets the AMP page shape the note; 303 uses the TB-303 gate (3.5 of 6 clocks), tied into slides |
| SETUP | FINE | fine tune, ±½ semitone |
| SETUP | SLID | slide time (0 matches the TB-303) |
| SETUP | DRIV | the 303's VOLUME turned past the recording's level: up to +10 dB into the output mixer's soft saturation (0 = as recorded) |
| SETUP | ACCV | accent loudness (64 = the 303's own, from its circuit) |

## Playing it

- **Accent:** parameter-lock ACC on the steps you want accented; the ACC knob
  sets the accent amount. The accent and the filter envelope follow the TB-303's circuit: accents in a row
  build up as on the 303 (C13 keeps some charge).
- **Slide:** place a trigless trig or trigless lock ([FUNC] + [TRIG]) on the
  next step. As soon as you place it, it copies the note from the previous
  trig or slide as its TUNE lock, tying the note as on a TB-303. Hold the step
  and turn TUNE to slide to a different pitch. A step that already has a TUNE
  lock keeps its existing pitch.
- **Octave up / down** (like the TB-303's UP and DOWN): in GRID RECORDING,
  hold one or more trigs and press [UP] or [DOWN] to shift each held step's
  TUNE by an octave. Steps without a TUNE lock start from the track's TUNE, and
  notes outside C1–C5 stay unchanged. The screen shows the resulting note (for
  example, `C4 +OCT`). On other tracks, [TRIG] + [UP] / [DOWN] still opens the
  sample list as on stock firmware.
- **LFOs:** LFO SETUP lists destinations using OCTA-303's parameter names
  (TUNE, CUT, RES, ENV, DEC, ACC).
- The chromatic keys play semitones, and AMP, FX1, FX2, LFOs, scenes, and
  p-locks work as on any track.
- MIDI notes on the track's channel play it in semitones, from an external keyboard or a MIDI track on that channel, arp included: note 84 plays the track at its TUNE, every note on the channel plays (stock's note functions such as sample trigs and mutes do not run for it), and a note past C1–C5 moves by octaves into that range. This needs CX OSC in the image, as in octabam, octabam-bus and octabam-verbs.
- When SCALE QUANTIZER is also installed and a scale is on, the chromatic keys
  snap to the scale (the nearest note, rounding down on a tie) and key 1 plays
  the root. With [SCALES](scales.md), the scale is the Kit's.
- Press [FUNC]+[AMP] for the track's chord and its arp: [chord and arp](machine-arp.md).
