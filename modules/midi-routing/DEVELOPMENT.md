# midi-routing implementation and verification

A MIDI track whose CHAN is T1..T8 plays one audio track through the
Octatrack's own MIDI receiver: sequenced and live notes, arp and chords, pitch
bend and per-track CCs. Every other MIDI track goes out of the DIN/USB ports as
on stock. radiohagen's MIDI Loopback also routed any track inside by its DEST
(EXT/INT/BOTH, in a ROUTING window opened by pressing CHAN); octabam removed
DEST and the window, and ignores a DEST a project saved.

## On the Octatrack

On a MIDI track, open **NOTE SETUP** with **FUNC + SRC**, turn **A: CHAN**
past 16 to T1..T8 and press **A** or **YES**, as for any stock NOTE SETUP value
(stock's CHAN key record commits on the press and its release). The README
describes what reaches the audio track.

## Boundaries

A target track's held releases keep their original route; a target or Part
change releases them first. Late stock releases are consumed without sending a
second note-off. The generic received-parameter setter never routes inside,
so received MIDI cannot recirculate. For internal packets the receiver uses a
private channel map holding only the target audio track: MIDI-track
forwarding and recording are excluded, so internal packets cannot escape
through input echo or feed back through another MIDI track. Normal DIN/USB
input keeps the native channel map.

Stock's incoming-note bookkeeping is shared by channel and pitch. Two
overlapping note-ons for one channel and pitch coalesce: **the first note-off
ends the shared note**. The machine gates cover both arrival/release orders,
16 channels and both note-off encodings (256 cases); they leave no held count
and both sources can play a fresh note afterwards.

The feedback regression tests 512 configurations: all 16 channels, both UI
modes and all eight source tracks, with all MIDI tracks sharing the source
channel and an auto-channel collision. Seven channel-message kinds cannot
re-enter the internal queue or echo through MIDI-track forwarding. Two negative
controls modify only a disposable emulator instance before its first dispatch:
removing the MIDI-listener mask causes an echo, and removing the no-listener
early return allocates native held state without an audio listener.

## Implementation

Four ColdFire DRAM units, no DSP effect slot. SETUP offset 12 is owned by
STORE. Bits 0–1 are MIDI FOLLOW's; bits 2–3 held MIDI LOOPBACK's DEST and are
ignored. `lb_routes[8]` is the applied route cache `lb_part_sync` fills: INT
for a target track, EXT for every other. `lb_set_route` is the low-level
cache/cleanup helper.

### CHAN T1..T8

Bits 4–7 of the same flags byte hold an audio-track target (1..8), valid only
while the Part's CHAN is 0 (OFF); `lb_target_at` reads it and `lb_targets[8]`
caches the playing Part's. NOTE SETUP's CHAN count (`0x400d3ef0`) runs to 24;
17..24 show as T1..T8 (`lb_channel_format`, and `lb_stage_open` at NOTE SETUP's
open). Every CHAN commit (`lb_slot_commit`: the press and its release, stock's
two callbacks in CHAN's key record) and NOTE SETUP's YES (STORE's `note_confirm` callback) run
`lb_note_confirm` first: it writes the target and stages CHAN 0, so the stock
commit stores OFF and sends no bank/program for the track.

`lb_part_sync` gives a target track its own number as a live channel
(`0x46c76de0 + 68t`), so stock produces its notes, and routes it INT. In
`lb_capture`, a target track's notes are marked in ring byte 3 (`0x80 | audio
track`), and so are its CCs in `lb_target_ccs` (those stock's audio CC handler
`0x4000e79c` applies through a channel's track mask); `lb_next` switches AUDIO
CC IN (`0x80000049`) on for a marked CC and restores it at the next delivery.
Its PB becomes the target's bend (`lb_bend_in`, see the README). Its other
messages and unowned releases are dropped. An owned release
takes its owner's target; a target change flushes first. A note is folded by
octaves into 72..96 unless `po_is_keyed` (CX OSC, weak) says the track takes
the whole range. `lb_next` publishes the mark as `lb_rx_target`; `lb_rx_map`
then gives every channel the one audio track's bit, with no auto channel and no
MIDI track. Three receiver detours act only on a marked message: `0x4000e34c`
(note-on without AUDIO NOTE IN), `0x4000e3b0` (the STANDARD map, whatever
AUDIO NOTE IN is) and `0x4000e002` (the release without AUDIO NOTE IN). The
note handlers are reached only from the MIDI task's dispatch table
(`0x400d6490`), so the mark is always the current message's. STOP panic skips
target tracks: their stand-in channel is no one's to silence. A target change
clears the old target's bend (`lb_bend_clear`).

On a target track, the CTRL pages' value formatters for AT and CC1..CC10
(`lb_ctrl_at`, `lb_ctrl_cc1..10`, in place of stock's at `P+0xca` of CTL1
`0x400d42f4` and CTL2 `0x400d4486`) print `--` for AT and for a CC number not
in `lb_target_ccs`; NOTE SETUP's BANK, SBNK and PROG (`lb_setup_format`, in
place of `0x4003b928`) print `--`. The knobs still edit the stored values.
`verify_midi_routing_tracks` is the gate.

Boundaries:

| Boundary | Purpose |
|---|---|
| Pinned sender operands in track producers and cleanup routines | Route complete channel messages before `midi_send` at `0x40010bc8`, leaving USB-MIDI's entry hook intact. |
| `0x4009f794` | Synchronize native Part targets and effective output channels at sequencer entry. |
| `0x40005558` | Alternate native and internal messages in the MIDI task, then use the installed dispatch table and handlers. |
| `0x4009f26e` and cached live sender operands | Capture live CC/bend/pressure before the tail restores source track. |
| `0x4009ecb4` | Part setup sender: track in `a3`. |
| `0x4009ea68`, `0x4009ea96`, `0x4009eb50` | Live notes: source track in `d5`. |
| `0x4009f288` | STOP panic: one CC123 per channel; target tracks are skipped. |

The live branches retain track identity in `d7` and qualify the parent
return address `0x4005542c`. Trig preview (`0x40043b0e`) also qualifies. The generic received-MIDI setter
(`0x40054f74`) is excluded without a global origin flag. The MIDI LFO engine
writes the modulated parameter array used by the two sequencer CC producers.
All patched operands and displaced instructions are pinned in the manifest.

The byte parser is untouched. A 256-entry ring holds complete messages.
The consumer copies each message to a stable slot before releasing capacity.
One coalesced wake token uses the native MIDI queue; a full native queue does
not receive an extra token. Internal and native messages alternate while both
are available. The wake token never reaches the MIDI handler table.

The ownership table covers all 2,048 channel/pitch pairs, storing source track
and the destinations used at note-on. New internal note-ons/controllers stop at 127
pending messages; at most 128 internally held pitches reserve 128 release
slots across all channels. An internal admission failure leaves a tombstone
so its later release does not leak externally. Counters expose accepted/delivered messages, drops and high water.
Eight 16-bit volatile counters track live ownership per source track, including
EXT notes. They are updated together with ownership under the same interrupt
mask. Duplicate notes and release/drop tombstones add no count; releases debit
the recorded owner, independently of the releasing producer. An empty track
skips the ownership scan without clearing its late-release tombstones. A track
with live notes still scans the bounded ownership table with interrupts masked
and uses the stock sender for external releases. The counters use 16 bytes
inside the existing platform reserve, with no allocation or storage-format change.

The earlier MIDI PART STATE selection reserved three 6,144-byte sample-arena pages
(18,432 bytes). Its linked runtime was 9,444 bytes; the reservation also holds
loading and runtime state. The old fixed 10 MiB reserve predates per-remix
sizing. Combined selections compute their own reservation; consult
`out/platform/layout.json` and the build report for the selected image.

## Author source

The sources beside this document are a local fork of radiohagen's module at
`0ebe11e7` (`NOTICE`), renamed MIDI ROUTING here; MIDI ROUTING SCENES is a fork of
their bridge at the same commit. A later fix of theirs is brought in by hand. The combined cross-unit runtime reference is enforced by
`verify_midi_routing_reference.py`.

## Current routing and startup qualification

Sequenced routing uses native MIDI-track bank/Part latches at `0x8000666e`
and `0x80006676`, with the native applied-engine fallback before the first
trig. The audio-track latches can retain the outgoing Part and are not MIDI
context. `verify_midi_routing_context.py` checks conflicting audio/UI states,
each MIDI track independently, invalid contexts and original-note cleanup.

The Part activation helper is resident beside its early entry gates; the
build resolves its callback pointers after linking the selected runtime and
refuses size or export movement. The shared loader and stock continuation
are unchanged. `verify_midi_part_activation.py` checks the installed call and
96 register/status/stack/publication comparisons, plus a corrupted callback
negative control. An unused runtime activation copy remains to preserve the
qualified runtime layout; removing it requires fresh image qualification.
