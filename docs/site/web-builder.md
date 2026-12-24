# Build and Install

Build Octabam %VERSION% here from your own copy of Octatrack OS 1.40C, then
install it from the CF card.

You need:

- `OCTATRACK_OS1.40C_dist.zip` from Elektron's Octatrack MKI or MKII download
  page, or the `OCTATRACK_OS1.40C.syx` file inside it. Both models use the same
  file.
- A desktop browser.
- A way to copy a file to your CF card: a card reader, or the Octatrack's USB
  DISK MODE.

## 1. Back up your CF card

Copy the whole card to your computer first. Octabam's Kits write a `kits.work`
file into every project you load, and saving a project changes it.

Keep the stock OS 1.40C file and a 5-pin DIN MIDI interface at hand too. They are
how you recover a unit that does not boot ([Safety and Recovery](safety.md)).

## 2. Build the files

Pick a remix ([which one?](choose-remix.md)), choose your OS file and press
**Build**. It takes a few seconds. Your OS file stays in this browser tab and is
never uploaded.

<div id="octabam-builder">This page needs JavaScript.</div>
<script type="module" src="builder/page.js"></script>

You get three files. To install from the CF card you need only the first:

| File | Use |
|---|---|
| `OCTATRACK_OCTABAM<tag>.bin` | [Install from the CF card](#from-the-cf-card) |
| `OCTATRACK_OS1.40C_OCTABAM<tag>.syx` | [Install over DIN MIDI](#over-din-midi) |
| `OCTABAM <tag>.RMX` (`OCTABAM-VRB <tag>.RMX`, `OCTABAM-BUS <tag>.RMX`) | [Switch without flashing](#switch-with-an-rmx-file), on a unit that already runs Octabam |

The files contain Elektron's OS, so do not share them.

## 3. Install the image

### From the CF card

1. On the Octatrack, go to **PROJECT → SYSTEM → USB DISK MODE → YES**.
2. Copy the `.bin` file to the top level of the card, not into a folder.
3. Eject the card on your computer, then leave USB DISK MODE on the Octatrack.
4. Go to **PROJECT → SYSTEM → OS UPGRADE → YES** and confirm.
5. Wait for the unit to restart, then switch it off and on once more. The upgrade
   does not clear the audio processor's memory; the power-cycle does.

### Over DIN MIDI

Use this if the unit cannot open USB DISK MODE. The Octatrack's USB port cannot
receive an OS upgrade.

1. Connect your interface's **MIDI OUT** to the Octatrack's **MIDI IN**.
2. Switch the unit off, then hold **FUNC** while switching it on to open the
   STARTUP MENU.
3. Press **TRIG 3** for MIDI UPGRADE and wait for "READY TO RECEIVE MIDI
   UPGRADE".
4. Send the `.syx` file with a SysEx utility. Send nothing else on that port,
   including MIDI clock. After a checksum error, open the Startup Menu again and
   resend at a slower speed.
5. Wait through PREPARING FLASH and UPDATING FLASH. Do not switch off or unplug
   the cable.
6. Let the unit start, then switch it off and on once more.

### Switch with an RMX file

An `.RMX` file is a complete image that BRAIN boots from the card without
flashing. The unit must already run an Octabam image.

1. Copy the `.RMX` file to `/BRAIN/REMIXES/` on the card. Create the folders if
   they are not there.
2. Open **PROJ → BRAIN → REMIXES**, select the image and press **YES** at
   `BOOT <NAME>?`.
3. The unit keeps booting that image. To go back to the flashed one, choose the
   entry under FLASHED in the same menu.

[BRAIN: Remixes](reference/manual/brain/remixes.md) has the details.

## 4. Check it worked

**SYSTEM STATUS → OS VERSION** shows `OCTABAM` and the build number from the
filename. If it shows `1.40C`, the stock OS is still installed.

## Do my projects need anything?

- **New projects:** no.
- **Projects from the stock OS or another remix of %VERSION%:** no. Octabam Bus
  leaves out most stock effects, and a track that used one plays dry
  ([moving a project](choose-remix.md#moving-a-project-between-remixes)).
- **Projects last saved in an older Octabam release:** perhaps. An effect whose
  knobs have moved since then can load the wrong values, and the sequencer can
  stop when you press PLAY. If that happens, reset the project's effect settings
  with the `stamp-defaults` step in the
  [build guide](https://github.com/sambanks/octabam/blob/main/docs/guide/BUILDING.md#6-after-the-flash).

## Go back to the stock OS

Install Elektron's own `.bin` from the CF card in the same way, or over MIDI as
in [Safety and Recovery](safety.md#reinstall-the-stock-os).

## About the builder

The page holds a patch for each remix: Octabam's new bytes, and instructions to
copy the rest from your file. It accepts only OS 1.40C. The result is
byte-identical to `make image` for the same commit and build number.

A finished build sends the remix name and the release to a counter, and nothing
else.

Remixes under **Community** are kept working by their contributors and are not
tested on every change to Octabam. One is offered here if it passed the project's
checks when this release was published ([Community Remixes](reference/community.md)).

To build from source, see the
[build guide](https://github.com/sambanks/octabam/blob/main/docs/guide/BUILDING.md);
to pick your own features, see [Create a Remix](own-remix.md).
