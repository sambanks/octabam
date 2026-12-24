This module boots an OS image directly from the CF card without writing to
flash memory. Each `.RMX` file in `/BRAIN/REMIXES/` is a raw OS image.

## Operation

Open **BRAIN > REMIXES** to see the `.RMX` files listed in order. The list
holds up to 96 files; move images you no longer use out of `/BRAIN/REMIXES/`
so that a new one is not left off. The entry
whose name matches the currently running image (ignoring case and spaces) is
marked `RUNNING` on the right. Press **[YES]** to bring up the `BOOT <NAME>?`
prompt, then press **[YES]** again to boot it without writing to flash. Your
choice is remembered and boots again after a power cycle. The image under the
`FLASHED` separator is the one in flash memory; select it to go back to it and
clear the choice.

If the DSP has stopped (no audio output and the sequencer is stuck on a step),
the switch is blocked with `DSP STOPPED: REBOOT` and the unit does not reset.
Your selection is already saved, so power-cycling the unit boots it. If a card
read comes up short, the switch fails with `IO ERROR`. The switcher reads
each file twice and compares the two reads; if they keep disagreeing, the
switch is refused and the card should be checked.

After a failed switch, BRAIN > REMIXES shows why on a line of its own until
the next switch:

- `LAST SWITCH: DSP STOP`: the DSP had stopped, as above.
- `LAST SWITCH: CARD READ`: the file read differently each time.
- `LAST SWITCH: HUNG`: the new image hung while it booted. The unit resets
  itself after 8 to 16 seconds and starts the flashed image, without switching
  again. This needs a flashed image and a target that both carry this
  version of the module; an older target can still hang until a power-cycle.

The target image does not need to include this module; stock 1.40C is a valid
target.
