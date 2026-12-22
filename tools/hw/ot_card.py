#!/usr/bin/env python3
"""The card and the image, driven over USB through REMOTE (modules/remote/README.md): no panel step.

    python3 tools/hw/ot_card.py fingerprint
    python3 tools/hw/ot_card.py image                                # the running image's name, read from memory
    python3 tools/hw/ot_card.py stage "<NAME>.RMX"                  # the staged image against its file: the bytes a HASH refusal found changed
    python3 tools/hw/ot_card.py mailbox                              # REMIX SWITCH's mailbox: why the last switch fell back or hung
    python3 tools/hw/ot_card.py load  <project-dir> [--name NAME] [--audio DIR]   # put a project (and samples) on the card, leave DISK MODE
    python3 tools/hw/ot_card.py boot  "<NAME>.RMX"                   # switch image through REMIX SWITCH
    python3 tools/hw/ot_card.py boot --once "<NAME>.RMX"            # the same, not saved for the next power-on
    python3 tools/hw/ot_card.py copy  <file> [<file> ...]            # files into /BRAIN/REMIXES/, then rescan

`load` enters USB DISK MODE (COMMAND 1), waits for the card to mount, replaces PRESETS/<NAME> with the project,
removes the `._*` files the copy writes, syncs, compares every file, unmounts, and leaves DISK MODE (COMMAND 2).
Leaving reloads the unit's current project from the card, so NAME must be the project the unit has loaded
(default RMT_SFX_01). Load it from the panel once to start; every later load is this command. The replaced
directory is the one NAME names under PRESETS and nothing else.

`boot` sends COMMAND 3 and waits for the unit to leave the bus and return. COMMAND 3 saves the image as REMIX
SWITCH's choice, which every power-on boots. `boot --once` sends COMMAND 5, which does not save it: use it for a
test image, so a power-cycle returns to the saved image. A unit that does not return in --wait seconds is stopped
on the boot screen (FAILURE_MODES.md): power-cycle it.

`fingerprint` prints the ring header's three addresses (RMT_TRACE, REMIX SWITCH's name list and its count). They
are linked addresses, so they differ between images; compare with the line a build's own run printed to see which
image is running. Nothing over USB carries the image's name.

macOS only: the card is mounted, unmounted and ejected with `diskutil`, cleaned with `dot_clean`, and found at
/Volumes/OCTATRACK. Needs pyusb and libusb (load_meter.py) and an image with REMOTE, STORE, USB and, for `boot`,
REMIX SWITCH.
"""
import argparse
import filecmp
import os
import shutil
import struct
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ot_events as ev  # noqa: E402

CARD = "/Volumes/OCTATRACK"
DEFAULT_NAME = "RMT_SFX_01"


class Unit:
    """The unit's REMOTE requests, reopened after every reset or DISK MODE change."""

    def __init__(self):
        self.dev = None
        self.open()

    def open(self):
        import load_meter
        self.dev = load_meter.libusb_device()
        self.ctrl, self.peek1, self.cmd1 = ev.unit_ctrl(self.dev), ev.unit_peek(self.dev), ev.unit_command(self.dev)

    def present(self):
        try:
            self.open()
            ev.read_bytes(self.ctrl, 0, 32)
            return True
        except (SystemExit, Exception):  # noqa: BLE001
            return False

    def wait_present(self, timeout, gone_first=False):
        t0 = time.monotonic()
        if gone_first:
            while self.present():
                if time.monotonic() - t0 > timeout:
                    return False
                time.sleep(0.5)
        while time.monotonic() - t0 < timeout:
            if self.present():
                return True
            time.sleep(1.0)
        return False

    def fingerprint(self):
        h = struct.unpack(">8I", ev.read_bytes(self.ctrl, 0, 32))
        return tuple(f"0x{x:08x}" for x in h[4:7])

    def command(self, cid, arg=0):
        return ev.command(self.cmd1, cid, arg)


def mount_card():
    """The Mac does not always mount the card on its own after COMMAND 1 (seen 18 Nov 2026 after an image switch)."""
    out = subprocess.run(["diskutil", "list", "external"], capture_output=True, text=True).stdout
    for line in out.splitlines():
        if "OCTATRACK" in line and "Windows_FAT" in line:
            subprocess.run(["diskutil", "mount", line.split()[-1]], capture_output=True)
            return


def wait_card(mounted, timeout=60):
    t0 = time.monotonic()
    last = 0.0
    while time.monotonic() - t0 < timeout:
        if os.path.isdir(os.path.join(CARD, "BRAIN")) == mounted:
            return True
        if mounted and time.monotonic() - t0 > 8 and time.monotonic() - last > 4:
            mount_card()
            last = time.monotonic()
        time.sleep(0.5)
    return False


DISK_FLAG = 0x460e76a0          # nonzero while the unit is in USB DISK MODE (modules/remote/README.md)


BOOT_SETTLE = 15.0      # 27 Nov 2026, R1 and W4: DISK MODE entered 3 s after a switch returned missed 3 of 4 times; after 15 s or 30 s, 6 of 6 hit


def mac_locked():
    """True while the Mac's screen is locked: macOS then ejects a new volume as it appears, so COMMAND 1 enters the
    mode and the unit leaves it again about 3 s later (FAILURE_MODES.md). The console session's lock flag, from ioreg."""
    out = subprocess.run(["ioreg", "-n", "Root", "-d1"], capture_output=True, text=True).stdout
    return '"CGSSessionScreenIsLocked"=Yes' in out


def enter_disk(u, attempts=14):
    """COMMAND 1 and the card's mount. Refused while the Mac's screen is locked (mac_locked). The unit sometimes
    clears the flag within 4 s and the card never appears; each attempt is logged, and the retries run about 8 minutes
    (14 attempts, 30 s apart); a miss leaves the unit's remix list empty until a clean enter and leave."""
    if os.path.isdir(os.path.join(CARD, "BRAIN")):
        return
    if mac_locked():
        sys.exit("the Mac's screen is locked: macOS ejects the card as it mounts. Unlock the Mac and run again "
                 "(the Octatrack needs no key press)")
    for n in range(1, attempts + 1):
        taken = u.command(ev.CMD_DISK_ENTER)
        t0 = time.monotonic()
        while time.monotonic() - t0 < 30:
            if wait_card(True, timeout=2):
                return
            if time.monotonic() - t0 > 8:
                mount_card()
            try:
                flag = ev.peek(u.peek1, DISK_FLAG, 4)[0]
            except (SystemExit, Exception):  # noqa: BLE001
                flag = None
            if flag == 0 and time.monotonic() - t0 > 6:
                break
        print(f"attempt {n}: COMMAND 1 {'taken' if taken else 'refused'}, disk-mode flag {flag}, no card after {time.monotonic() - t0:.0f} s"
              + ("; the Mac's screen is locked" if mac_locked() else ""))
        time.sleep(30.0)
    sys.exit(f"{CARD} did not mount in {attempts} attempts")


def leave_disk(u):
    os.chdir("/")
    for _ in range(10):
        r = subprocess.run(["diskutil", "unmount", CARD], capture_output=True, text=True)
        if r.returncode == 0:
            break
        time.sleep(1.0)
    else:
        # loginwindow or Finder can dissent (19 Nov 2026); the project was compared before this, so force it
        r = subprocess.run(["diskutil", "unmount", "force", CARD], capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"could not unmount {CARD}: {r.stderr.strip()}")
    # `diskutil unmount` leaves the device node (`diskN`) on the Mac: after it, every later COMMAND 1 enters DISK MODE
    # on the unit (BANKW in the ring) and the Mac never mounts the card (18 Nov 2026). Ejecting removes the node.
    for line in subprocess.run(["diskutil", "list", "external"], capture_output=True, text=True, timeout=30).stdout.splitlines():
        if "OCTATRACK" in line and "Windows_FAT" in line:
            disk = line.split()[-1].rsplit("s", 1)[0]
            subprocess.run(["diskutil", "eject", disk], capture_output=True, timeout=60)
    if not u.command(ev.CMD_DISK_LEAVE):
        sys.exit("COMMAND 2 refused")


def same_tree(a, b):
    cmp = filecmp.dircmp(a, b)
    if cmp.left_only or cmp.right_only or cmp.funny_files:
        return False
    _, mismatch, errors = filecmp.cmpfiles(a, b, cmp.common_files, shallow=False)
    if mismatch or errors:
        return False
    return all(same_tree(os.path.join(a, d), os.path.join(b, d)) for d in cmp.common_dirs)


def cf_counting(u):
    """The ColdFire's frame interrupt count (REMOTE's trace) advances: for an image without LOAD METER, whose
    request STALLs. It says nothing about the DSP."""
    base = struct.unpack(">I", ev.read_bytes(u.ctrl, 16, 4))[0]
    a = struct.unpack(">I", ev.peek(u.peek1, base, 4))[0]
    time.sleep(0.5)
    return struct.unpack(">I", ev.peek(u.peek1, base, 4))[0] != a


def wait_running(u, timeout=90.0):
    """Seconds until LOAD METER's health rule holds (the DSP's frame count advances, the frame interrupt keeps its
    rate), or None at the timeout. The count is 0 a second for a while after a project load or a boot: a phase that
    starts first reads a stopped DSP (18 Nov 2026: `pc-soak`, `kits-identity` and `scenes-sweep` each failed in under
    3 s, back to back, right after a load)."""
    import load_meter
    t0 = time.monotonic()
    why = "no reading"
    while time.monotonic() - t0 < timeout:
        try:
            ok, why = load_meter.healthy(u.dev)
            if ok:
                return time.monotonic() - t0
        except (SystemExit, Exception) as e:  # noqa: BLE001
            why = str(e)
            if "Pipe error" in why:                 # no LOAD METER in this image
                try:
                    if cf_counting(u):
                        print("no LOAD METER in this image: the ColdFire frame count advances; the DSP is not read")
                        return time.monotonic() - t0
                except (SystemExit, Exception):  # noqa: BLE001
                    pass
        time.sleep(1.0)
    print(f"the unit is not running normally after {timeout:.0f} s: {why}")
    return None


PARK_PROGRAM = 112      # bank H (8 banks a MIDI program change reaches, 16 programs each): no project of ours has a layout there


def park_on_unused_bank(u, channel=1, program=PARK_PROGRAM):
    """Leaving DISK MODE reloads every bank but the current one (docs/firmware/PARTS.md section 8: mask 0xfffb, the
    power-up's path too), so a bank edited in the files that was current when the unit entered DISK MODE keeps its old
    RAM (27 Nov 2026: pattern A01 read trigs on all eight tracks after a load of a project with T1 only; the panel's
    own PROJECT > LOAD, which loads all banks, showed T1 only). A program change to a bank the project does not use,
    sent before COMMAND 1, makes the reload read the edited banks. Needs MIDI program change receive on in the project
    that is loaded now; without it the unit stays where it is and this says so."""
    try:
        import ot_midi
        out = ot_midi.Out("Elektron Octatrack DPS-1")
        out.send([0xC0 | (channel - 1), program & 0x7f])
    except Exception as e:  # noqa: BLE001
        print(f"could not send a program change to park the unit on an unused bank ({e}): a bank that is current will keep its old content")
        return False
    want = (program // 16, program % 16)
    t0 = time.monotonic()
    while time.monotonic() - t0 < 5.0:
        try:
            b = ev.peek(u.peek1, ev.BANK_ADDR, 2)
            if (b[0], b[1]) == want:
                time.sleep(1.0)
                return True
        except (SystemExit, Exception):  # noqa: BLE001
            pass
        time.sleep(0.1)
    print("the unit did not move to bank H (program change receive off in the loaded project?): a bank that is current will keep its old content")
    return False


def cmd_load(a):
    src = os.path.abspath(a.project)
    if not os.path.isfile(os.path.join(src, "project.work")):
        sys.exit(f"{src} has no project.work")
    if "/" in a.name or a.name in ("", ".", ".."):
        sys.exit("--name is a directory name under PRESETS")
    u = Unit()
    head0 = ev.Events(u.ctrl).head()
    park_on_unused_bank(u)
    enter_disk(u)
    # Copy beside the old project, compare, and only then swap: a copy that fails partway leaves the old one whole.
    dst = os.path.join(CARD, "PRESETS", a.name)
    new, old = dst + ".NEW", dst + ".OLD"
    for d in (new, old):            # left by an earlier run that stopped between its steps
        if os.path.isdir(d):
            shutil.rmtree(d)
    try:
        shutil.copytree(src, new)
        subprocess.run(["dot_clean", "-m", new], check=True)
        subprocess.run(["sync"], check=True)
        same = same_tree(src, new)
    except (OSError, subprocess.CalledProcessError) as e:
        same, why = False, str(e)
    else:
        why = "the files differ"
    if not same:
        shutil.rmtree(new, ignore_errors=True)
        sys.exit(f"the copy of {src} to {new} failed ({why}); PRESETS/{a.name} is unchanged and the unit is still in DISK MODE")
    if os.path.isdir(dst):
        os.rename(dst, old)
    os.rename(new, dst)
    if os.path.isdir(old):
        shutil.rmtree(old)
    if a.audio:                     # samples the project names as ../AUDIO/<file>: into the set's AUDIO folder
        adst = os.path.join(CARD, "PRESETS", "AUDIO")
        os.makedirs(adst, exist_ok=True)
        for f in sorted(os.listdir(a.audio)):
            shutil.copy2(os.path.join(a.audio, f), os.path.join(adst, f))
            if os.path.getsize(os.path.join(adst, f)) != os.path.getsize(os.path.join(a.audio, f)):
                sys.exit(f"the copy of {f} to PRESETS/AUDIO failed; the unit is still in DISK MODE")
        subprocess.run(["dot_clean", "-m", adst], check=True)
        print(f"card: PRESETS/AUDIO has {', '.join(sorted(os.listdir(a.audio)))}")
    subprocess.run(["sync"], check=True)
    print(f"card: PRESETS/{a.name} equals {src}")
    leave_disk(u)
    if not u.wait_present(a.wait):
        sys.exit(f"the unit did not answer {a.wait} s after leaving DISK MODE")
    r = ev.Events(u.ctrl, from_start=True)
    r.seen = head0                  # records written by this reload only
    try:
        rec = r.wait_for(("NEWPROJ", "LOADMASK"), timeout=a.wait)
    except TimeoutError as e:
        print(f"the unit did not reload the project ({e}); is {a.name} the project it has loaded?")
        return 1
    print("the unit reloaded the project:", rec["name"], rec["arg"])
    t = wait_running(u)
    if t is None:
        return 1
    print(f"the DSP's frame count advances {t:.1f} s after the reload record")
    return 0


LIST_CAPS = (32, 96)            # REMIX SWITCH's NMAX: 32 in images before the cap was raised, 96 since


def list_full(names):
    return len(names) in LIST_CAPS


def wait_list(u, name=None, timeout=45):
    """REMIX SWITCH's list once the scan has filled it (a few seconds after COMMAND 4, and after DISK MODE ends).
    A full list (NMAX names) returns at once: a name missing from it may be past the cap, not still coming."""
    t0 = time.monotonic()
    while True:
        names = ev.remixes(u.ctrl, u.peek1)
        if names and (name is None or name.encode() in names or list_full(names)):
            return names
        if time.monotonic() - t0 > timeout:
            return names
        time.sleep(1.0)


def cmd_copy(a):
    u = Unit()
    if not a.files:                 # rescan only: no DISK MODE, so the unit's project is not reloaded
        if not u.command(ev.CMD_SCAN):
            sys.exit("COMMAND 4 refused")
        print([n.decode() for n in wait_list(u)])
        return 0
    enter_disk(u)
    dst = os.path.join(CARD, "BRAIN", "REMIXES")
    for f in a.files:
        d = os.path.join(dst, os.path.basename(f))
        shutil.copyfile(f, d)
        subprocess.run(["dot_clean", "-m", dst], check=True)
        if not filecmp.cmp(f, d, shallow=False):
            sys.exit(f"{d} differs from {f}")
        print("card:", os.path.basename(f))
    n_rmx = sum(1 for f in os.listdir(dst) if f.upper().endswith(".RMX") and not f.startswith("._"))
    if n_rmx > min(LIST_CAPS):
        print(f"WARNING: {n_rmx} .RMX files in /BRAIN/REMIXES; an image lists only the first {min(LIST_CAPS)} "
              f"(older images) or {max(LIST_CAPS)} the card's directory gives it, so newer files may be missing from its list")
    subprocess.run(["sync"], check=True)
    leave_disk(u)
    if not u.wait_present(a.wait):
        sys.exit("the unit did not answer after leaving DISK MODE")
    for _ in range(30):             # refused while COMMAND 2's routine is still pending
        if u.command(ev.CMD_SCAN):
            break
        time.sleep(1.0)
    else:
        sys.exit("COMMAND 4 refused for 30 s")
    names = wait_list(u)
    print([n.decode() for n in names])
    return 0


IMAGE_NAME_SCAN = (0x40ae0000, 0x40b70000)       # the resident runtime (RMT_TRACE, LOAD METER, DLPUMP's cells are in it)


def running_image(u, want=None):
    """The distinct `OCTABAM…` names in the resident runtime, sorted: the running image's own (`<REMIX> <BUILD>`, REMIX
    SWITCH's OSW_SELF), and any other name the range happens to hold. `one_name` says whether that is unambiguous.
    The ring fingerprint is the same for two builds that differ only in DSP code; this tells them apart (20 Nov 2026).
    About 1 minute: 2,400 PEEKs."""
    import re
    lo, hi = IMAGE_NAME_SCAN
    buf, a = b"", lo
    while a < hi:
        try:
            d = ev.peek(u.peek1, a, 248)
        except (SystemExit, Exception):  # noqa: BLE001
            d = b"\0" * 248
        buf += d
        a += len(d) or 248
    # REMIX SWITCH keeps file names (the saved choice) as `OCTABAM P1.RMX`; the image's own name has no `.RMX` (22 Nov 2026: a unit on
    # N1 read as `OCTABAM P1.RMX`). A bare `OCTABAM` is the start of a longer string cut by the scan, not a name.
    # 24 characters after OCTABAM: a file name such as `OCTABAM-VRB 05.RMX` must be read whole, or a capture cut before
    # `.RMX` would pass the filter as a name of its own.
    found = {m.group().decode() for m in re.finditer(rb"OCTABAM[ -~]{0,24}", buf)}
    if want and want.encode() in buf:      # an image whose name does not start with OCTABAM (V06-RIG)
        found.add(want)
    return sorted(n for n in found if ".RMX" not in n.upper() and len(n) > len("OCTABAM"))


def one_name(names):
    """The running image's name when the scan found exactly one, else None. More than one distinct name (another
    image's name in the range, REMIX SWITCH's file list for one) is ambiguous: the scan cannot say which is running."""
    return names[0] if len(names) == 1 else None


def cmd_image(a):
    names = running_image(Unit())
    if len(names) == 1:
        print(names[0])
        return 0
    print(f"ambiguous: {len(names)} names in 0x40ae0000..0x40b70000: {names}" if names
          else "no image name found in 0x40ae0000..0x40b70000")
    return 1


LEDGER = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "out", "hw", "boot_ledger.tsv")


def ledger(requested, prior, result, seconds, mbox="-"):
    """One line a COMMAND 3 boot: time, the image asked for, the unit's state before it, the outcome, seconds waited,
    and REMIX SWITCH's mailbox as read once the unit answered (`mailbox_text`; `-` when it was not read).
    The retries of a freeze and a fall-back skip the per-run logs, so this is the only complete count of them."""
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with open(LEDGER, "a") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{requested}\t{prior}\t{result}\t{seconds:.0f}\t{mbox}\n")


MBOX = 0x41200000           # REMIX SWITCH's mailbox (modules/remix-switch/osw.inc, OSW_MBOX's cached alias), 88 bytes


def mailbox(u):
    """REMIX SWITCH's mailbox. It survives the soft reset. The gate rewrites STATUS at every boot: `RUN ` on the
    boot a handover started, `NONE` on any other, or the reason the stage was refused (HASH, SIZE, BVER), which
    is what a fall-back to the flashed image leaves; HUNG after a watchdog reset or a power-on that found BOOT. RSR is
    the reset status at this boot (POR 0x08, SOFT 0x20, WDRCORE 0x02; 0 from an image older than the field). REREADS: how many times the last switch's read differed and was read again. RESET, NAME and PARK are written only by the switcher, so
    after a power-cycle that followed a hang they still describe the switch that hung."""
    import struct
    raw = ev.peek(u.peek1, MBOX, 88)
    word = lambda o: struct.unpack(">I", raw[o:o + 4])[0]
    text = lambda o, n: raw[o:o + n].split(b"\0")[0].decode("ascii", "replace")
    return dict(magic=word(0), len=word(4), status=text(16, 4), reset=text(20, 4), name=text(24, 32),
                park=word(56), flash=text(68, 16), escape=raw[87], rsr=raw[86], rereads=raw[85], raw=raw.hex())


def mailbox_text(u):
    try:
        m = mailbox(u)
    except (SystemExit, Exception) as e:  # noqa: BLE001
        return f"unread:{e}"
    return f"status={m['status']} reset={m['reset']} park={m['park']} name={m['name']} flash={m['flash']}"


STAGE = 0x41201000         # REMIX SWITCH's staged image (OSW_IMG's cached alias)


def cmd_stage(a):
    """The staged image as the unit holds it against the .RMX it was read from. The gate's hash refuses a
    stage that changed (HASH): this says which bytes and bits. The stage stays as it was until the next
    switch reads a file into it."""
    want = open(a.file, "rb").read()
    u = Unit()
    got, at = b"", 0
    while at < len(want):
        n = min(a.chunk, len(want) - at)
        got += ev.peek(u.peek1, STAGE + at, n)
        at += n
    diffs = [(i, want[i], got[i]) for i in range(len(want)) if want[i] != got[i]]
    print(f"{len(want):,} bytes compared at {STAGE:#x}: {len(diffs)} differ")
    for i, w, g in diffs[:a.show]:
        x = w ^ g
        print(f"  {STAGE + i:#010x} (+{i:#x})  file {w:02x}  unit {g:02x}  xor {x:02x}"
              f"  {'set' if g & x else 'cleared'} bit(s) {[b for b in range(8) if x >> b & 1]}")
    if a.dump:
        open(a.dump, "wb").write(got)
    return 0 if not diffs else 1


def cmd_mailbox(a):
    m = mailbox(Unit())
    for k in ("status", "reset", "park", "name", "flash", "magic", "len", "escape", "rsr", "rereads"):
        print(f"{k:7} {m[k]:#x}" if isinstance(m[k], int) else f"{k:7} {m[k]}")
    print("raw    ", m["raw"])
    return 0


def prior_state(u):
    """healthy or stalled (the DSP count is not advancing), and the ring fingerprint, for the ledger. Not the name scan:
    that is about a minute of PEEKs, and boot already reads the name once the unit is back."""
    import load_meter
    try:
        ok, _ = load_meter.healthy(u.dev)
        return ("healthy" if ok else "stalled") + ":" + "/".join(u.fingerprint())
    except (SystemExit, Exception):  # noqa: BLE001
        return "unknown"


def cmd_boot(a):
    u = Unit()
    t_start = time.monotonic()
    prior = prior_state(u)
    before = u.fingerprint()
    if a.name.encode() not in wait_list(u, a.name, timeout=5):
        u.command(ev.CMD_SCAN)      # a fresh image's list stays empty until a scan
        time.sleep(2)               # let the scan replace the old list before a full one is believed
        names = wait_list(u, a.name)
        if a.name.encode() not in names and list_full(names):
            ledger(a.name, prior, "not-listed-full", time.monotonic() - t_start)
            sys.exit(f"{a.name}: not in the unit's list, which is full ({len(names)} names, the image's cap): "
                     f"move older .RMX files out of /BRAIN/REMIXES (the last listed is {names[-1].decode()})")
    if not ev.boot(u.cmd1, u.ctrl, u.peek1, a.name, once=a.once):
        ledger(a.name, prior, "refused", time.monotonic() - t_start)
        sys.exit(f"{a.name}: refused or not in the unit's list (run `copy` or COMMAND 4 first)")
    print(f"COMMAND {5 if a.once else 3} taken for {a.name}; waiting for the unit to leave and return (up to {a.wait} s)")
    if not u.wait_present(a.wait, gone_first=True):
        if u.present():
            # never left the bus: REMIX SWITCH refused before its reset. With the DSP stopped, osw_quiesce clears
            # MAGIC and shows DSP STOPPED: REBOOT; RESET then still reads SPIN, the last path it reached.
            mbox = mailbox_text(u)
            print(f"the unit never left the bus: the switch was refused before the reset ({mbox}); "
                  "a stopped DSP shows DSP STOPPED: REBOOT")
            ledger(a.name, prior, "refused-no-reset", time.monotonic() - t_start, mbox)
            return 1
        print(f"STOPPED ON THE BOOT SCREEN? no answer in {a.wait} s: power-cycle the unit"
              + ("" if a.once else " (it boots this image again at power-on: hold FUNC and choose EXIT to skip it)")
              + ", then `ot_card.py mailbox` before any switch, and record both in FAILURE_MODES.md")
        ledger(a.name, prior, "no-return", time.monotonic() - t_start)
        return 1
    mbox = mailbox_text(u)
    print("mailbox:", mbox)
    t = wait_running(u)
    if t is None:
        ledger(a.name, prior, "returned-not-running", time.monotonic() - t_start, mbox)
        return 1
    after = u.fingerprint()
    print(f"the DSP's frame count advances {t:.1f} s after the unit returned")
    want = a.name[:-4] if a.name.endswith(".RMX") else a.name
    names = running_image(u, want)
    got = one_name(names)
    if got is None and want in names:
        # several names in the range, the one asked for among them: not proof, not a failure
        print(f"running image: not confirmed ({len(names)} names found: {names}); the fingerprint below is the check")
        ledger(a.name, prior, "returned-unconfirmed", time.monotonic() - t_start, mbox)
    else:
        print(f"running image: {got}" + ("" if got == want else f"  (asked for {want}: the switch fell back or did not happen)"))
        ledger(a.name, prior, "returned" if got == want else f"fell-back:{got}", time.monotonic() - t_start, mbox)
        if got != want:
            return 1
    print("fingerprint", before, "->", after, "(changed)" if after != before else "(same: the image did not change, or both share addresses)")
    time.sleep(a.settle)
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fingerprint")
    sub.add_parser("image")
    p = sub.add_parser("stage", help="compare REMIX SWITCH's staged image with the .RMX it was read from (after a HASH refusal)")
    p.add_argument("file")
    p.add_argument("--chunk", type=int, default=248)
    p.add_argument("--show", type=int, default=200)
    p.add_argument("--dump", help="also write the unit's bytes here")
    sub.add_parser("mailbox", help="REMIX SWITCH's mailbox; after a power-cycle that followed a hang, read it before any switch")
    p = sub.add_parser("load")
    p.add_argument("project")
    p.add_argument("--name", default=DEFAULT_NAME)
    p.add_argument("--audio", default="", help="a folder whose files go to the set's AUDIO folder too")
    p.add_argument("--wait", type=float, default=90.0)
    p = sub.add_parser("copy")
    p.add_argument("files", nargs="*", help="none: only rescan the list")
    p.add_argument("--wait", type=float, default=90.0)
    p = sub.add_parser("boot")
    p.add_argument("name")
    p.add_argument("--once", action="store_true",
                   help="COMMAND 5: boot it without saving it as the image a power-on boots (for test images)")
    p.add_argument("--wait", type=float, default=150.0)
    p.add_argument("--settle", type=float, default=BOOT_SETTLE,
                   help="seconds to wait after the unit has returned (0 for none): DISK MODE entered sooner can miss")
    a = ap.parse_args()
    if a.cmd == "image":
        return cmd_image(a)
    if a.cmd == "mailbox":
        return cmd_mailbox(a)
    if a.cmd == "stage":
        return cmd_stage(a)
    if a.cmd == "fingerprint":
        print(*Unit().fingerprint())
        return 0
    return {"load": cmd_load, "copy": cmd_copy, "boot": cmd_boot}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
