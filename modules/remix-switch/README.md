# REMIX SWITCH

Switch the unit to another remix's image from the card, without writing
the flash. An image (`.RMX`) is a whole OS: stock 1.40C with one remix's
modules built in. **MAIN MENU > BRAIN > REMIXES** lists the `.RMX` files
in `/BRAIN/REMIXES/`; [YES] on one asks `SWITCH TO <NAME>?` and boots it.
The choice is saved in BRAIN/card.work and restored after a reboot. Every
image that carries BRAIN carries REMIX SWITCH (`tools/remix/registry.py`
appends it), and `make image` writes the `.RMX` beside the `.bin`, so any
build can be tried by switching to it instead of flashing it.

By sanderlegit (PR #542), as OS SWITCH. Until 8 Oct 2026 the list was a
fifth MAIN MENU category of its own, OS, reading `.OBI` files in the card
root, in every image; it moved under BRAIN, which carries it, and was
renamed for what it switches between.

The firmware facts it rests on (reset path, OS entry, OS UPGRADE, the startup menu byte) are in
[`docs/firmware/BOOT.md`](../../docs/firmware/BOOT.md). The original design records are
`git show 76fd8466:docs/proposals/FIRMWARE_SWITCHER.md` and `git show 76fd8466:docs/proposals/BOOT_DEFAULT.md`.
Markers as in `docs/firmware/CHIP.md`: ✅ measured (on the unit where it
says so, else under the ColdFire port or read from the image), 🟡 inferred,
with what would falsify it.

## Use

```bash
make image REMIX=<name> BUILD=<nn>        # out/OCTATRACK_<VERSION>.bin AND "out/<NAME> <nn>.RMX"
make rmx-stock                            # "out/STOCK 1.40C.RMX": your stock 1.40C
make rmx REMIX=<any remix> [RMX=NAME]     # out/<NAME>.RMX: any build, 15-character name
```

An image names itself `<REMIX> <BUILD>` (`remix.brain.image_name`: upper
case, A-Z 0-9 space . _ -, 15 characters); `make image` gives the `.RMX`
the same name. A remix whose name is longer than 12 characters loses the end
of it, so two remixes that share their first 12 characters would write one
file: such a remix sets `image_name=` (at most 12 characters) in its
`remix.py`, and `selftest` refuses two remixes with the same final name.
The file name is at most 19 characters (15 and `.RMX`); the list keeps 23.
The list holds 96 files, the first 96 in the card's directory order, sorted after the cut; a
file past them is not listed, so keep old images out of `/BRAIN/REMIXES/`.

1. Copy the `.RMX` files to `/BRAIN/REMIXES/` on the card. A Mac writes a
   `._<name>` file beside each copy; delete those, or they are listed too.
2. MAIN MENU > BRAIN > REMIXES: `◄ REMIXES`, then every `.RMX`, sorted,
   without the extension; a `FLASHED` separator and the
   name of the image in flash (carried in the mailbox
   across the switch), selectable to return to it and clear the saved choice;
   a line if the last switch failed (`LAST SWITCH: DSP STOP`, `CARD READ`
   or `HUNG`, below, or the refusal the chainloader recorded). The list is read again each time MAIN
   MENU opens, without disturbing the stock browsers' listing (the scan's
   global name pool and cache are saved and restored around it,
   `docs/contributing/FAILURE_MODES.md`).
3. [YES] on an image: `SWITCH TO <NAME>?` / `PLAYBACK WILL STOP` /
   `REMEMBER AFTER REBOOT`. [YES] stops playback, syncs the project (as
   OS UPGRADE does), loads the file and resets the unit.
4. A later reboot starts the flashed image, which reads the saved filename
   and switches before loading the project. The selected image then loads
   the project normally. The automatic path does not sync an unloaded project.
5. To return permanently, select the name under FLASHED. To bypass a saved
   selection for one boot, hold FUNC at power-on and choose EXIT in the
   stock STARTUP MENU. Removing the card also leaves the flashed image running.

The persistence path and startup-menu byte are covered under the port;
they still need an MKII hardware retest (#743). The filename is a CARD
Blob (`octabam.remix-switch`, key 1, 24 bytes) in BRAIN/card.work, with
the usual card.strd recovery copy at SAVE PROJECT. An absent, malformed or
missing target leaves the flashed image running. The selected image's
boot sees the one-shot mailbox's RUN state and does not switch recursively.
REMOTE's COMMAND 5 boots a file without saving it (`osw_once`), so a
power-on boots the saved choice; the panel's switch and COMMAND 3 save it.
The flashed image must contain this fix: it is the image that reads the
saved selection after power-on. Update the remixes used to change that
selection as well, since older switchers do not save a new choice.

### Not taken: the power-on picker

PR #542 also offered the card's images in a dialog at power-on, before the
project loaded (3 s, then NO). REMIX SWITCH leaves it out (Sam Banks,
8 Oct 2026): a power-on loads the project as stock does, and nothing of
the module runs before it. Its design record is
`git show 76fd8466:docs/proposals/BOOT_DEFAULT.md`;
its code is PR #542's `switch.s`. A boot default costs two boots on every power-on (the gate runs before the
filesystem exists; `docs/firmware/BOOT.md`); the chainload alone is ~190 ms, both DSP uploads ~60 ms (unit, build 14);
power-on to a mounted card and the read of a 1.1-1.2 MB image are unmeasured.

An `.RMX` is the raw image the bootstrap would unpack to `0x40000400`. It is
Elektron's OS with your changes, so like the `.bin` it never leaves your
machine and your card. `make rmx` makes the same three checks the unit
makes: the OS entry's first instruction, a length that fits the stage
(2,706,400 B), and the bootstrap version (below). A target does not need
this module: stock 1.40C, or any image without BRAIN, is a valid target,
but has no list. To return from such an image, use the startup-menu bypass
or remove the card at power-on; the flashed image's list can then clear
the selection through its FLASHED row.

The version string on the boot screen is the FLASHED image's, whichever OS
runs. ✅ Measured on an MKII, 29 Sep 2026: a switch to `DSPRESET.OBI` came
up with `BSRET3OS2` under the logo, and a switch to `BASE1` did the same.
Each image carries its own name (`<REMIX> <BUILD>`); before it did, the
pane read `OCTABAM79` on a switch to `BASE1.OBI` (an MKII, 29 Sep 2026).
Neither `1.40C` nor the `-V` string is in the MAIN OS image, so the boot
screen's version is read from the flash header 🟡. (SYSTEM STATUS after a switch is still
unmeasured.)

## How

| piece | where | what |
|---|---|---|
| `chain.s` | the loader (`Linked(loader=True)`: assembled into `tools/remix/loader.S`, appended after the OS unpacked), detour at `0x40000412` | the gate, at the OS entry after it parks the bootstrap's argument. Without a mailbox it records the boot (`NONE`, or `RUN` right after a handover) and resumes. With one it spends it first, checks that the chainloader's body at `0x49200400` is whole (its longs sum to the mailbox's), and runs it. It lives in the loader because ROM caves are what full remixes run out of (bottleservice: 274 B of chainloader cost MODULATION's label formatter its place) |
| `switch.s`: `osw_body` | copied to `0x49200400` by the switcher | the chainloader's body, position-independent: the check word, the length, the bootstrap version against NOR's word at `0x3ffc`, the hash over the stage; then a 40-byte stub at `0x49200100` copies the stage over `0x40000400` with the caches off and invalidated, restores the bootstrap's exit `CACR` (`0x0008c000`) and calls the entry with the bootstrap's argument. A refusal writes why and returns to the gate |
| `switch.s` | the platform runtime (DRAM) | MAIN MENU > BRAIN: the rows after BRAIN's own (`brain_os_rows`, both counts of `brain_list`); the scan of `/BRAIN/REMIXES`  at MAIN MENU's opening (detour `0x40064c32`, the stock dir scan `0x4007f598`); the dialog (`0x4006d57c`); the load, the reset and the DSP park |
| `dsp_park.asm` | both DSP payloads, WHOLLY in stock's dead interrupt vectors: entry on `P:$1E`, 31 words at `P:$20..$3E`, a one-word bridge, 8 words at `P:$06..$0D` | the park (below). It costs the effect region nothing, so a remix that harvests nothing can carry the switcher (`remixes/base/`) |
| `osw.inc` | all of them | the stage layout and the status words; the gate parses it |

**The stage** is a fixed claim in the platform reserve: mailbox `0x49200000`,
stub `0x49200100`, the chainloader's body `0x49200400`, image `0x49201000..0x49495de0` (uncached aliases). It is the
reserve's top unless a module's DRAM region needs more: STEM REC's 8 MiB
ring has no room below it, so it sits above, and MEMORY grows the reserve
past it. Stock never touches the reserve, and nothing between a reset and
the OS entry writes it (the bootstrap only unpacks the image). The gate
checks that the remix's own runtime ends below the mailbox and that no
DRAM region overlaps the stage.

**Why the OS entry and not the boot detour.** The DSP upload at
`0x40001e50` assumes both cores sit in their HI08 boot ROM, which only a
hardware reset gives. At `0x40000412` nothing has run: no upload, no
cache set-up, no interrupts. The staged image does all of it itself, from
the state the bootstrap left.

**The bootstrap version guard.** The OS entry compares the bootstrap
version the image carries (`0x400dea48`, `0x0408` in 1.40C) with NOR's
`0x3ffc`. If the image's is newer, it reprograms the bootstrap sector
(`0x4000f9b4`), which holds the Startup Menu and the MIDI recovery. The
chainloader runs only an image whose word equals NOR's. `make rmx` refuses
any other.

**Where the park's words come from.** None (29 Sep 2026). Not one word of
the effect region, where it used to cost 40. Stock leaves a run of interrupt vectors as `jmp *` -- a
self-jump that would freeze the core if that interrupt ever fired, which is
how you know it never does -- so the handler's 22 words live there
(`P:$20..$35`, entered by `jsr` at `P:$1E`, host command `$0F`) and only
the 18-word boot-ROM loader is packed into the harvested region. The park
splits at `osw_ldr` and each half is assembled at its real address; the
head's one `#>osw_ldr` reference is rewritten to wherever the tail landed
(`schema.DspSection.pin`, `pin_split_label`).

That is safe only while nothing arms an interrupt in the run, and once code
lives there the freeze that would announce one is gone -- so
`tools/verify/verify_dsp_vectors.py` audits it on every build: the runs are
all self-jumps, no DMA whose vector is in one has DIE set, no ESAI control
word has an interrupt enable, and the set of peripherals either payload
configures is the audited one. ✅ Under the port every REMIX SWITCH check
passes with the park in the vectors, including both cores taking the park
command at `$1E` and re-entering their payload starts. ✅ **On an MKII, 29
Sep 2026**: `bottleservice-ret` built this way (`BSRETVEC`, reached by a
switch, no flash) booted, played a session with the park resident in the
vector table, and switched away to the flashed image with audio working --
which is the park running from the vectors, and the chip taking a host
command at a vector stock never uses. Its payload A went from 2 free words
to 24.

**The DSP.** The soft reset restarts the ColdFire, not the DSP, and the
next OS's upload (`0x40001e50`) assumes a chip reset: each core in its
HI08 boot ROM, the host port in the ROM's mode and empty. ✅ Measured on
the unit (BOOT TRACE, builds 4-14; the whole story is
`docs/contributing/FAILURE_MODES.md`). So before the reset `osw_park` sends
each core host command `$0F` (vector `P:$1E`, stock's dead DMA3 slot, a
`DspHook` in both payloads), and `dsp_park.asm`:
- masks interrupts, stops DMA 0-5 and both ESAI ports;
- clears HPCR bit 7, which the payload's start set (`P:$30016..$30018`):
  in that mode the ColdFire read every record echo as `0x010101`, and the
  record sender (`0x40001b18`) silently abandoned the upload (build 12);
- leaves the interrupt (`move ssh,x0` / `move x0,ssh` / `rti`: the
  vendored emulator runs no peripheral inside a long interrupt, and the
  chip does not care);
- loads as the boot ROM does: a count, an address, that many words (into
  the shared window through X), then `jmp (r1)` into the stock bootstrap
  the OS sent, which loads the payload as at power-on.
`osw_park` then drains each core's host-side receive register (build 12
found two stale words on core 0). Every instruction form has a stock site
except `bclr #7` on HPCR (the payload's own `bset #7` and `bclr #5`/`#6`
there are); the HRDF waits are written with a numeric displacement because
`dsp_asm` encodes a label there as an absolute address.

**Between frames, or not at all.** The frame interrupt (`0x4000aad0`)
starts a chain of DMA transfers, one step per completion interrupt, that
sends the DSP its next frame. Masked in the middle of it, a core waits for
a block that never comes and may not take the park, and the next image's
upload is then abandoned on the boot screen. So `osw_quiesce` first waits
up to 20 ms for a frame (the ping word `0x800000e0` changes). With none,
the DSP has stopped, the park cannot be taken, and the switch is refused
with `DSP STOPPED: REBOOT`, the mailbox cleared and nothing reset;
BRAIN > REMIXES then shows `LAST SWITCH: DSP STOP` until the next switch.
Otherwise it masks only while the chain's step word (`0x46104d3e`) reads 7,
which the chain's last step leaves, for up to 400 µs, and then waits 40 µs
for that step's transfer to land. The port's chain never reaches 7, so
under the port the 400 µs bound is the path taken.

**The load checks each read.** The card's read (`0x40018e40`) returns the
bytes it read, 0 past the file's end, a negative value on an error. The
hash is taken over the stage after the reads, so it cannot see a short
read; a short one is refused with `IO ERROR`. The card driver's own errors
inside a read are not reported to it, so after the hash the switcher reads
the file a second time, two sectors at a time into a scratch buffer at
`0x49200c00`, and compares it with the stage. A difference loads the file
again, up to three times; a fourth difference refuses the switch with
`LAST SWITCH: CARD READ` and resets nothing.

**The reset.** Stock never resets the unit after OS UPGRADE: it shows
`UPGRADE DONE` / `PLEASE REBOOT!` and waits for a power-cycle. So the
switcher masks interrupts (between frames, above), drains the panel's UART queue (OS UPGRADE's
first two steps), and requests a soft reset (RCR SOFTRST, `0xfc0a0000`
bit 7, MCF54455 RM). ✅ Measured on an MKII (builds 1-14, 29 Sep 2026):
the unit resets at once and the bootstrap runs again. Before the reset
the switcher sends the panel `60 02`, the byte pair the OS's own MKII
loader handshake (`0x4001f4dc`) opens with, on both models. The panel is
not reset with the ColdFire, and the bootstrap's first exchange sends `60
00` and waits, with no timeout, for the key report a panel gives at
power-on; `60 02` is meant to put the panel back in that start-up state.
Whether it is needed is not confirmed: the boot-screen hang it was first
added for was the DSP (above). It is sent on both models so that an MKI
takes the same path as an MKII; the bootstrap is one for both and opens
every power-on with `60 00`, so an MKI panel probably takes the same pair.

**The USB controller.** Before the delay that follows, the switcher clears
the controller's run bit and sets RST (`USBCMD`, `0xfc0b0140`), bounded at
65,536 reads for RST to clear. ✅ Measured on one MKII (27 Nov 2026), self-boots
of the running image's own `.RMX` (`ot_v06.py switch`, `COMMAND 3`, idle unit):
without this step 6 of 22 switches stopped; with it 3 of 170 did.
- Without it: 3 left the new image running, project loaded (REMOTE's card log
  shows its boot records), with no USB device on the host (a re-plug did not
  bring it back, a power-cycle did); 1 stopped on the `SYNCING PROJECT` dialog
  with the keys dead, before the reset; 2 were not classified.
- With it: 40 in a row on the code in this commit; then 23 more, then 77 and 27
  on builds that add USB and OTG watches to REMOTE (a separate change). The
  3 stops: 2 with the new image running and no USB, 1 on the boot screen with
  no boot records from the new image.

**What the mailbox keeps for reading on the unit.** Its last long holds,
from the top byte down: a spare byte, the number of times the last switch's
second read differed and the file was read again, the reset status at this
boot (RSR: POR `0x08`, SOFT `0x20`, WDRCORE `0x02`), and the startup-menu
key byte. A power-off of a few seconds can flip bits in the rest of the
mailbox; the gate acts on it only when MAGIC, the body's sum and the
image's hash all check.

**The cleaner reset (a test build).** A soft reset drives the reset-out
pin (RSTOUT) for only about 4 µs, which may be too short for the parts it
resets. An image built with `OSW_RSTOUT=1` sets RCR FRCRSTOUT (bit 6) first,
holds it for about 20 ms, then requests the soft reset with it still set, as
u-boot's MCF5445x reset does. The mailbox's RESET word reads `RSTO` on that
path. It is off by default.

**The hang watchdog.** If the target image hangs during its boot, the
ColdFire core watchdog resets the unit and the flashed image records it. An
image whose gate carries the `OSWD` mark (the long before `osw_chain`) is
one that disarms the watchdog: its boot post (`boot_try`) writes 0 to CWCR
(`0xfc040016`) before the project loads. The chainloader's body looks for
the mark through the entry's `jmp` to the gate, and only for such a target
arms CWCR with `0x00df` (enabled, reset on time-out, 2^31 system clocks, 8
to 16 s) just before it copies the stage. A target without the mark is
booted as before, unwatched. Stock never uses the watchdog, and a reset
disables it, so the flashed image boots unwatched. After a watchdog reset
the reset controller's status (RSR, `0xfc0a0001`) has WDRCORE (bit 1) set,
and the gate records the boot as `HUNG` instead of `NONE`. A power-on
that finds the chainloader's `BOOT` is recorded as `HUNG` too: the handover
happens inside one soft reset, so `BOOT` at a power-on means the unit was
switched off before the staged image's gate ran. In both cases the saved choice
is not switched to again on that boot, and BRAIN > REMIXES shows
`LAST SWITCH: HUNG`.

The cause of the no-USB kind is inferred. Attach is the stock handler for the
OTG session-valid interrupt (`0x4001e91c` region: BSVIS with BSV set calls
`0x4001d630`, which sets `USBCMD.RS`; nothing else calls it). In every one of
27 good boots read with REMOTE's watches the flag byte `OTGSC[23:16]` read `45`
(BSVIS set) at the first frame and `USBCMD` went to `1` from it. The soft
reset may leave the controller configured, and the new image's start-up then
finds the old one's state. No stopped boot with the OTG watches on has been
read yet: the one stop in that run was the boot-screen kind. This step does not
address the `SYNCING PROJECT` stop or the boot-screen stop
(`docs/contributing/FAILURE_MODES.md`).

## Exported labels

`osw_names` (the list's 24-byte names, up to 96 of them), `osw_count` and `osw_idx` are global labels: REMOTE
reads the list and sets the index for its COMMAND 3 (boot a file) and calls `osw_scan` and `osw_answer(0)`
for 4 and 3 (`modules/remote/README.md`).
