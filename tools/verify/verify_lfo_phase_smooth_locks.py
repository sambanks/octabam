#!/usr/bin/env python3
"""LFO PHASE SMOOTH LOCKS on a built image under the port: step locks and
scene locks made on LFO PHASE SMOOTH's page from the panel, what PAGES'
locks unit then holds, and what the audio LFO engine is given as the
pattern plays.

    python3 tools/verify/verify_lfo_phase_smooth_locks.py lfo-phase-smooth-locks --project <dir>

Every run boots the image on a card with the project and plays a panel
script (`--live-script`); memory is read as the script ends.

  1. on, off, again: GRID RECORDING, the page opened, a trig placed on step
     1, trig 5 held and encoder A turned by 40, PLAY. PAGES' locks hold one
     lock (step 5, page 2, slot 0, value 40), the Part's PHS 1 is still 0,
     and the engine's PHS 1 is 40 while steps 5 to 16 play, 0 once step 1 of
     the next round has played, and 40 again from step 5.
  2. before, after: the same, read 60 ms before step 5 of the second round
     starts and 60 ms after. The engine's PHS 1 is 0, then 40: a step's
     locks play as the step starts, though stock builds it a step ahead.
     stopped: STOP pressed on step 9: the engine's PHS 1 stays 40.
     unplayed: STOP pressed on step 4, with step 5 built and not started:
     it stays 0.
  3. held: read with the trig still held. The page is open, and against the
     page with nothing held the screen differs only in the cell of PHS 1,
     where the lock's value is shown inverted.
  4. scene_b, scene_a, scene_fader: with the pattern playing, SCENE B (then
     SCENE A) held and encoder A turned by 40. PAGES' locks hold one scene
     lock and the Part's PHS 1 is 0. The crossfader is at its B end: the engine's PHS 1 is 40 for
     scene B's lock and 0 for scene A's; with the fader moved to the A end
     scene A's is 40.

SKIPs without a project (OT_PROJECT / --project), without the port or the
image, and N/A for a remix without LFO PHASE SMOOTH LOCKS. What it cannot
see: the sound, a lock between the crossfader's ends, the locks' file and
their copy, clear and paste (PAGES' own gate, modules/pages/verify_locks.py),
the MIDI tracks' page (verify_lfo_phase_smooth_unit).
"""
import argparse
import os
import pathlib
import shutil
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401  (every tools/ dir on sys.path)
import gatekit  # noqa: E402
import page_port as pp  # noqa: E402
from remix import registry  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/panel"))
from panel_link import PanelLink  # noqa: E402
EMU = ROOT / "out/emu/ot_emu"
PY = ROOT / ".venv/bin/python3"
OUT = ROOT / "out/lfo-phase-smooth-locks"
LFO, REC, PLAY, STOP, FUNC, SCENE_A, SCENE_B, TRIG1, TRIG5 = 0x24, 0x29, 0x28, 0x27, 0x2d, 0x19, 0x1a, 0x00, 0x04
PATTERN_1 = 0x400e21e0                      # bank 1's first pattern: track 1's trigs are its first 8 bytes, step 1 the last one's bit 0
STEP_MS, TURN = 125, 40                     # a step at the project's 120 BPM; the turn of encoder A
PLAYED = 7000                               # PLAY is pressed here in the step runs
LOCK = lambda scene, step: scene << 31 | step << 14 | 2 << 11 | 0 << 8 | TURN       # noqa: E731  (PAGES' entry: bank 1, pattern 1 or Part 1, track 1, page 2, slot 0)

GATE = gatekit.Gate()
check = GATE.check


def stage(project):
    card = OUT / "card.img"
    r = subprocess.run([str(PY if PY.is_file() else sys.executable), str(ROOT / "tools/emu/ot_emu/stage_card.py"),
                        str(project), "OCTABAM", "PHASE", "--tree", str(OUT / "tree"), "--out", str(card)],
                       cwd=ROOT, capture_output=True, text=True)
    shutil.rmtree(OUT / "tree", ignore_errors=True)
    if r.returncode:
        sys.exit(f"verify_lfo_phase_smooth_locks: stage_card failed:\n{r.stdout[-1000:]}{r.stderr[-1000:]}")
    return card


def scripts():
    """name -> the panel lines of its run. A script ends 1500 ms after its last line."""
    def until(ms):                          # a key that does nothing here, so that the run is read `ms` after PLAY
        return pp.tap(PLAYED + ms - 1540, FUNC)
    page = [*pp.tap(2200, REC), *pp.tap(3000, LFO), *pp.tap(3800, LFO), *pp.tap(4600, TRIG1)]
    hold = page + [(5400, f"key {TRIG5:#x} down"), (5800, f"enc 0 {TURN}")]
    lock = hold + [(6200, f"key {TRIG5:#x} up"), *pp.tap(PLAYED, PLAY)]
    out = {"page": page + pp.tap(5800, FUNC), "held": hold, "on": lock, "off": lock + until(16 * STEP_MS + 300),
           "again": lock + until(24 * STEP_MS), "before": lock + until(20 * STEP_MS - 60), "after": lock + until(20 * STEP_MS + 60),
           "stopped": lock + pp.tap(PLAYED + 8 * STEP_MS, STOP), "unplayed": lock + pp.tap(PLAYED + 3 * STEP_MS + 60, STOP)}
    for name, key in (("scene_b", SCENE_B), ("scene_a", SCENE_A)):
        # PLAY first: PAGES' locks play a track's scenes once the track has a bank and a Part of its own, which its first step gives it
        out[name] = [*pp.tap(2200, PLAY), *pp.tap(3000, LFO), *pp.tap(3800, LFO), (4600, f"key {key:#x} down"), (5000, f"enc 0 {TURN}"),
                     (5400, f"key {key:#x} up")]
    out["scene_fader"] = out["scene_a"] + [(6200, "pot 255")]
    return out


def panel(image, card, sym):
    """Every run -> name -> {what was read: bytes}, with 'rc' and 'screen'."""
    work = OUT / "panel"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    reads = {"phase": (sym["lp_phase"], 24), "parts": (sym["lp_parts"], 96), "count": (sym["pg_lk_count"], 4), "pool": (sym["pg_lk_pool"], 8),
             "win": (sym["lp_win"], 4), "trigs": (PATTERN_1, 8)}

    def boot(item):
        name, lines = item
        script = work / f"{name}.script"
        pp.page_script(script, sorted(lines), midi=False)
        dumps = [f"{at:#x},{n}={work / f'{name}.{what}'}" for what, (at, n) in reads.items()]
        cmd = [EMU, "--image", image, "--card", card, "--set", "OCTABAM", "--project", "PHASE", "--load-ms", "90000", "--mkii",
               "--live-script", script, "--mem-dump", ";".join(dumps), "--serial-out", work / name]
        with open(work / f"{name}.log", "w") as f:
            rc = subprocess.run(list(map(str, cmd)), cwd=ROOT, stdout=f, stderr=subprocess.STDOUT).returncode
        got = {what: (work / f"{name}.{what}").read_bytes() for what in reads if (work / f"{name}.{what}").is_file()}
        link = PanelLink()
        link.feed((work / f"{name}.a").read_bytes() if (work / f"{name}.a").is_file() else b"")
        return name, {**got, "rc": rc, "screen": [[1 if v else 0 for v in row] for row in link.lcd_rows()]}

    with ThreadPoolExecutor(min(8, os.cpu_count() or 2)) as pool:
        return dict(pool.map(boot, scripts().items()))


def checks(r):
    done = [n for n, v in r.items() if v["rc"] == 0 and all(k in v for k in ("phase", "parts", "count", "pool", "win", "trigs"))]
    if not check(f"all {len(r)} panel runs ended and wrote their reads", len(done) == len(r), f"missing: {sorted(set(r) - set(done))}"):
        return
    long = lambda b: struct.unpack(">I", b[:4])[0]                              # noqa: E731
    told = lambda n: (f"{long(r[n]['count'])} locks, first {long(r[n]['pool']):#010x}, the Part's PHS 1 {r[n]['parts'][0]}, the engine's "    # noqa: E731
                      f"{r[n]['phase'][0]}, trigs {r[n]['trigs'].hex()}")
    stored = lambda n, scene, step: (long(r[n]["count"]), long(r[n]["pool"]), r[n]["parts"][0]) == (1, LOCK(scene, step), 0)   # noqa: E731

    check("a trig held in GRID RECORDING and encoder A turned on the page makes a step lock, not a turn of the Part: PAGES' locks hold "
          "step 5's PHS 1 at 40, the Part's is 0, and steps 1 and 5 carry the track's trigs",
          stored("on", 0, 4) and r["on"]["trigs"] == bytes(7) + b"\x11", told("on"))
    check("as the pattern plays the engine's PHS 1 is the lock's 40 from step 5 on, the Part's 0 once step 1 of the next round has played, "
          "and 40 again from step 5", [r[n]["phase"][0] for n in ("on", "off", "again")] == [TURN, 0, TURN],
          "; ".join(f"{n}: {r[n]['phase'][0]}" for n in ("on", "off", "again")))
    check("the lock plays as its step starts, not as stock builds it a step ahead: 60 ms before step 5 the engine's PHS 1 is 0, 60 ms "
          "after it is 40", (r["before"]["phase"][0], r["after"]["phase"][0]) == (0, TURN),
          f"before {r['before']['phase'][0]}, after {r['after']['phase'][0]}")
    check("STOP pressed while the lock plays (step 9) leaves it in play: the engine's PHS 1 is still 40",
          r["stopped"]["phase"][0] == TURN, f"{r['stopped']['phase'][0]}")
    check("STOP pressed while step 4 plays: step 5, built ahead and never started, leaves no lock in play", r["unplayed"]["phase"][0] == 0,
          f"{r['unplayed']['phase'][0]}")
    held, page = r["held"]["screen"], r["page"]["screen"]
    moved = [(x, y) for y in range(len(page)) for x in range(len(page[0])) if held[y][x] != page[y][x]]
    out = [(x, y) for x, y in moved if not (60 <= x <= 78 and 1 <= y <= 28)]
    check("with the trig still held the page is open and shows the lock: against the page with nothing held, the screen differs in the "
          "cell of PHS 1 and nowhere else", long(r["held"]["win"]) != 0 and len(moved) > 40 and not out,
          f"window {long(r['held']['win']):#x}, {len(moved)} pixels differ, {len(out)} outside the cell {out[:4]}")
    check("a scene held and encoder A turned makes a scene lock: PAGES' locks hold it for the scene chosen as B, and for the one chosen "
          "as A, and the Part's PHS 1 is 0", stored("scene_b", 1, long(r["scene_b"]["pool"]) >> 14 & 15)
          and stored("scene_a", 1, long(r["scene_a"]["pool"]) >> 14 & 15) and long(r["scene_a"]["pool"]) != long(r["scene_b"]["pool"]),
          f"B: {told('scene_b')}; A: {told('scene_a')}")
    check("the scenes' locks play on the crossfader: at its B end the engine's PHS 1 is 40 for scene B's lock and 0 for scene A's, and "
          "with the fader at the A end scene A's is 40",
          [r[n]["phase"][0] for n in ("scene_b", "scene_a", "scene_fader")] == [TURN, 0, TURN],
          "; ".join(f"{n}: {r[n]['phase'][0]}" for n in ("scene_b", "scene_a", "scene_fader")))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("remix", nargs="?", default=os.environ.get("REMIX", "lfo-phase-smooth-locks"))
    ap.add_argument("--project", default=os.environ.get("OT_PROJECT", ""))
    ap.add_argument("--image", default=str(ROOT / "out/mainos_bus.bin"))
    a = ap.parse_args()
    if "LFO PHASE SMOOTH LOCKS" not in registry.remix(a.remix).modules:
        GATE.na("verify_lfo_phase_smooth_locks", f"{a.remix} carries no LFO PHASE SMOOTH LOCKS")
        return 0
    if not a.project:
        GATE.skip("verify_lfo_phase_smooth_locks", "no project (OT_PROJECT=<dir> or --project)")
        return 0
    image = pathlib.Path(a.image)
    if not EMU.is_file() or not image.is_file():
        GATE.skip("verify_lfo_phase_smooth_locks", f"needs the port ({EMU.relative_to(ROOT)}, make emu-cf) and {image}")
        return 0
    project = pathlib.Path(a.project).expanduser()
    if not (project / "project.work").is_file():
        sys.exit(f"verify_lfo_phase_smooth_locks: {project} is not a project")
    sym = {n: gatekit.runtime_symbol(n, "verify_lfo_phase_smooth_locks", hint=": the map is the last build's, make bus REMIX=<this remix> first")
           for n in ("lp_parts", "lp_phase", "lp_win", "pg_lk_count", "pg_lk_pool")}
    OUT.mkdir(parents=True, exist_ok=True)
    checks(panel(image, stage(project), sym))
    print(f"verify_lfo_phase_smooth_locks: {len(GATE.fails)} failed of {GATE.checks} checks")
    return GATE.exit_code()


if __name__ == "__main__":
    sys.exit(main())
