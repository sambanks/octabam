# PART SWITCH FIX

When a pattern change selects another Part, audio tracks can miss every
trig in the new pattern while the previous samples keep playing. PART
SWITCH FIX keeps the change together. It has no settings.

## How it works

The [pattern switch](../../docs/firmware/PARTS.md#3-pattern-changes)
sets the audio change flags at `0x46c7fa80` before writing the bank and
Part. A frame interrupt between those writes can clear the flags and apply
the previous Part. The incoming trigs then reach the frame handler with a
Part that matches neither the engine nor the track.

The module builds the same flags in a1, including the track silence bits.
The call at `0x400a45a6` leaves this scratch register free. The tick makes
no more calls while building the flags, and the interrupt preserves a1.
The detour at `0x400a468c` writes the Part after the bank, then publishes
the complete flags in one long write. The MIDI change starts at the stock
resume address `0x400a4692`. The interrupt mask stays unchanged.

<!-- no-screen: The change is confined to the audio pattern switch and adds no controls or LCD elements. -->
