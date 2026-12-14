# AUDIO ARP

An arpeggiator on an OCTA-303, CX OSC or WAVE track, played directly on the track, not through MIDI LOOPBACK
([#1363](https://github.com/sambanks/octabam/issues/1363)). Hold a chord on CHORDS FACTORY's trig keys (the CHORDS
trig mode on a machine track) and the arp plays its notes one at a time, on the sequencer's tempo.

## Settings

On a machine track, press SRC again on the SRC page (a [PAGES](../pages/README.md) client, after DRUMMER's):
the page shows the track's arp, one encoder a setting. It follows the track while it stays a machine track and
closes off the SRC page, in MIDI mode and under a setup window. Per audio track (`ar_set[track]`, five bytes),
saved with the project in `arp.work`:

| byte | encoder, name | values | default |
| --- | --- | --- | --- |
| 0 | A, ARP | OFF, ON | OFF |
| 1 | B, MODE | 0 UP, 1 DOWN, 2 UP-DOWN (the ends once), 3 RANDOM | UP |
| 2 | C, SPD | 0..6: 1/64 1/32 1/16 1/8 1/4 1/2 1/1 (a sequencer step is a 1/16) | 1/16 |
| 3 | D, RNGE | 1..4 octaves: the chord, then the chord an octave up, ... | 1 |
| 4 | E, LEN | 1..16 sixteenths of the arp's step a note sounds; 16 ties it to the next | 8 (half) |

With the arp off, a chord key on an OCTA-303 or CX OSC track plays the chord's bass alone (both are mono) and on a
WAVE track the whole chord (CHORDS FACTORY).

## How

- **The notes.** CHORDS FACTORY calls `ar_active(track)` on a key press: with the arp on, `ar_hold(track, notes, n)`
  hands it the slot's notes (lowest first, up to eight); the key's release hands it none. The last key pressed on
  a track is the one played.
- **The clock.** `ar_frame` runs once a frame from the frame interrupt's epilogue (`0x4000d9a6`; `ar_tail`, or
  HOOKS' `frame_tail` bridge beside LOAD METER, CF METER or BOOT TRACE). It counts 1/256 sequencer steps at the
  tempo the frame plays at (`0x8000181c`, BPM × 24: `frames × tempo24 × 4329 >> 24`, as MORPH). While the sequencer
  runs, each new step word (`0x800065b2`) puts the count on the nearest step, so the arp keeps with the pattern;
  stopped, it runs on the tempo alone. A new chord starts at once, from its first note (DOWN: its last).
- **The notes played.** Each arp step starts the next note with MACHINE NOTES' `mn_on(track, note − 48)` and
  LEN later releases it with `mn_off`. A track takes one command a frame; a release and a start in the same frame
  leave the start. On WAVE, `mn_on` locks CHRD to UNI, so each step is one note.

- **The page.** `ar_page_open` does nothing off a machine track, so PAGES' cycle goes on to the next client or
  back to the stock page (PAGES tries each client in turn until one opens).
- **The file.** `arp.work` (STORE client 12, `ARP.WORK` in its refusal list): `ARP1`, version 1, the payload's
  length (40), its CRC-32, then the eight tracks' five bytes. Written at the bank writer and before the project
  store when it changed; `arp.strd` is its copy at the project store, copied back at a reload; a missing file is
  every track at the defaults. A file it cannot read is refused through STORE and never written over.

## Gate

`tools/verify/verify_audio_arp.py audio-arp` (test remix `audio-arp`): under the port, a chord held on the trig
keys arpeggiates on each machine (UP on OCTA-303 and WAVE, DOWN over two octaves on CX OSC), a 1/16 apart, and
falls silent when let go; with the arp off an OCTA-303 plays the bass alone.
