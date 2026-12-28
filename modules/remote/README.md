# `remote` — REMOTE

Event records, a frame trace, memory reads and four commands for a host driving a unit over USB, so a
hardware test waits for the event it caused instead of for a time. ColdFire only; no DSP code or state,
nothing on the panel. Author: Sam Banks. Closes issue #978 (PEEK, COMMAND).
Under the port only (`verify_remote`); not run on a unit.

Needs [STORE](../store/README.md) and [USB](../usb/README.md). Command 3 and 4 need
[REMIX SWITCH](../remix-switch/README.md) in the image and are refused without it.

## What it keeps

`RMT_RING` (in DRAM) is a 32-byte header and 256 records.

| header long | holds |
|---|---|
| 0 | magic `RMT1` |
| 1 | `head`: the count of records written; record n is at index n & 255 |
| 2 | the screen count: LCD front-buffer pointer (`0x400b970c`) changes |
| 3 | DMA timer 3's count at the last change |
| 4 | address of `RMT_TRACE` |
| 5, 6 | addresses of REMIX SWITCH's name list and its count (0 without it) |
| 7 | 0 |

A record is 8 bytes: seq (16 bits, the low half of its number), kind (8), arg (8), stamp (32 bits of DMA
timer 3, 132 MHz, wrapping every 32.5 s). A host that last saw head H reads records H..head-1 and has lost
head-H-256 of them when that is positive. Screen redraws are a count, not records: about 70 a second while
playing under the port, which would turn the ring over in under 4 s.

| kind | name | from | arg |
|---|---|---|---|
| 1 | LOADALL | STORE `loadall_post` | 0 |
| 2 | LOADMASK | STORE `loadmask_post` | the mask's low byte |
| 3 | NEWPROJ | STORE `newproj` | 0 |
| 4 | BANKW | STORE `bankw_post` | 0 |
| 5 | PSTORE | STORE `pstore_post` | 0 |
| 6 | PRELOAD | STORE `preload_post` | 0 |
| 8 | COMMAND | a COMMAND ran in the UI task | its id |
| 16 | PLAYING | `0x800065b8` changed | the new value |
| 17 | BANK | `0x800065bd` changed | the new value |
| 18 | PATTERN | `0x800065be` changed | the new value |
| 19 | QBANK | `0x800065bf` changed | the new value |
| 20 | QPATTERN | `0x800065c0` changed | the new value |

Kinds 16 to 20 come from the frame interrupt's entry (`0x4000aad0`, about 2,756 a second): the five bytes
are compared with their values at the previous entry. Nothing else is detoured; the STORE events come from
STORE's client calls.

`RMT_TRACE` is `{count, 0, 512 × {interrupted PC, DMA timer 3's count}}`, written at every frame
interrupt's entry (the PC from the exception frame: `sp+256`, `sp+260` under HOOKS). The last 512 are kept
(186 ms).

## The requests

The USB module answers on EP0 (`modules/usb/usbaudio.s`). A reply is at most 255 bytes and never a
multiple of 64 (TRAPS `trap-ep0-dma`).

| request | does |
|---|---|
| `0xc0/0x5a` | the ring's bytes from byte offset `wValue` |
| `0xc0/0x58` PEEK | memory at `wValue:wIndex` (high:low), inside `0x40000000..0x48000000`, `0x80000000..0x80008000`, `0x10000000..0x10100000`; any other address STALLs; a read stops at a window's end |
| `0xc0/0x59` COMMAND | `wValue` low byte = id, high byte = the id's parameter, `wIndex` = its argument. One-byte reply: 0 taken, 1 refused |

COMMAND posts its routine to the UI task through the stock deferred-call queue (`0x40000c3c`); the routine
runs there and a COMMAND record (arg = id) follows.

| id | does | refused when |
|---|---|---|
| 1 | enter USB DISK MODE (`0x4007eb34`) | an earlier command is pending; already in the mode (`0x460e76a0`) |
| 2 | leave it (stock `0x4007eb18`: closes the mode's dialog, whose callback leaves the mode and reloads the project) | pending |
| 3 | boot `/BRAIN/REMIXES/<name>.RMX` through REMIX SWITCH's YES path (`osw_answer(0)`): file checks, card sync, reset | no REMIX SWITCH; index ≥ list count; hash of the name at that index ≠ `wIndex`; pending |
| 4 | rescan the list (`osw_scan`), for after a file was copied in disk mode | no REMIX SWITCH; pending |
| 5 | boot once: as 3, without saving the file as REMIX SWITCH's choice in `BRAIN/card.work`, so the next power-on boots the saved choice. For test images: one that hangs at boot is gone after a power-cycle | as 3 |

Command 3 and 5 addressing: `wValue` high byte is the file's index in REMIX SWITCH's list, `wIndex` the 16-bit
hash of its name (`h = h*33 + byte`). The host reads the list with PEEK (`ot_events.remixes`), so it sends
the order the unit holds; a list that changed since fails the hash. Id 0 and ids ≥ 6 are refused.

## The file sink

At each STORE event the handler flushes the records not yet logged through the stock card logger
(`0x4001ffe4(level 2, "RMT %d %d %d %d", seq, kind, arg, stamp)`), which appends a line to `/LOG <date>.txt`
(`docs/firmware/STORAGE.md`). The stamp prints signed.

## Host side

`tools/hw/ot_events.py` (`Events.poll`, `wait_for`, `wait_screen`, `trace`, `peek`, `command`, `remixes`,
`boot`), `tools/verify/verify_remote.py` (the gate), `remixes/test/remote`.

## Open

- The freeze after one COMMAND 3 boot: not repeated in 9 more, two of them from the same state (a menu
  load, PLAY from the panel, the same MIDI and COMMAND sequence; one of the two the first boot after a
  flash, as the frozen one was); its cause is not known.
- A flush of n records holds its task 12 to 17 ms a record.
- A host cannot leave an image without REMOTE: the panel's FLASHED row or FUNC at power-on.
- EMPTY RESET, project delete and card format are not located, so the command table's forbidden set holds OS
  UPGRADE's four routines only.
