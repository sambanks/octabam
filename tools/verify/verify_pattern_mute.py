#!/usr/bin/env python3
"""PATTERN MUTE under the port: two mute layers, the word stock reads is their OR.

    python3 tools/verify/verify_pattern_mute.py REMIX [--project DIR]

One load of the project (any project with pattern A01 current; the copy's TRACK_MUTE_MASK and
MIDI_TRACK_MUTE_MASK are set to 127 and 255 first, and every audio track of the current bank's first two
patterns gets a one-shot trig on steps 1 and 2), then one forked scenario per gesture, each ending in a dump
of the mute words, their SRAM mirrors, the unit's layer state, pm_tab, the CS1 copy and the current bank's
pattern records:

  global      FUNC+T1                      GLOBAL layer: word, layer and mirror agree; the step 1-2 one-shots
                                           mute nothing (until 16 Nov 2026 the PATTERN layer was the one-shot
                                           mask's low byte: sambanks/octabam#1143)
  layer       FUNC tapped twice            the layer flag flips (two presses inside 300 ms on DTCN3)
  combo       FUNC+T1, FUNC+T2 inside 300 ms   the layer does not flip; both GLOBAL mutes toggle
  pattern     double FUNC, FUNC+T8         PATTERN layer: word = GLOBAL | PATTERN, mirror keeps GLOBAL,
                                           pm_tab and its CS1 copy hold track 8, the bank is marked edited,
                                           every one-shot is where the fixture put it
  away        pattern, then PATTERN+trig 2 the other pattern has no PATTERN mutes: word back to GLOBAL
  back        away, then PATTERN+trig 1    A01's PATTERN layer returns
  midi        MIDI, FUNC+T1, double FUNC,  GLOBAL then PATTERN on the MIDI word; pm_tab's MIDI byte
              FUNC+T1
  save        pattern, then SAVE PROJECT   PMUTE.WORK carries the PATTERN bit, the bank file keeps the
                                           one-shots, project.work's TRACK_MUTE_MASK stays the GLOBAL byte

The setting ENABLED is on in every scenario above: BRAIN/card.work holds it where the remix has BRAIN, and the
test remixes build it in. With BRAIN, three more turn it off in the value table with a live-script poke:

  off         setting off, double FUNC,    stock: the layer does not flip, T8's mute goes to the GLOBAL layer
              FUNC+T8                      and the mirror, the key holds no second colour
  hide        pattern, then setting off    the word drops A01's PATTERN mute; pm_tab keeps it
  show        hide, then setting on        A01's PATTERN mute is applied again

SKIPs without the port or a project.
"""
from __future__ import annotations

import argparse
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import toolpath  # noqa: E402,F401
from remix import registry  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
EMU = ROOT / "out/emu/ot_emu"
PY = ROOT / ".venv/bin/python3"
OUT = ROOT / "out/patternmute_verify"
IMAGE = ROOT / "out/mainos_bus.bin"
ELF = ROOT / "out/platform/runtime/runtime.elf"

BANK0, BANK_STRIDE = 0x400E21E0, 0x9B340
PAT_STRIDE, REC_OFF, REC_STRIDE = 0x8ED8, 31, 2330
CS1_PAT, EDIT_FLAG = 0x1001614E, 0x100F8598
FUNC, T1, T8, NO, MIDI, PATTERN, TRIG1, TRIG2 = 0x2D, 0x10, 0x17, 0x32, 0x35, 0x2E, 0x00, 0x01
PROJ, RIGHT, DOWN, YES = 0x1C, 0x21, 0x20, 0x31

PM_CS1, PM_CS1_LEN, PM_MAGIC = 0x100FBDC0, 0x30, 0x504D4353   # 'PMCS': the current bank's PATTERN layer in CS1
ONESHOT = 0x18                                  # ot_project.set_pattern_trig's mask offset: the one-shot mask
WORDS = ((0x80000008, 4), (0x8000000C, 4), (0x100B14D4, 4), (0x100B14D8, 4), (EDIT_FLAG, 4))
SYMS = ("pm_gl_a", "pm_gl_m", "pm_pa", "pm_pm", "pm_ef_a", "pm_ef_m")
LAYER_B = 0x100B14DD                            # battery SRAM: bit 0 = PATTERN layer
LED_CD, LED_BM, CUR_TRACK = 0x460BA9CC, 0x460BA9AE, 0x80000000


class Script:
    def __init__(self):
        self.t, self.lines = 1500.0, []

    def send(self, x, gap=60):
        self.lines.append(f"{self.t:.0f} {x}")
        self.t += gap

    def dn(self, k, gap=60):
        self.send(f"key {k:#x} down", gap)

    def up(self, k, gap=300):
        self.send(f"key {k:#x} up", gap)

    def tap(self, k, gap=300):
        self.dn(k, 40)
        self.up(k, gap)

    def text(self):
        return "\n".join(self.lines + [f"{self.t + 1500:.0f} quit"]) + "\n"


def start(s):
    s.tap(NO, 500)


def func_t(s, t):
    s.dn(FUNC, 120)
    s.tap(t, 200)
    s.up(FUNC, 400)


def double_func(s):
    """FUNC tapped, then pressed again inside the stock window (14 UI ticks); the second press stays down."""
    s.dn(FUNC, 50)
    s.up(FUNC, 80)
    s.dn(FUNC, 120)


def pattern_key(s, trig):
    s.dn(PATTERN, 120)
    s.tap(trig, 200)
    s.up(PATTERN, 500)


def sc_global(s):
    start(s); func_t(s, T1)


def sc_layer(s):
    start(s)
    s.dn(FUNC, 50); s.up(FUNC, 80); s.dn(FUNC, 50); s.up(FUNC, 500)


def sc_combo(s):
    """FUNC+T1 then FUNC+T2, the second FUNC press 160 ms after the first: a pair stock code would count."""
    start(s)
    s.dn(FUNC, 40); s.dn(T1, 40); s.up(T1, 40); s.up(FUNC, 40)
    s.dn(FUNC, 40); s.dn(T1 + 1, 40); s.up(T1 + 1, 40); s.up(FUNC, 600)


def sc_pattern(s):
    start(s); double_func(s); s.tap(T8, 200); s.up(FUNC, 600)


def sc_away(s):
    sc_pattern(s); pattern_key(s, TRIG2)


def sc_back(s):
    sc_away(s); pattern_key(s, TRIG1)


def sc_midi(s):
    start(s); s.tap(MIDI, 600); func_t(s, T1)
    double_func(s); s.tap(T1, 200); s.up(FUNC, 600)


def sc_save(s):
    sc_pattern(s)
    s.tap(PROJ, 1000); s.tap(RIGHT, 700); s.tap(DOWN, 500); s.tap(YES, 1100); s.tap(YES, 30000)


SETTING = None                                  # the ENABLED value's address in BRAIN's table (None: built in)


def set_on(s, on):
    s.send(f"poke {SETTING + 3:#x}={int(on)}", 300)


def sc_off(s):
    start(s); set_on(s, False); double_func(s); s.tap(T8, 200); s.up(FUNC, 600)


def sc_hide(s):
    sc_pattern(s); set_on(s, False)


def sc_show(s):
    sc_hide(s); set_on(s, True)


SCENARIOS = {"global": sc_global, "layer": sc_layer, "combo": sc_combo, "pattern": sc_pattern, "away": sc_away,
             "back": sc_back, "midi": sc_midi, "save": sc_save}
SETTING_SCENARIOS = {"off": sc_off, "hide": sc_hide, "show": sc_show}


def build(remix):
    """The image and the linked symbols of this remix, as verify_scenes builds them."""
    env = dict(os.environ, REMIX=remix, XBUS="1", SPEC="1")
    env.setdefault("BUILD", "0")
    r = subprocess.run([sys.executable, str(ROOT / "tools/build/build_bus.py")], env=env,
                       capture_output=True, text=True, cwd=ROOT)
    if r.returncode:
        sys.exit(f"verify_pattern_mute: building {remix} failed:\n{(r.stdout + r.stderr)[-1500:]}")
    shutil.copy2(IMAGE, OUT / "image.bin")


def symbols():
    nm = subprocess.run(["m68k-elf-nm", str(ELF)], capture_output=True, text=True).stdout
    return {f[2]: int(f[0], 16) for f in (l.split() for l in nm.splitlines()) if len(f) == 3}


def record_dump(base):
    """Track records' mute byte for pattern 0 and 1: from byte 31 of the pattern record to the last track."""
    return (base + REC_OFF, 7 * REC_STRIDE + 1), (base + PAT_STRIDE + REC_OFF, 7 * REC_STRIDE + 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("remix", nargs="?", default=os.environ.get("REMIX"))
    ap.add_argument("--project", default=os.environ.get("OT_PROJECT", ""))
    a = ap.parse_args()
    if not a.remix:
        sys.exit("verify_pattern_mute: a REMIX")
    if "PATTERN MUTE" not in registry.remix(a.remix).modules:
        print(f"  [ -- ] verify_pattern_mute: {a.remix} carries no PATTERN MUTE")
        return 0
    if not EMU.is_file():
        print("  [SKIP] verify_pattern_mute: no port binary (make emu-cf)")
        return 0
    if not a.project:
        pf = pathlib.Path.home() / ".octabam_project"
        a.project = pf.read_text().strip() if pf.is_file() else ""
    if not a.project:
        print("  [SKIP] verify_pattern_mute: no project (--project, OT_PROJECT or ~/.octabam_project)")
        return 0
    sys.path.insert(0, str(ROOT / "tools/emu"))
    import emu_card

    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    build(a.remix)
    proj = OUT / "project"
    shutil.copytree(pathlib.Path(a.project).expanduser(), proj)
    pw = (proj / "project.work").read_bytes()
    # the checks below expect TRACK_MUTE_MASK=127 and MIDI_TRACK_MUTE_MASK=255 (tracks 1-7 and every MIDI track muted
    # in the GLOBAL layer): written into the copy, so any project serves, CI's fresh one included
    for key, val in ((rb"TRACK_MUTE_MASK", b"127"), (rb"MIDI_TRACK_MUTE_MASK", b"255")):
        pw, n = re.subn(rb"(?m)^" + key + rb"=\d+", key + b"=" + val, pw)
        if n != 1:
            sys.exit(f"verify_pattern_mute: {key.decode()} appears {n} times in project.work, not once")
    (proj / "project.work").write_bytes(pw)
    m = re.search(rb"\[STATES\]\r?\nBANK=(\d+)", pw)
    bank = int(m.group(1)) if m else 0
    base = BANK0 + bank * BANK_STRIDE
    # one-shots on steps 1 and 2 of every audio track of the bank's first two patterns: the byte the PATTERN layer
    # used to live in (sambanks/octabam#1143); a trig on the step too, as a one-shot needs one
    sys.path.insert(0, str(ROOT / "tools/hw"))
    import ot_project
    for ptn in (0, 1):
        for trk in range(8):
            for step in (1, 2):
                for mask in (0x00, ONESHOT):
                    ot_project.set_pattern_trig(proj, bank + 1, ptn, trk, step, mask, guard=False)
    # the setting ENABLED on: in BRAIN's card store where the remix has BRAIN (the test remixes build it in)
    from remix import brain, brainfile
    roots = []
    if brain.has_brain(registry.remix(a.remix)):
        work = OUT / "card.work"
        work.write_bytes(brainfile.File(brainfile.CARD_WORK, [brainfile.Record(
            brainfile.SETTINGS, "octabam.pattern-mute",
            payload=brainfile.Value(1, brainfile.BINARY, b"\x01").encode())]).encode())
        roots = ["--root-file", f"{work}:BRAIN/card.work"]
    r = subprocess.run([str(PY), str(ROOT / "tools/emu/ot_emu/stage_card.py"), str(proj), "OCTABAM", "SCN",
                        "--tree", str(OUT / "tree"), "--out", str(OUT / "card.img"), *roots],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"verify_pattern_mute: stage_card failed:\n{r.stdout[-800:]}{r.stderr[-800:]}")
    sym = symbols()
    global SETTING
    SETTING = sym.get("brain_v_octabam_pattern_mute_1")
    runs = dict(SCENARIOS, **(SETTING_SCENARIOS if SETTING is not None else {}))
    ram0, ram1 = record_dump(base)
    cs0, cs1 = record_dump(CS1_PAT)
    scen = []
    for tag, fn in runs.items():
        s = Script(); fn(s)
        (OUT / f"{tag}.script").write_text(s.text())
        dumps = {f"w{i}": w for i, w in enumerate(WORDS)}
        dumps.update({n: (sym[n], 4) for n in SYMS})
        dumps.update({"layer": (LAYER_B, 1), "trk": (CUR_TRACK, 1), "ledcd": (LED_CD, 4 * 80), "ledbm": (LED_BM, 17)})
        if SETTING is not None:
            dumps["on"] = (SETTING, 4)
        if tag == "save":
            dumps["sram"] = (0x10000000, 0x100000)
        dumps.update({"ram0": ram0, "ram1": ram1, "cs0": cs0, "cs1": cs1,
                      "tab": (sym["pm_tab"], 0x200), "pmcs1": (PM_CS1, PM_CS1_LEN)})
        dump = ";".join(f"{ad:#x},{ln:#x}={OUT / f'{tag}_{k}.bin'}" for k, (ad, ln) in dumps.items())
        extra = f" --card-out {OUT / (tag + '.img')}" if tag == "save" else ""
        scen += ["--scenario", f"{OUT / (tag + '.txt')} --live-script {OUT / (tag + '.script')}{extra} --mem-dump {dump}"]
    cmd = [str(EMU), "--image", str(OUT / "image.bin"), "--card", str(OUT / "card.img"), "--set", "OCTABAM", "--project", "SCN",
           "--load-ms", "90000", "--mkii", "--scenario-jobs", "4"] + scen
    with open(OUT / "port.txt", "w") as f:
        rc = subprocess.run(list(map(str, cmd)), cwd=ROOT, stdout=f, stderr=subprocess.STDOUT).returncode
    fails = 0

    def check(msg, ok):
        nonlocal fails
        print(f"  [{'ok' if ok else 'FAIL'}] {msg}")
        fails += not ok

    check(f"the port ran every scenario (exit {rc})", rc == 0)

    def u32(tag, k):
        p = OUT / f"{tag}_{k}.bin"
        return struct.unpack(">I", p.read_bytes()[:4])[0] if p.is_file() else None

    def u8(tag, k, off):
        p = OUT / f"{tag}_{k}.bin"
        return p.read_bytes()[off] if p.is_file() and len(p.read_bytes()) > off else None

    def state(tag):
        return dict(wa=u32(tag, "w0"), wm=u32(tag, "w1"), ma=u32(tag, "w2"), mm=u32(tag, "w3"), edit=u32(tag, "w4"),
                    **{n: u32(tag, n) for n in SYMS}, pm_layer=u8(tag, "layer", 0))

    def led(tag):
        """(countdown, bitmap bit) of the odd bit of the current track's key."""
        t = u8(tag, "trk", 0)
        if t is None:
            return None, None
        i = 8 * (5 + (t >> 2)) + 2 * (t & 3) + 1
        cd = (OUT / f"{tag}_ledcd.bin").read_bytes()[4 * i:4 * i + 4]
        bm = u8(tag, "ledbm", i >> 3)
        return struct.unpack(">I", cd)[0], (bm >> (i & 7)) & 1 if bm is not None else None

    G0, M0 = 0x7F00, 0xFF00                     # TRACK_MUTE_MASK=127, MIDI_TRACK_MUTE_MASK=255, written into the copy
    s = state("global")
    check(f"global: FUNC+T1 -> word {s['wa']:#x}, GLOBAL {s['pm_gl_a']:#x}, mirror {s['ma']:#x}, layer {s['pm_layer']!r}"
          if s["wa"] is not None else "global: no dump",
          s["wa"] == 0x7E00 and s["pm_gl_a"] == 0x7E00 and s["ma"] == 0x7E00 and s["pm_pa"] == 0 and s["pm_layer"] == 0)
    cd, bit = led("global")
    check(f"global: the current track key's second colour is not held (countdown {cd}, bit {bit})", cd == 0)

    def oneshots(tag, k):
        """Each audio track's one-shot byte for steps 1-8 (record byte 31) in a dumped pattern."""
        p = OUT / f"{tag}_{k}.bin"
        b = p.read_bytes() if p.is_file() else b""
        return [b[t * REC_STRIDE] if len(b) > t * REC_STRIDE else None for t in range(8)]

    s = state("combo")
    check(f"combo: FUNC+T1 then FUNC+T2 inside 300 ms leaves the layer {s['pm_layer']!r}, GLOBAL {s['pm_gl_a']!r}"
          if s["wa"] is not None else "combo: no dump",
          s["pm_layer"] == 0 and s["pm_gl_a"] == G0 ^ 0x0300 and s["pm_pa"] == 0)

    s = state("layer")
    check(f"layer: two FUNC presses flip the layer: {s['pm_layer']!r}" if s["pm_layer"] is not None else "layer: no dump",
          s["pm_layer"] == 1 and s["wa"] == G0)

    s = state("pattern")
    t0 = u8("pattern", "tab", bank * 32)
    raw = (OUT / "pattern_pmcs1.bin").read_bytes() if (OUT / "pattern_pmcs1.bin").is_file() else b""
    c0 = raw[16 + 0] if len(raw) >= 48 and struct.unpack(">II", raw[:8]) == (PM_MAGIC, bank) else None
    check(f"pattern: FUNC+T8 in the PATTERN layer -> word {s['wa']:#x} = GLOBAL {s['pm_gl_a']:#x} | PATTERN {s['pm_pa']:#x}"
          if s["wa"] is not None else "pattern: no dump",
          s["wa"] == 0xFF00 and s["pm_gl_a"] == G0 and s["pm_pa"] == 0x8000 and s["pm_layer"] == 1)
    cd, bit = led("pattern")
    check(f"pattern: the current track key's second colour is held lit (countdown {cd}, bitmap bit {bit})", bool(cd) and bit == 1)
    check(f"pattern: the mirror keeps the GLOBAL layer: {s['ma']:#x}" if s["ma"] is not None else "pattern: no mirror",
          s["ma"] == G0)
    check(f"pattern: pm_tab A01 audio {t0!r}, its CS1 copy {c0!r}; bank edited flag {s['edit']!r}",
          t0 == 0x80 and c0 == t0 and s["edit"] == 1)
    for k in ("ram0", "ram1"):
        os_ = oneshots("pattern", k)
        check(f"pattern: pattern {k[-1]}'s one-shot bytes (steps 1-8) {os_} are the fixture's (3 on every track)",
              os_ == [3] * 8)

    s = state("away")
    check(f"away: pattern 2 has no PATTERN mutes: word {s['wa']:#x}, PATTERN {s['pm_pa']:#x}" if s["wa"] is not None else "away: no dump",
          s["wa"] == G0 and s["pm_pa"] == 0)
    s = state("back")
    check(f"back: A01's PATTERN layer returns: word {s['wa']:#x}, PATTERN {s['pm_pa']:#x}" if s["wa"] is not None else "back: no dump",
          s["wa"] == 0xFF00 and s["pm_pa"] == 0x8000)

    s = state("midi")
    r0 = u8("midi", "tab", bank * 32 + 1)
    check(f"midi: GLOBAL then PATTERN on the MIDI word: word {s['wm']:#x}, GLOBAL {s['pm_gl_m']:#x}, PATTERN {s['pm_pm']:#x}, "
          f"mirror {s['mm']:#x}, pm_tab MIDI byte {r0!r}" if s["wm"] is not None else "midi: no dump",
          s["wm"] == M0 and s["pm_gl_m"] == 0xFE00 and s["pm_pm"] == 0x0100 and s["mm"] == 0xFE00 and r0 == 0x01)

    if SETTING is None:
        print("  [ -- ] off, hide, show: the setting is built in (no BRAIN in this remix)")
    else:
        check(f"the card's BRAIN/card.work turned ENABLED on: {u32('global', 'on')!r}", u32("global", "on") == 1)
        s = state("off")
        cd, bit = led("off")
        check(f"off: double FUNC, FUNC+T8 -> layer {s['pm_layer']!r}, word {s['wa']!r}, GLOBAL {s['pm_gl_a']!r}, "
              f"PATTERN {s['pm_pa']!r}, mirror {s['ma']!r}, key countdown {cd}",
              u32("off", "on") == 0 and s["pm_layer"] == 0 and s["wa"] == 0xFF00 and s["pm_gl_a"] == 0xFF00
              and s["pm_pa"] == 0 and s["ma"] == 0xFF00 and cd == 0)
        s = state("hide")
        t0 = u8("hide", "tab", bank * 32)
        check(f"hide: off after a PATTERN mute -> word {s['wa']!r}, PATTERN {s['pm_pa']!r}, pm_tab A01 {t0!r}",
              s["wa"] == G0 and s["pm_gl_a"] == G0 and s["pm_pa"] == 0 and t0 == 0x80)
        s = state("show")
        check(f"show: on again -> word {s['wa']!r}, PATTERN {s['pm_pa']!r}",
              s["wa"] == 0xFF00 and s["pm_pa"] == 0x8000 and s["ma"] == G0)

    img = OUT / "save.img"
    if img.is_file():
        files = emu_card.extract_image(img.read_bytes())
        bk = files.get(f"OCTABAM/SCN/bank{bank + 1:02d}.work")
        pwk = files.get("OCTABAM/SCN/project.work")
        pmw = next((v for k, v in files.items() if k.upper() == "OCTABAM/SCN/PMUTE.WORK"), None)
        recs = [bk[0x16 + 8 + t * 0x922 + 40] for t in range(8)] if bk else None   # A01's one-shot bytes, steps 1-8
        mask = re.search(rb"TRACK_MUTE_MASK=(\d+)", pwk or b"")
        ok_pmw = (pmw is not None and len(pmw) == 16 + 512 and pmw[:4] == b"PMTW" and pmw[16 + bank * 32] == 0x80)
        check(f"save: PMUTE.WORK {len(pmw) if pmw else None} B with A01's PATTERN byte "
              f"{pmw[16 + bank * 32] if ok_pmw else None}; the bank file's A01 one-shot bytes {recs}; "
              f"project.work TRACK_MUTE_MASK {mask.group(1).decode() if mask else None}",
              ok_pmw and recs == [3] * 8 and mask is not None and int(mask.group(1)) == G0 >> 8)
    else:
        check("save: no card image written", False)
    cs1 = OUT / "save_sram.bin"
    if img.is_file() and cs1.is_file():
        d = OUT / "reboot"
        d.mkdir()
        (d / "q.script").write_text("2500 quit\n")
        dumps = {f"w{i}": w for i, w in enumerate(WORDS)}
        dumps.update({n: (sym[n], 4) for n in SYMS})
        dumps.update({"layer": (LAYER_B, 1), "trk": (CUR_TRACK, 1), "ledcd": (LED_CD, 4 * 80), "ledbm": (LED_BM, 17)})
        dump = ";".join(f"{ad:#x},{ln:#x}={OUT / f'reboot_{k}.bin'}" for k, (ad, ln) in dumps.items())
        cmd = [str(EMU), "--image", str(OUT / "image.bin"), "--card", str(img), "--set", "OCTABAM", "--project", "SCN",
               "--load-ms", "90000", "--mkii", "--cs1-in", str(cs1),
               "--live-script", str(d / "q.script"), "--mem-dump", dump]
        with open(d / "port.txt", "w") as f:
            rc2 = subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT).returncode
        s = state("reboot")
        cd, bit = led("reboot")
        check(f"reboot: power cycle on the saved card and SRAM: layer {s['pm_layer']!r}, word {s['wa']!r}, "
              f"GLOBAL {s['pm_gl_a']!r}, PATTERN {s['pm_pa']!r}, mirror {s['ma']!r}, key countdown {cd}",
              rc2 == 0 and s["pm_layer"] == 1 and s["wa"] == 0xFF00 and s["pm_gl_a"] == G0 and s["pm_pa"] == 0x8000
              and s["ma"] == G0 and bool(cd))
    else:
        check("reboot: no saved card or SRAM image", False)
    print(f"verify_pattern_mute: {fails} failure(s) -- {OUT}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
