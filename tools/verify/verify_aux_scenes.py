"""Scene locks on the bus: set, reload, sweep the crossfader, copy, paste, clear, undo, Part save and reload."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zlib

import verify_tempo_bus as tb
import verify_aux_control as ac
import verify_scenes as vs
from remix import registry

OUT = tb.ROOT / "out/aux-scenes"
NO, TEMPO, DOWN, RIGHT, SCENE_A, PUSH_A = 0x32, 0x18, 0x20, 0x21, 0x19, 0x38
SCENE_B, REC, STOP, PLAY = 0x1a, 0x29, 0x27, 0x28
FUNC, PART, YES = 0x2d, 0x1d, 0x31
RELOAD_ROW, SAVE_ROW = 1, 2
A_END, B_END = 255, 1   # `pot` values
LOCK = 40


def scenes_fixture(project, work):
    """The project with scene A = 1 and B = 9 in every Part, neither muted."""
    src = work / "scenes-src"
    vs.fixture(project, src)
    pw = src / "project.work"
    raw = pw.read_bytes().decode("latin1")
    pw.write_bytes(re.sub(r"(SCENE_[AB]_MUTE=)1", r"\g<1>0", raw).encode("latin1"))
    return ac.fixture(src, work)


class Script:
    def __init__(self):
        self.t, self.lines = 1500, []

    def at(self, what, gap):
        self.lines.append(f"{self.t} {what}")
        self.t += gap

    def tap(self, key, gap=250):
        self.at(f"key {key:#x} down", 30)
        self.at(f"key {key:#x} up", gap)

    def chord(self, scene, key):
        self.at(f"key {scene:#x} down", 700)
        self.tap(key, 900)
        self.at(f"key {scene:#x} up", 900)

    def part_row(self, row):
        """FUNC + PART on an MKII opens the Part edit menu: RENAME, RELOAD, SAVE, SAVE ALL."""
        self.at(f"key {FUNC:#x} down", 300)
        self.tap(PART, 700)
        self.at(f"key {FUNC:#x} up", 700)
        for _ in range(row):
            self.tap(DOWN, 400)
        self.tap(YES, 1500)
        self.tap(YES, 1500)                # a confirmation, when the row asks for one
        for _ in range(3):
            self.tap(NO, 500)

    def kit_menu(self, rows):
        """FUNC + PART opens SAVE KIT; `rows` DOWN, YES, YES names the Kit."""
        self.at(f"key {FUNC:#x} down", 300)
        self.tap(PART, 700)
        self.at(f"key {FUNC:#x} up", 700)
        for _ in range(rows):
            self.tap(DOWN, 300)
        self.tap(YES, 1200)
        self.tap(YES, 1500)

    def save_project(self):
        self.tap(0x1c, 1000)
        self.tap(RIGHT, 700)
        self.tap(DOWN, 500)
        self.tap(YES, 1100)
        self.tap(YES, 30000)

    def load_kit(self):
        """PART opens LOAD KIT on the pattern's Kit; YES loads it."""
        self.tap(PART, 800)
        self.tap(YES, 1500)

    def fader(self, pot):
        self.at("pot 100", 400); self.at(f"pot {pot}", 1200)

    def to_reverb_wet(self):
        self.tap(NO, 400)
        self.tap(TEMPO, 500)
        self.tap(RIGHT, 300)
        self.tap(DOWN, 300)
        self.tap(DOWN, 300)


def run(work, name, tag, card, script, save=None):
    path = work / f"{tag}.txt"
    script.at("quit", 0)
    path.write_text("\n".join(script.lines) + "\n")
    cmd = [tb.EMU, "--image", tb.ROOT / "out/mainos_bus.bin", "--set", "STEMS", "--project", name,
           "--mkii", "--load-ms", "90000", "--card", card, "--live-script", path,
           "--mem-dump", f"0x80005460,512={OUT}/{tag}.levels"]
    if tag in ("kit-edited", "kit-recall"):
        cmd += ["--midi-out", work / f"{tag}.midi"]
    if save:
        cmd += ["--card-out", save]
    with (OUT / f"{tag}.log").open("w") as log:
        subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=900)
    levels = (OUT / f"{tag}.levels").read_bytes()
    sent = {levels[i + 121] for i in range(0, 512, 128) if levels[i + 116:i + 118] == b"\x5a\x01"}
    assert len(sent) == 1, (tag, sent)
    return sent.pop()


def check(what, got, want, tol=0):
    ok = abs(got - want) <= tol
    print(f"  [{'ok' if ok else 'FAIL'}] {what}: reverb WET sent {got}, want {want}" + (f" +-{tol}" if tol else ""))
    return not ok


def exercise(project, work, kits):
    name = scenes_fixture(project, work)
    bad = 0
    s = Script()
    s.to_reverb_wet()
    s.at("pot 100", 400); s.at(f"pot {B_END}", 700)
    base = run(work, name, "base", work / "start.img", s)

    s = Script()
    s.to_reverb_wet()
    s.at("pot 100", 400); s.at(f"pot {A_END}", 700)
    s.at(f"key {SCENE_A:#x} down", 700)
    s.at(f"enc 0 {LOCK - base}", 700)
    s.at(f"key {SCENE_A:#x} up", 700)
    s.at("enc 2 1", 250)
    s.at("enc 3 91", 250)
    s.at("enc 4 52", 250)
    s.tap(TEMPO, 1500)
    s.save_project()
    bad += check("lock set, fader at A", run(work, name, "set", work / "start.img", s, work / "locked.img"), LOCK)

    mid = round((LOCK * 64 + base * 63) / 127)
    for tag, pot, want, tol in (("a", A_END, LOCK, 0), ("mid", 128, mid, 2), ("b", B_END, base, 0)):
        s = Script()
        s.tap(NO, 400)
        s.fader(pot)
        bad += check(f"after a reboot, fader {tag}", run(work, name, tag, work / "locked.img", s), want, tol)

    # Stock's scene rows: held scene + REC copies, + STOP pastes, + PLAY clears; the same key again undoes.
    for tag, what, keys, pot, want in (
            ("paste", "A copied to B, fader at B", ((SCENE_A, REC), (SCENE_B, STOP)), B_END, LOCK),
            ("paste-undo", "that paste undone, fader at B", ((SCENE_A, REC), (SCENE_B, STOP), (SCENE_B, STOP)), B_END, base),
            ("scene-clear", "A cleared, fader at A", ((SCENE_A, PLAY),), A_END, base),
            ("clear-undo", "clear undone, fader at A", ((SCENE_A, PLAY), (SCENE_A, PLAY)), A_END, LOCK)):
        s = Script()
        s.tap(NO, 400)
        for scene, key in keys:
            s.chord(scene, key)
        s.fader(pot)
        bad += check(what, run(work, name, tag, work / "locked.img", s), want)
        levels = (OUT / f"{tag}.levels").read_bytes()
        assert any(levels[i+116:i+120] == bytes([0x5a, 2, 91, 52])
                   for i in range(0, 512, 128)), f"{tag} changed T1 sends"

    # Part Save and Reload, called at stock's entries through the Part edit menu's rows.
    if kits:
        print("  [ -- ] Part save and reload: KITS owns the Part menu in this remix (below: Kits)")
    else:
        s = Script()
        s.tap(NO, 400)
        s.part_row(SAVE_ROW)
        s.tap(TEMPO, 500); s.tap(RIGHT, 300); s.tap(DOWN, 300); s.tap(DOWN, 300)
        s.fader(A_END)
        s.at(f"key {SCENE_A:#x} down", 700); s.tap(PUSH_A, 700); s.at(f"key {SCENE_A:#x} up", 1000)
        s.tap(TEMPO, 1500)
        s.save_project()
        saved = work / "cleared.img"
        bad += check("Part saved, then the lock cleared, fader at A", run(work, name, "pre-reload", work / "locked.img", s, saved), base)
        s = Script()
        s.tap(NO, 400)
        s.part_row(RELOAD_ROW)
        s.fader(A_END)
        bad += check("Part reloaded after a reboot, fader at A", run(work, name, "part-reload", saved, s), LOCK)

    # A Kit carries the Part's bus controls and locks: save, change, load.
    if kits:
        s = Script()
        s.to_reverb_wet()
        s.at(f"enc 0 {LOCK - base}", 500)
        s.at("enc 2 1", 250)
        s.at("enc 3 73", 250)
        s.at("enc 4 47", 250)
        s.at("enc 5 2", 250)
        s.tap(TEMPO, 600)
        s.kit_menu(2)
        s.save_project()
        card = work / "kit.img"
        bad += check("WET at project save", run(work, name, "kit-save", work / "start.img", s, card), LOCK)
        files = ac.saved_files(card)
        library = files["kits.work"]
        assert library == files["kits.strd"]
        assert zlib.crc32(library[64:]) == int.from_bytes(library[12:16], "big")
        # SAVE KIT row 2 follows SAVE ALL and Kit 1. Check the actual
        # v3 Kit record so the working Part cannot satisfy the recall test.
        assert library[4:8] == (3).to_bytes(4, "big")
        assert library[320] & 2, "Kit 2 missing from VALID"
        record = 416 + 10850
        assert library[record:record + 8].strip(b"\0 "), "Kit 2 has no name"
        assert library[record + 6338 + 4096 + 17] == LOCK
        aux = record + 6338 + 4096
        assert library[aux+24:aux+26] == bytes([2, 1])
        assert library[aux+32:aux+34] == bytes([255-73, 255-47])
        for recall in (False, True):
            s = Script()
            s.to_reverb_wet()
            s.at("enc 0 60", 500)
            s.at("enc 2 1", 250)
            s.at("enc 3 -30", 250)
            s.at("enc 5 -1", 250)
            s.tap(TEMPO, 600)
            if recall:
                s.load_kit()
            s.fader(B_END)
            tag = "kit-recall" if recall else "kit-edited"
            bad += check(tag, run(work, name, tag, card, s), LOCK if recall else LOCK + 60)
            levels = (OUT / f"{tag}.levels").read_bytes()
            page, = [levels[i+118:i+128] for i in range(0, 512, 128)
                     if levels[i+116:i+118] == bytes([0x5a, 2])]
            assert (page[0], page[1], page[9]) == ((73, 47, 5) if recall else (43, 47, 6))
            mods = registry.remix(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REMIX")).modules
            if {"CC MAP", "CC FEEDBACK"}.issubset(mods):
                echoed = ac.bus_output(work / f"{tag}.midi", 15)
                cc = ac.BUS_CCS
                assert (echoed[cc[20]], echoed[cc[28]], echoed[cc[36]]) == ((73, 47, 2) if recall else (43, 47, 1))
                assert echoed[cc[13]] == (LOCK if recall else LOCK + 60)
        s = Script()
        s.to_reverb_wet()
        s.at("pot 100", 400); s.at(f"pot {A_END}", 700)
        s.at(f"key {SCENE_A:#x} down", 700); s.at(f"enc 0 {LOCK - base}", 700); s.at(f"key {SCENE_A:#x} up", 700)
        s.tap(TEMPO, 600)
        s.kit_menu(2)
        s.tap(TEMPO, 500); s.tap(RIGHT, 300); s.tap(DOWN, 300); s.tap(DOWN, 300)
        s.at(f"key {SCENE_A:#x} down", 700); s.tap(PUSH_A, 700); s.at(f"key {SCENE_A:#x} up", 1000)
        s.tap(TEMPO, 600)
        s.load_kit()
        s.fader(A_END)
        bad += check("Kit saved with a lock, the lock cleared, Kit loaded, fader at A", run(work, name, "kit-lock", work / "start.img", s), LOCK)

    s = Script()
    s.to_reverb_wet()
    s.at("pot 100", 400); s.at(f"pot {A_END}", 700)
    s.at(f"key {SCENE_A:#x} down", 700)
    s.tap(PUSH_A, 700)
    s.at(f"key {SCENE_A:#x} up", 1000)
    bad += check("lock cleared, fader at A", run(work, name, "clear", work / "locked.img", s), base)
    return bad


def main():
    project = os.environ.get("OT_PROJECT")
    if not project or not tb.EMU.exists():
        print("[SKIP] aux scenes need OT_PROJECT and make emu-cf")
        return 0
    OUT.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        remix = registry.remix(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REMIX"))
        return 1 if exercise(Path(project), Path(tmp), "KITS" in remix.modules) else 0


if __name__ == "__main__":
    sys.exit(main())
