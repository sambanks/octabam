# MIDI Routing

*Formerly MIDI LOOPBACK: octabam's copy of radiohagen's module, renamed. It no longer has
radiohagen's DEST (EXT/INT/BOTH) or its ROUTING window: a MIDI track goes out of the ports as
on stock, or plays one audio track (T1..T8).*

A MIDI track's CHAN runs on past 16 to T1..T8: its notes, arp, chords, pitch bend
and per-track CCs play that audio track directly, without a loopback cable.

## Use

1. Open a MIDI track's **NOTE SETUP** with **FUNC + SRC**.
2. Turn **A: CHAN** past 16 to **T1..T8**.
3. Press **A** or **YES** to apply it, as for any stock NOTE SETUP value.

### CHAN T1..T8

CHAN runs OFF, 1..16, then **T1..T8**. A MIDI track on T*n* plays audio track
*n* directly. The audio track needs no MIDI channel, and AUDIO NOTE IN can be
OFF. Its notes never leave the DIN/USB ports, and no other track or the auto
channel hears them. The audio track plays them as the chromatic keys do (the
STANDARD map whatever AUDIO NOTE IN is set to). A track that is not a keyboard
for MIDI notes gets notes outside 72..96 folded by octaves into that range;
CX OSC, WAVE and OCTA-303 tracks play every note in semitones (`po_is_keyed` in
CX OSC). A WAVE target keeps the routed notes held (`lb_next` hands each one to
WAVE's `wc_routed`) and plays all of them, up to four, at the START they cause,
as sent: stock plays one held note on an audio track, so a chord's notes
otherwise reached WAVE one at a time and only the last sounded, snapped to the
Part scale with WAVE's own CHRD shape on it. Pitch bend bends the target ±2 semitones. The CCs stock's audio
CC handler applies through a channel's track mask reach the target alone,
with AUDIO CC IN switched on for that one message (7, 8, 16-47, 49-53,
57-60). Aftertouch, bank and program changes, the global CCs (0, 48, 54-56,
61, 112-127) and CC MAP's are dropped, and their values show `--` on the CTRL
pages and NOTE SETUP.

The bend never enters the ring: stock's PB handler serves MIDI tracks only.
LOOPBACK keeps it per audio track (`lb_bend_st`, Q8 semitones; `lb_bend_w`, in
the PTCH word's units: 5 a semitone on a sample track, 1 on a track
`po_is_keyed` names) and adds it to the track's PTCH word right after the
frame's LFOs (`lb_bend_frame`, the detour at `0x4000d0a0`), where every voice
builder reads it. WAVE fixes a note's pitch at its START, so it takes the bend
back out of a new note and bends its sounding voices in its engine
(`wc_bend`, `wcf_bend`). With no bend anywhere the hook costs 3 instructions a
frame; a bent track about 58, and 6 more for each further one.

Inside, the MIDI track keeps its own number as a stand-in channel, so stock
produces its notes, and MIDI ROUTING marks each note for its audio track. Another
MIDI track playing the same pitch on that same channel shares the held note
with it (the stock note pool merges them).

## Routing behavior

- Covers sequencer/arp notes, live trig keys, preview, track CCs and LFOs,
  pitch bend and STOP panic. A track with a channel or OFF goes out of the
  ports exactly as on stock.
- A target's events travel the Octatrack's own receive path, marked for their
  audio track. They do not feed MIDI-track forwarding or recording back.
- Clock, transport, SysEx and project-wide program-change sync are unchanged.
- A target or Part change releases held notes through their original route.
  Internal queue overload can drop new events.
- Internal note-ons without an eligible audio listener are discarded before
  allocating held-note state.
- **Avoid holding the same pitch from two MIDI tracks on one audio track.**
  The native receiver merges them: the first note-off ends the shared note.

## Storage and composition

A T1..T8 target is stored per MIDI track in each native Part, as CHAN OFF plus
the audio track in the MIDI SETUP flags byte. Part save/reload/clear,
copy/paste and project save/load carry it. Bits 2–3 of that byte held MIDI
LOOPBACK's DEST; MIDI ROUTING ignores them. Playback uses
each MIDI track's applied Part, independently of retained audio voices and
the Part selected for editing.

Requires **STORE**. KITS is not required. With **MIDI Scenes**, a T1..T8
track's scene CCs reach its audio track through
[MIDI ROUTING SCENES](../midi-routing-scenes/README.md), which the build adds
to any selection carrying both; it needs **USB**.

### Returning to stock 1.40C

STORE native Part access changes the allowed-value count at `0x400d4082` from 1 to
`0x90`: the Part's MIDI SETUP flags byte accepts up to 0x90 instead of only zero.
A T1..T8 target
occupies bits 4–7 (1..8) with the Part's CHAN at 0 (OFF). This uses an existing
Part field and does not enlarge the file format.

Stock 1.40C loads such a Part but clamps the entire flags byte to zero, in
**both working and saved Part copies**. A T1..T8 track
loads as CHAN OFF: silent, sending nothing to external gear. Saving the current
bank/project on stock writes that reset into its `.work` and `.strd` bank
files. Returning to MIDI Routing cannot recover those saved targets. Loading alone
does not rewrite the other bank files; this is not a promise that later edits
or saves will preserve their flags.

Keep a separate project backup before returning to stock.

[Implementation, provenance and verification](DEVELOPMENT.md).
