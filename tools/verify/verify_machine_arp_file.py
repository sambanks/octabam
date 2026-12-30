#!/usr/bin/env python3
"""MACHINE ARP's settings in the project (modules/machine-arp/file.c), in a built image under the ColdFire port.

    python3 tools/verify/verify_machine_arp_file.py REMIX

Builds the remix, makes the image's own empty project (ot_fresh) and boots it. A Part's settings are 324 bytes
(modules/machine-arp/arp.h ArPart).

1. The saved Part, through stock's own entries: Part Save copies Part 1's settings to its saved copy; changed, Part
   Reload brings them back; Part Copy, the undo snapshot and Part Paste carry them to Part 2; the undo gives Part 2
   its own again; Part Clear starts Part 1 new
   (every track's placed notes stay when the scale changes). Part 2 is left alone by all but the paste.
2. SAVE CUR BANK and RELOAD CUR BANK (the PROJECT menu, bank 1): bank 1's Part 1 is back as stored, bank 2's keeps
   its later values, and arp.work and arp.strd on the card say the same.
3. SAVE PROJECT, then the card booted again: the same settings, and ar_any set, so the arp plays. With KITS, kits.work
   is version 4 and holds a new Part's block.
4. A project without arp.work: every track at zero (it plays as before the module), ar_any clear. Version 1 (64 bytes a
   Part): the arps as they were, WAVE's chord names as the nearest shape, KEY OFF as not in the scale. A damaged arp.work: the same, and it is not
   written over at a save.
"""
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/verify"), str(ROOT / "tools/emu")]
from remix import registry  # noqa: E402
import emu_card  # noqa: E402
import page_port as vt  # noqa: E402
import verify_lfo_phase_smooth as lps  # noqa: E402

OUT = ROOT / "out/machine-arp/file-gate"
PART, SET = 324, 64 * 324
V1 = 4096
# tracks 1 and 2, all in range: mode speed range nlen shape voice flags spare
TAKE = bytes([1, 2, 2, 8, 3, 0x11, 2, 0]) + bytes([3, 1, 4, 16, 40, 2, 5, 0])
LATER = bytes([2, 3, 1, 4, 7, 1, 0, 0])
OTHER = bytes([4, 0, 3, 2, 1, 0, 0, 0])
NEW = (bytes(6) + b"\2" + bytes(1)) * 8 + (bytes(2) + b"\2" + bytes(1)) * 8 + bytes(PART - 96)      # flags: the notes stay
FAILS = 0


def check(name, ok, detail=""):
    global FAILS
    FAILS += not ok
    print(f"  [{'PASS' if ok else 'FAIL'}] machine-arp file: {name}" + (f": {detail}" if detail else ""), flush=True)


def read(path):
    return path.read_bytes() if path.is_file() else b""


def project_file(card, name):
    files = emu_card.extract_image(read(card)) if card.is_file() else {}
    return next((v for k, v in files.items() if k.lower().endswith(f"/{lps.PROJECT.lower()}/{name}")), b"")


def parts(image, card, sym):
    d = OUT / "parts"
    d.mkdir()
    tab, sav, steps = sym["ar_set"], sym["ar_sav"], []

    def step(kind, arg):
        steps.extend(["--step", f"-:{kind}:{arg}"])

    def dump(tag):
        step("dump", f"{tab:#x},{2 * PART}={d / (tag + '.tab')};{sav:#x},{2 * PART}={d / (tag + '.sav')}")

    step("poke", lps.pokes(tab, TAKE) + ";" + lps.pokes(tab + PART, OTHER))
    step("call", "0x4004a908,0")
    dump("saved")
    step("poke", lps.pokes(tab, LATER))
    step("call", "0x4004aab4,0")
    dump("reloaded")
    step("call", "0x4002932c,0")
    step("call", "0x400292a0,0,1")
    step("call", "0x40029b78,1")
    dump("pasted")
    step("call", "0x40029a4c,0x460bf218,1")
    dump("undone")
    step("call", "0x4004a9d0,0")
    dump("cleared")
    script = d / "quit.script"
    script.write_text("1500 quit\n")
    rc = lps.emu(image, card, *steps, "--live-script", script, log=d / "log")
    check("the Part run", rc == 0, f"exited {rc}")
    got = {t: (read(d / f"{t}.tab"), read(d / f"{t}.sav")) for t in ("saved", "reloaded", "pasted", "undone", "cleared")}
    part = lambda b, p: b[p * PART:(p + 1) * PART]                                  # noqa: E731
    pad = lambda b: b + bytes(PART - len(b))                                        # noqa: E731
    check("Part Save: Part 1's in its saved copy, Part 2's untouched",
          part(got["saved"][1], 0) == pad(TAKE) and part(got["saved"][1], 1) == bytes(PART))
    check("Part Reload: Part 1 back, Part 2 untouched",
          part(got["reloaded"][0], 0) == pad(TAKE) and part(got["reloaded"][0], 1) == pad(OTHER))
    check("Part Paste: Part 1's in Part 2", part(got["pasted"][0], 1) == pad(TAKE))
    check("its undo: Part 2's own again", part(got["undone"][0], 1) == pad(OTHER))
    check("Part Clear: Part 1 starts new, Part 2 untouched",
          part(got["cleared"][0], 0) == NEW
          and part(got["cleared"][0], 1) == pad(OTHER))


def menu(t, rows, last):
    out = []
    for key, gap in [(0x1C, 1000), (0x21, 700)] + [(0x20, 300)] * rows + [(0x31, 1500), (0x31, last)]:
        out += vt.tap(t, key)
        t += 40 + gap
    return out + vt.tap(t, 0x32), t + 100


def banks(image, card, sym):
    d = OUT / "bank"
    d.mkdir()
    tab, dirty = sym["ar_set"], sym["ar_dirty"]
    poke = lambda a, b: f"poke {lps.pokes(tab, a)};{lps.pokes(tab + 4 * PART, b)};{dirty:#x}=1"      # noqa: E731
    lines = [(2200, poke(TAKE, OTHER))]
    store, t = menu(2400, 9, 15000)
    lines += store + [(t, poke(LATER, LATER))]
    back, t = menu(t + 200, 10, 15000)
    lines += back
    script = d / "bank.script"
    vt.page_script(script, lines, midi=False)
    rc = lps.emu(image, card, "--live-script", script, "--mem-dump", f"{tab:#x},{8 * PART}={d / 'tab'}",
                 "--card-out", d / "card.img", log=d / "log")
    t = read(d / "tab")
    check("the bank run", rc == 0, f"exited {rc}")
    check("RELOAD CUR BANK: bank 1's Part 1 as stored", t[:16] == TAKE, t[:16].hex())
    check("RELOAD CUR BANK: bank 2 keeps its later values", t[4 * PART:4 * PART + 8] == LATER, t[4 * PART:4 * PART + 8].hex())
    for ext in ("work", "strd"):
        f = project_file(d / "card.img", f"arp.{ext}")
        check(f"arp.{ext}: bank 1's Part 1 as stored", len(f) == 16 + 2 * SET and f[16:32] == TAKE, f"{len(f)} B")


def project(image, card, sym):
    d = OUT / "project-save"
    d.mkdir()
    tab = sym["ar_set"]
    lines = [(2200, f"poke {lps.pokes(tab, TAKE)};{sym['ar_dirty']:#x}=1")]
    save, _t = menu(2400, 1, 30000)
    script = d / "save.script"
    vt.page_script(script, lines + save, midi=False)
    rc = lps.emu(image, card, "--live-script", script, "--card-out", d / "card.img", log=d / "save.log")
    check("the save run", rc == 0, f"exited {rc}")
    for ext in ("work", "strd"):
        f = project_file(d / "card.img", f"arp.{ext}")
        check(f"SAVE PROJECT writes arp.{ext}", f[:12] == b"ARPM" + struct.pack(">II", 2, 2 * SET)
              and struct.unpack(">I", f[12:16])[0] == zlib.crc32(f[16:]) and f[16:32] == TAKE, f"{len(f)} B")
    kits = next((v for k, v in emu_card.extract_image(read(d / "card.img")).items() if k.lower().endswith("/kits/kits.work")), b"")
    if kits:                                            # a new project's Kits keep the block, so version 4
        rec = (len(kits) - 416) // 256
        check("kits.work: version 4, Kit 1's block a new Part's", kits[4:8] == struct.pack(">I", 4)
              and kits[416 + rec - PART:416 + rec] == NEW, f"v{kits[7]} {kits[416 + rec - PART:416 + rec][:16].hex()}")
    any_, got = boot(image, d / "card.img", sym, d / "again")
    check("the card booted again has them, and the arp is on", got[:16] == TAKE and any_ == 1, f"{got[:16].hex()} {any_}")


def boot(image, card, sym, at):
    script = at.with_suffix(".script")
    script.write_text("1500 quit\n")
    lps.emu(image, card, "--live-script", script, "--mem-dump",
            f"{sym['ar_set']:#x},{SET}={at}.tab;{sym['ar_any']:#x},1={at}.any", log=at.with_suffix(".log"))
    got = read(pathlib.Path(f"{at}.any"))
    return (got[0] if got else -1), read(pathlib.Path(f"{at}.tab"))


def damaged(image, card, sym):
    any_, got = boot(image, card, sym, OUT / "none")
    check("no arp.work: every track at zero, the arp off", any_ == 0 and got == bytes(SET))
    d = OUT / "damaged"
    d.mkdir()
    shutil.copytree(OUT / "project", d / "project")
    bad = struct.pack(">4sIII", b"ARPM", 2, 2 * SET, 1) + TAKE + bytes(2 * SET - 16)
    (d / "project/arp.work").write_bytes(bad)
    img, _ = emu_card.stage_project(d / "project", "OCTABAM", lps.PROJECT, tree=d / "tree")
    (d / "card.img").write_bytes(img)
    script = d / "save.script"
    save, _t = menu(2400, 1, 30000)
    vt.page_script(script, [(2200, f"poke {sym['ar_dirty']:#x}=1")] + save, midi=False)
    lps.emu(image, d / "card.img", "--live-script", script, "--card-out", d / "after.img",
            "--mem-dump", f"{sym['ar_set']:#x},{SET}={d / 'tab'}", log=d / "log")
    check("a damaged arp.work: nothing loaded, the file kept",
          read(d / "tab") == bytes(SET) and project_file(d / "after.img", "arp.work") == bad)


def version1(image, card, sym):
    """arp.work version 1: mode speed range nlen chord key scale, eight bytes a track. WAVE's chord 3 is a major triad
    (0 4 7 12), 33 the second saved chord; KEY 1 was OFF."""
    d = OUT / "version1"
    d.mkdir()
    shutil.copytree(OUT / "project", d / "project")
    body = bytes([1, 2, 2, 8, 3, 0, 0, 0, 3, 1, 4, 16, 33, 1, 0, 0]) + bytes(2 * V1 - 16)
    (d / "project/arp.work").write_bytes(struct.pack(">4sIII", b"ARPM", 1, 2 * V1, zlib.crc32(body)) + body)
    img, _ = emu_card.stage_project(d / "project", "OCTABAM", lps.PROJECT, tree=d / "tree")
    (d / "card.img").write_bytes(img)
    any_, got = boot(image, d / "card.img", sym, d / "loaded")
    want = bytes([1, 2, 2, 8, 10, 0, 0, 0, 3, 1, 4, 16, 33, 0, 1, 0]) + bytes(SET - 16)
    check("version 1 read: the arps, the chords, KEY OFF", any_ == 1 and got == want, f"{got[:16].hex()} {any_}")


def main():
    remix = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REMIX", "machine-arp")
    if "MACHINE ARP" not in registry.remix(remix).modules:
        print(f"  [ -- ] verify_machine_arp_file: {remix} carries no MACHINE ARP")
        return 0
    if not lps.EMU.is_file():
        print(f"  [SKIP] verify_machine_arp_file: needs the port ({lps.EMU.relative_to(ROOT)}, make emu-cf)")
        return 0
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    env = dict(os.environ, REMIX=remix, XBUS="1", SPEC="1")
    subprocess.run([sys.executable, "tools/build/build_bus.py"], cwd=ROOT, env=env, stdout=subprocess.DEVNULL,
                   check=True)
    image = OUT / "mainos.bin"
    shutil.copy2(ROOT / "out/mainos_bus.bin", image)
    nm = subprocess.check_output(["m68k-elf-nm", str(ROOT / "out/platform/runtime/runtime.elf")], text=True)
    sym = {n: int(a, 16) for a, n in re.findall(r"^([0-9a-f]+) [A-Za-z] (ar_\w+)$", nm, re.M)}
    shutil.copytree(vt.fresh(OUT, image), OUT / "project")
    card, _ = emu_card.stage_project(OUT / "project", "OCTABAM", lps.PROJECT, tree=OUT / "tree")
    (OUT / "card.img").write_bytes(card)
    with ThreadPoolExecutor(4) as pool:
        for job in [pool.submit(f, image, OUT / "card.img", sym) for f in (parts, banks, project, damaged, version1)]:
            job.result()
    print(f"verify_machine_arp_file: {FAILS} failed checks")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
