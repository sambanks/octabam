"""Scene locks on the bus: set, reload, sweep the crossfader, copy, paste, clear, undo."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import verify_tempo_bus as tb
import verify_aux_control as ac
import verify_scenes as vs

OUT = tb.ROOT / "out/aux-scenes"
NO, TEMPO, DOWN, RIGHT, SCENE_A, PUSH_A = 0x32, 0x18, 0x20, 0x21, 0x19, 0x38
SCENE_B, REC, STOP, PLAY = 0x1a, 0x29, 0x27, 0x28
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
           "--load-ms", "90000", "--card", card, "--live-script", path,
           "--mem-dump", f"0x80005460,512={OUT}/{tag}.levels"]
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


def exercise(project, work):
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
    s.tap(TEMPO, 1500)                     # closing the window writes auxbus.work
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
        return 1 if exercise(Path(project), Path(tmp)) else 0


if __name__ == "__main__":
    sys.exit(main())
