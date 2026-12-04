# `usb-reset-fix` — USB RESET FIX

Fixes a stock hang: when a computer resets the Octatrack's USB with a
mass-storage reply still unread, the unit can freeze eleven transfers later.
The UI, the keys, the DIN clock and STATIC playback stop; FLEX tracks keep
playing. A replug does not help, a power cycle does. A Mac waking from sleep
is the usual trigger: its mass-storage driver resets the unit at every wake.

Found, measured and fixed by [xynta](https://github.com/xynta)
([#1307](https://github.com/sambanks/octabam/issues/1307)).
`Kind.CF_PATCH`: two asserted pokes, no cave, no menu, no setting.

## How it works

Every mass-storage Bulk-IN send (a status reply, INQUIRY or REQUEST SENSE
data) takes the next of 12 transfer descriptors (dTDs), slots 4..15 at
`0x4ec95000 + 32 * i`; a dTD's token, with its ACTIVE bit, is its second
word. The ring index is `0x400b986e` (15 wraps to 4). The
senders (`0x4001cea4`, `0x4001cf4c`, `0x4001d030`) run in the USB interrupt
(level 4) and wait for their slot's ACTIVE bit to clear, with no bound.

The bus reset (`0x4001d6b8`) and SET_CONFIGURATION (`0x4001d936`) flush the
endpoints, set the index and tail to slot 15, and clear the ring's tokens in
a loop whose bound is one short:

```
4001d6f6: moveq #4,%d1
4001d6fe: ... clrl %a0@(0,%d0:l:4)    ; token of slot d1
4001d708: addql #1,%d1
4001d70a: moveq #15,%d0               ; the fix: moveq #16
4001d70c: cmpl %d1,%d0
4001d70e: bnes 0x4001d6fe             ; d1 = 4..14: slot 15 never cleared
```

The same loop is at `0x4001d960`. A flush does not retire a primed
descriptor, so a transfer the host had not read keeps its ACTIVE bit. Slots
4..14 are cleared; slot 15 is not. Eleven sends after the reset the index is
on 15 again, the twelfth send waits on a descriptor the controller will never
touch, and the USB interrupt never returns. Everything below level 4 starves.
The frame interrupt and the audio DMA keep running, which is why FLEX plays
on.

Both pokes change `moveq #15` (`700f`) to `moveq #16` (`7010`), so slot 15
is cleared too. Each poke checks the stock bytes `700fb081` first. After a
reset slot 15 is the tail, and the prime routine (`0x4001c924`) treats a
cleared tail on an idle endpoint as "prime the next descriptor directly",
which is what a flushed endpoint needs.

A Mac's wake hits slot 15 more often than one time in twelve, probably
because macOS polls an absent medium in a cycle of three sends and 12 is a
multiple of 3, so the same slots keep getting the same kind of transfer.

The senders' waits stay unbounded. Bounding them would be a larger change
and is not needed for this path.

## Gate

`tools/verify/verify_usb_reset.py` boots the image under the port with its
USB host. For each slot 4..15 it leaves one status reply unread in that
slot, resets and enumerates the device again, checks that no slot is still
ACTIVE, and sends 24 TEST UNIT READYs, each of which must be answered with
its own tag. It then runs 40 rounds of a seeded random mix (TEST UNIT READY,
INQUIRY, REQUEST SENSE, the last IN phases left unread, a reset, then a lap
of 12 sends checked tag by tag). On stock 1.40C the first round with slot 15
left active hangs.
