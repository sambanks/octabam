# MIDI Routing

*Formerly MIDI LOOPBACK: octabam's copy of radiohagen's module, renamed. Projects that used it load unchanged.*

Routes MIDI-track output into the Octatrack's own MIDI receiver, with optional
DIN/USB output. Use it to sequence audio-track controls without a loopback cable.

The current STORE integration has passed native Part and playback-context checks
in the emulator. Hardware testing of this integration remains outstanding;
[earlier hardware reports](DEVELOPMENT.md) refer to their recorded images.

## Use

1. Open a MIDI track's **NOTE SETUP** with **FUNC + SRC**.
2. Set **A: CHAN**, then press A to apply the channel and open **ROUTING**.
3. Turn **A: DEST**:

| DEST | Output |
| --- | --- |
| EXT | DIN/USB only; the default. |
| INT | Internal receiver only. |
| BOTH | One internal copy plus DIN/USB output. |

Edits apply immediately. Press A, YES or NO to close. A track key closes
the window and selects that track. A page key closes the window first; press it
again to change page. CHAN shows **I** for INT
or **B** for BOTH. CHAN OFF disables sequencer output.

For example, MIDI T1 on channel 1 with INT and CC 34 can control audio T1's
FILTER BASE when that track receives channel 1 and audio CC reception is enabled.

### CHAN T1..T8: play one audio track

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
pages and NOTE SETUP. ROUTING shows the target in place of DEST, which cannot
be edited while a target is set.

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
  pitch bend, channel pressure, Part bank/program messages and STOP panic.
- Internal events reach audio listeners and the audio-mode auto-channel.
  They do not feed MIDI-track forwarding or recording back into the route.
- Audio receive channels, receive switches and note maps still determine the
  response. Normal DIN/USB input retains its native routing.
- Clock, transport, SysEx and project-wide program-change sync are unchanged.
  Audio-knob feedback and CC Direct Connect are separate paths.
- Changing DEST or replacing a Part releases held notes through their original
  routes. Internal queue overload can drop new events; BOTH still sends externally.

### Feedback and held notes

- Internal delivery excludes MIDI-track listeners and the MIDI-mode auto-channel.
  No selectable channel or mode can retrigger a MIDI track through this internal
  path. Audio listeners and the audio-mode auto-channel remain available.
- Internal note-ons without an eligible audio listener are discarded before
  allocating held-note state. Route and Part changes release owned notes
  through their original destinations.
- External DIN/USB input keeps its native routing. A cable or echo device can
  return BOTH's external copy as fresh input; the internal guard cannot identify
  that round trip. Use INT for internal-only control and avoid external echo loops.
- **Avoid overlapping internal and external notes on the same channel and pitch.**
  The native receiver merges them: the first note-off ends the shared note even
  if the other source still holds it. Separate receive channels or pitches when
  independent sustain is needed. The module does not add separate voice ownership.

## Storage and composition

DEST is stored per MIDI track in each native Part, and a T1..T8 target as CHAN
OFF plus the audio track in the same flags byte. Part save/reload/clear,
copy/paste and project save/load carry it; fresh Parts use EXT. Playback uses
each MIDI track's applied Part, independently of retained audio voices and
the Part selected for editing.

Requires **STORE**. KITS is not required. With **MIDI Scenes**, scene CCs
follow each track's DEST through
[MIDI ROUTING SCENES](../midi-routing-scenes/README.md), which the build adds
to any selection carrying both; it needs **USB**.

### Returning to stock 1.40C

STORE native Part access changes the allowed-value count at `0x400d4082` from 1 to
`0x90`: the Part's MIDI SETUP flags byte accepts up to 0x90 instead of only zero.
DEST occupies bits 2–3 (INT = 4, BOTH = 8); EXT is zero. A T1..T8 target
occupies bits 4–7 (1..8) with the Part's CHAN at 0 (OFF). This uses an existing
Part field and does not enlarge the file format.

Stock 1.40C loads such a Part but clamps the entire flags byte to zero, in
**both working and saved Part copies**. INT and BOTH therefore become EXT:
MIDI-track output goes to the normal external destination. A T1..T8 track
loads as CHAN OFF: silent, sending nothing to external gear. Saving the current
bank/project on stock writes that reset into its `.work` and `.strd` bank
files. Returning to MIDI Routing cannot recover those saved routes. Loading alone
does not rewrite the other bank files; this is not a promise that later edits
or saves will preserve their flags.

Keep a separate project backup before returning to stock.

[Implementation, provenance and verification](DEVELOPMENT.md).
