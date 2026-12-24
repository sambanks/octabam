# MIDI Follow

Makes one MIDI track follow another track's notes while keeping its own
rhythm, velocity and note length. It follows the source's native N1–4 notes
in the follower's selected register, then applies the inherited KEY after TRAN.

## Use

1. On the follower, open **NOTE SETUP** with **FUNC + SRC**.
2. Turn **D: RFOL** from OFF to the source track, for example T1.
3. Program the source's notes and the follower's rhythm. Give them separate
   output channels; start with the follower's arp off.
4. Press D to open **FOLLOW**. A/B/C are **RFOL**, **REG**, **OCT/OFFS**;
   D is **UPDT**. E/F are unused.

| Control | Behavior |
| --- | --- |
| REG: FIXED | Uses the source pitch class in OCT 0–10; default octave 3. |
| REG: GRAV | Ignores source octave; balances small movements with a preference for OCT 0–10. Default octave 3. |
| REG: SOURCE | Uses the source's full root pitch, shifted by OFFS −2 to +2. Default 0. |
| UPDT: TRIG | Takes the latest logical source notes at the follower's next programmed note. |
| UPDT: LIVE | Also shifts held follower notes when the source root changes. |

Each mode remembers its own value in the same C control. FIXED is the default;
RFOL starts OFF and UPDT starts TRIG. Octave names use C0 = MIDI 0.
Use the follower's native **TRAN**, including parameter locks, for a semitone
offset after register selection, followed by the source's KEY correction, as in stock.
TRAN +7 adds seven semitones before correction; it does not mean seven scale degrees.
Out-of-range roots are silent.

GRAV prefers the twelve notes C–B in the selected octave without a hard
register boundary. At OCT2, B2 → C can become B2 → C3 instead of jumping to
C2; a following F returns to F2. It can still make larger return jumps.
It follows the previous played root, before transposition. Additional chord
voices and repeated arp notes do not change that reference. The first root starts in the preferred octave (or
the closest valid octave for the partial OCT10). Transport start/resume,
Part replacement/change and source/register/home edits reset the reference;
ordinary pattern changes alone retain it.

## Musical behavior

- RFOL OFF uses native notes. Before a source root is available, playback is unchanged.
- The source supplies its NOTE and NOT2–4 pitches. The follower plays that set in its selected register, with its own
  TRAN. Its stored NOT2–4 do not add notes.
- Source pitches include the source track's TRAN and KEY/scale processing.
  The follower applies its register and TRAN, then corrects each resulting
  note to the inherited source KEY, using stock behavior for major/minor.
  KEY OFF leaves the result chromatic. The follower's KEY display follows
  the source and is read-only; its own saved KEY is retained for RFOL OFF.
  MIDI Scales is optional and adds its extra scale choices.
- LIVE shifts currently held notes when the source root moves. A change to
  native NOT2–4 with the same root takes effect at the follower's next trig.
- Several tracks can follow one source. Chains use the ultimate source and
  the final follower's settings; intermediate transpositions do not accumulate.
  The selector prevents self-following and cycles.
- Source rests retain the last root. Muting the source silences its output but
  lets its root progression continue driving followers.
- Same-tick source trigs are captured before followers play. An earlier
  microtimed follower trig uses the preceding root.

## With octabam's SCALES and HARM

octabam, octabam-bus and octabam-verbs carry Follow with octabam's SCALES
(and its HARM switch) and MIDI ROUTING instead of radiohagen's MIDI Scales,
Harmony and Loopback. Follow's source is radiohagen's, pinned in `upstream/`
unchanged. It asks a scale reader and an optional pitch provider through
build-time bindings (`upstream/integration/scale_provider.py` and
`pitch_response.py`). `manifest.py` binds them to two octabam units:

- `scale_bridge.s` (`scf_read`) reads the source's scale from SCALES'
  `sc_track_ctx`: the Part scale or the track's own, any of the 52. Stock's
  Major and Minor keep stock's own snapping. Upstream's `scale_math.s` snaps
  the rest.
- `pitch_bridge.s` (`hmf_*`) answers for HARM. A track with HARM ON belongs
  to HARM: Follow takes only its root, prepared as the pitch its NOTE plays
  on its scale, and leaves the track's own notes alone. TRAN and the track's
  arranger shift are then snapped to the scale. HARM declines LIVE shifts.

SCALES keeps the KEY field, so upstream's two KEY detours stay out: a
follower's KEY shows and edits its own key while its notes use the
source's. LIVE notes go through MIDI ROUTING under either of its names.
Gates: Follow's own, `verify_midi_follow_scale` (all SCALES scales against
SCALES' `sc_snap`), `verify_midi_follow_harm` (a HARM source, a HARM
follower, the quantizer). `verify_midi_follow_cpu` counts the scale reader
apart from Follow's code and budgets each read.

## Storage and stock firmware

RFOL, REG, all three remembered values and UPDT are native Part settings per track.
Runtime roots and held notes are not saved. Requires **STORE** and **EVENTS**.
Scales and KITS are optional.

Stock 1.40C preserves the source-track number but resets the mode, response
and octave fields. After saving that bank on stock, Follow returns as **FIXED,
octave 0, TRIG**, with a remembered SOURCE offset of **-2 octaves**. Keep a
separate project copy to preserve these settings.
