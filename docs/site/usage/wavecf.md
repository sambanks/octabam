**WAVE** is a 4-voice wavetable synthesizer machine, available per track, that
needs no sample and replaces no stock effect. It plays eight waveforms (sine,
triangle, saw, square, and four pulse widths) with a position knob that morphs
smoothly between adjacent tables, and can play chords of up to four notes from
one trigger. It has no built-in filter, instead feeding directly into the
Octatrack's AMP page and track effects.

## Limit

A Part supports at most two synth machines in total across WAVE,
[OCTA-303](octa303.md) and, where installed, [SAWWW](sawww.md),
[BLKPYRAMD](blackpyramids-303.md) and [GRANULAR](granular.md). Selecting a third shows `MACHINE LIMIT` and reverts
the track to a plain FLEX machine. Pasting a track, a Part or a WAVE SRC page
(or undoing a paste) that would bring a third is refused the same way: nothing
is pasted and the clipboard is kept. Loading a project with more than two
converts the extra tracks to FLEX. Each playing machine takes a significant
share of processor time, and running more than two causes the front panel to
stop responding even while audio continues to play. [DRUMMER](drummer.md) and ANALOG BD tracks are not counted. On a track without an active WAVE voice, WAVE checks the
machine assignment only when a voice starts.

WAVE is in Octabam, Octabam Verbs and Octabam Bus. On an image without it, a WAVE track plays as FLEX. If that image has
VARISPEED, a track with COMP at 4 opens on VARI and its TUNE is reset
([VARISPEED](varispeed.md#notes)).

## Access

Double-tap a [TRACK] key to open the machine list, select **WAVE** (listed
below OCTA-303 when both are installed; scroll down to reach it), and press
[YES]. [FUNC] + [SRC] opens the same menu; on a track with an assigned sample,
it shows the sample list first and you can press [LEFT] to reach the machine
list. Double-tapping [TRACK] on a WAVE track opens the machine list on WAVE,
not the FLEX slot list, and the side columns mark the track **W** where a FLEX
track shows F. A new WAVE track starts with TUNE C3, FRAM 0, CHRD MAJ, VOIC 3, SPRD 0,
and GLID 0, and its AMP page initialized to ATK 0, HOLD 40, and REL 56 (unlike
stock tracks, whose default AMP settings hold indefinitely). Pressing [STOP]
while the sequencer plays ends every WAVE note immediately regardless of the AMP
settings. A note played from a key with the sequencer stopped keeps to its AMP
settings; [STOP] [STOP] ends it.

MIDI notes on the track's channel play it in semitones, from an external keyboard or a MIDI track on that channel, arp included: note 84 plays the track at its TUNE, every note on the channel plays (stock's note functions such as sample trigs and mutes do not run for it), and a note past C1–C5 moves by octaves into that range. This needs CX OSC in the image, as in octabam, octabam-bus and octabam-verbs.

Changing a track to or from WAVE starts it fresh, as a new track: its SRC, SRC SETUP, AMP, AMP
SETUP, LFO and LFO SETUP values go to their defaults, so a track set back to FLEX never keeps WAVE's
knob values. FX1, FX2 and trig locks are kept. Choosing WAVE again on a WAVE track keeps its settings.

Copying a WAVE track's SRC page copies the machine, as a stock machine's page does. Pasted onto another track, it makes that track a WAVE track with the copied values. Its AMP and LFO pages get WAVE's starting values, as choosing WAVE from the list does. Another machine's SRC page pasted onto a WAVE track makes it that machine. An undo puts the page and the machine back, and AMP and LFO start again from that machine's starting values; an undo that would bring a third machine into the Part shows `MACHINE LIMIT` and changes nothing.

Where WAVE shares the machine list with DRUMMER, ANALOG BD, GRANULAR or
BLKPYRAMD, each machine keeps its own knobs instead: a track switched from WAVE
to FLEX and back finds WAVE's SRC and SRC SETUP values as you left them, and FLEX's
too. The track remembers the last added machine it left. AMP, AMP SETUP, LFO
and LFO SETUP still go to their defaults.

In SRC SETUP, the knobs edit WAVE only when the track is a WAVE track. While you browse the machine
list they do nothing on the WAVE row of another track, or on another machine's row of a WAVE track, so
browsing never changes the sound. Press [YES] to choose the machine first.

## Controls

| Page | Knob | What it does |
|---|---|---|
| SRC | TUNE | the note, C1–C5 by name; in CHROMATIC, TRIG 13 plays TUNE and each key a semitone from it, and FUNC + LEFT / RIGHT moves the keys an octave (SCALE QUANTIZER's −4 to +4 octave when it is in the image) |
| SRC | FRAM | position in the table: sine, triangle, saw, square, pulses 1/4, 1/8, 1/16, 1/32; between two positions it morphs |
| SRC | CHRD | one of 32 chord shapes: UNI OCT PWR MAJ MIN SUS2 SUS4 DIM AUG MAJ7 MIN7 DOM7 DIM7 M7B5 MAJ6 MIN6 ADD9 MADD9 ADD11 QRT 5TH OPEN SPRD LYD DOR MIX PNT PNTM 6/9 M9 M6/9 STCK; then SL1–SL16, the Kit's [saved chords](chords.md) (below); then TRCK, the track's own chord from [AMP SETUP](machine-arp.md#chord), where a new WAVE track starts |
| SRC | VOIC | 1–4: how many notes of the chord sound |
| SRC | SPRD | voicing spread: 0 close; each step of 32 lifts the next upper note of the chord an octave (chord mode) |
| SRC | GLID | pitch glide: 0 about 3 ms, up to about a quarter of a second |

| SETUP | VIBR | vibrato depth, up to ±2 semitones |
| SETUP | VRAT | vibrato rate, 0.14 Hz to 65 Hz |
| SETUP | OCT | −1, 0 or +1 octave |
| SETUP | DETN | detune spread between the chord's voices, centred: a chord thickens, one note is untouched (up to ±26 cents on four voices) |
| SETUP | COMP | 0 off; above it, a drive into a soft clip (saturation) with makeup |
| SETUP | MODE | CHORD: a trig plays the chord and replaces the last. POLY: each trig takes the next of the VOIC voices and plays one note; older notes keep sounding until the AMP page closes them |

## CHORDS FACTORY's chords

Past STCK, CHRD goes on to **SL1** to **SL16**: the Kit's 16 saved chords from
[CHORDS FACTORY](chords.md). WAVE then plays that chord
with TUNE as its bass note, keeping the chord's own spacing, on as many voices
as the chord has notes. VOIC and SPRD play no part. An empty one plays the
bass alone. CHRD can be locked per step, so a pattern can step through a
progression. CHORDS' trig mode works on a WAVE track too (see
[Playing the saved chords](chords.md#playing-the-saved-chords)).

Press FUNC + AMP for the track's own chord and its arp: see
[chord and arp](machine-arp.md).

If the Kit has a [scale](scales.md) and the track plays in it, every note of WAVE's own chords
quantizes to the nearest scale tone; ties round down, so a major chord in a
minor scale becomes minor. CHORDS FACTORY's chords play as written. The AMP page (ATK, HOLD, REL) shapes how long each
note sounds. On the LFO SETUP page, WAVE destinations still display the stock
FLEX labels (PTCH, STRT, LEN, RATE, RTRG, RTIM), though they modulate the six
SRC knobs listed above.

## Checked
