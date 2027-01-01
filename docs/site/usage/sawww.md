**SAWWW** is a super saw synthesizer machine, available per track, that needs
no sample. Each note is seven saw waves, one in the centre and six detuned
around it, the sound of late-nineties trance leads and pads. One trigger can
play a chord of up to three notes. A filter follows the note, and the
Octatrack's AMP page and track effects come after it.

## Limit

A Part supports at most two synth machines in total across SAWWW, WAVE,
[OCTA-303](octa303.md) and, where installed, [BLKPYRAMD](blackpyramids-303.md)
and [GRANULAR](granular.md). Selecting a third shows `MACHINE LIMIT` and reverts
the track to a plain FLEX machine. Pasting a track, a Part or a SAWWW SRC page
(or undoing a paste) that would bring a third is refused the same way: nothing
is pasted and the clipboard is kept. Loading a project with more than two
converts the extra tracks to FLEX.

An image with SAWWW has no DJ EQ.

On an image without SAWWW, a SAWWW track plays as FLEX.

## Access

Double-tap a [TRACK] key to open the machine list, select **SAWWW** and press
[YES]. [FUNC] + [SRC] opens the same menu. Double-tapping [TRACK] on a SAWWW
track opens the machine list on SAWWW, and the side columns mark the track
**S** where a FLEX track shows F. A new SAWWW track starts with TUNE C3, DETN
50, MIX 100, CHRD MONO, FILT 64 and SPRD 0, and its AMP page set so that a
note ends (unlike stock tracks, whose default AMP settings hold indefinitely).
Pressing [STOP] while the sequencer plays ends every SAWWW note immediately.
A note played from a key with the sequencer stopped keeps to its AMP settings;
[STOP] [STOP] ends it.

Changing a track to or from SAWWW starts it fresh, as a new track: its SRC, SRC SETUP, AMP, AMP
SETUP, LFO and LFO SETUP values go to their defaults, so a track set back to FLEX never keeps SAWWW's
knob values. FX1, FX2 and trig locks are kept. Choosing SAWWW again on a SAWWW track keeps its settings.

Copying a SAWWW track's SRC page copies the machine, as a stock machine's page does. Pasted onto another track, it makes that track a SAWWW track with the copied values. Its AMP and LFO pages get SAWWW's starting values, as choosing SAWWW from the list does. Another machine's SRC page pasted onto a SAWWW track makes it that machine. An undo puts the page and the machine back, and AMP and LFO start again from that machine's starting values; an undo that would bring a third machine into the Part shows `MACHINE LIMIT` and changes nothing.

Where SAWWW shares the machine list with DRUMMER, ANALOG BD, GRANULAR or
BLKPYRAMD, each machine keeps its own knobs instead: a track switched from SAWWW
to FLEX and back finds SAWWW's SRC and SRC SETUP values as you left them, and FLEX's
too. The track remembers the last added machine it left. AMP, AMP SETUP, LFO
and LFO SETUP still go to their defaults.

In SRC SETUP, the knobs edit SAWWW only when the track is a SAWWW track. While you browse the machine
list they do nothing on the SAWWW row of another track, or on another machine's row of a SAWWW track, so
browsing never changes the sound. Press [YES] to choose the machine first.

## Controls

| Page | Knob | What it does |
|---|---|---|
| SRC | TUNE | the note, C1–C5 by name; the CHROMATIC keys play semitones |
| SRC | DETN | how far the six side saws are detuned: gentle up to half, wide in the last quarter |
| SRC | MIX | the side saws' level against the centre saw's |
| SRC | CHRD | one of 16 chords: MONO OCT 5TH MAJ MIN SUS2 SUS4 DIM AUG MAJ7 MIN7 PWR MAJ1 MIN1 SUB OCT2 |
| SRC | FILT | the filter's frequency, counted from the chord's lowest note. As a high-pass, 64 is on the note; as a low-pass, 0 is on the note and 127 is open |
| SRC | SPRD | opens the sound and lifts it: the side saws spread to their widest and the pitch rises to a fifth above at 127 |
| SETUP | GLID | each note slides from the one before: 0 off, 127 about a second and a half |
| SETUP | OCT | −2 to +2 octaves |
| SETUP | VIB | vibrato depth, up to a semitone each way |
| SETUP | VSPD | vibrato speed, up to 25 Hz |
| SETUP | PENV | each note starts above (+) or below (−) its pitch, up to two octaves, and falls to it in about a tenth of a second |
| SETUP | FTYP | HP or LP: the filter as a high-pass or a low-pass |

The AMP page (ATK, HOLD, REL) shapes how long each note sounds. With ATK above
0, a note triggered while the one before still sounds starts from silence;
keep ATK at 0 for legato lines. On the LFO SETUP page, the SRC destinations
are named TUNE DETN MIX CHRD FILT SPRD. An LFO or a scene on SPRD moves the
detune and the pitch together, for a riser.

The saws never restart, so a chord beats differently at every note.

## Notes

The filter has no resonance. For a resonant sweep, use the FILTER effect on
the track.

Very high notes sound rougher: the saws are plain, as the original's were.

The voice keeps running between notes, from the track's first trigger until
[STOP], and uses DSP time while it does.
