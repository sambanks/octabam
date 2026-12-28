MIDI Follow lets a MIDI track play another track's notes at its own rhythm,
velocity and note length. It places the source's native N1–4 pitches in the
follower's register, then applies TRAN and the inherited source KEY. Several tracks
can follow one source; chains resolve to their final source.

## How to Use It

1. Program notes on a source MIDI track and trigs on a follower track.
2. On the follower, open **NOTE SETUP** with **FUNC + SRC**.
3. Turn **D: RFOL** to the source track, then press D to open **FOLLOW**.
4. Set **REG** to FIXED (pitch class in **OCT**), GRAV (nearby notes around
   **OCT**), or SOURCE (source octave plus **OFFS** of −2 to +2).
5. Set **UPDT** to TRIG for changes at the follower's next trig, or LIVE to
   shift held notes when the source root changes.

The follower's **TRAN** adds a semitone offset after register placement;
the inherited KEY then corrects each note to the scale, as in stock. Its stored N2–4 do not add notes: when the source has N2–4, those
source voices are followed even if the follower's own slots are empty. A
source rest retains the last notes. Source mute silences its output while
allowing its notes to drive followers. Give source and follower separate MIDI
channels while checking the result.

The source's scale and transpose are applied before Follow captures its notes.
The follower also inherits the source's KEY for correction after its own TRAN.
KEY OFF leaves transposition chromatic. For example, C with TRAN +1 gives C♯
with KEY OFF, but C with KEY C major. The follower's saved KEY returns
when RFOL is switched OFF.

With [SCALES](scales.md), in the published remixes, the follower snaps to
any of the source's 52 scales, and its KEY field shows and edits its own key.
Without SCALES, stock's major and minor scales work, MIDI Scales adds more
choices, and a follower's KEY shows the source's and cannot be edited.

With SCALES' HARM, a follower of a HARM ON source takes the root the source
plays, not its N2–4. A track with HARM ON plays its own notes, even with RFOL
set.

[Make MIDI tracks work together](../../howto/midi-tracks.md) shows Follow
with chords, scales and routing.

## Storage and compatibility

RFOL, register choices and UPDT are saved in each Part. Fresh Parts default
to RFOL OFF, FIXED octave 3 and TRIG. MIDI Follow requires **STORE** and **EVENTS**.

Stock 1.40C preserves the source-track number but resets Follow's register and
update settings when saving the bank. Returning to Follow after that save
uses FIXED octave 0 and TRIG, with SOURCE offset reset to −2 octaves. Keep a
separate project copy before saving in stock firmware.
