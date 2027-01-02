#!/usr/bin/env python3
"""SCENES P2 under the port: page-2 locks reach the DSP frame through the
crossfader, a page-2 knob turned with a scene held writes a cell, and stock
scene copy and paste carry the cells.

    python3 tools/verify/verify_scenes_p2.py REMIX --project DIR

Stages a disposable project copy and boots the remix's image in `ot_emu`.
For EUCLID compositions the fixture selects RATE/MIX on T1, sets unclamped
knob values, enables scenes and starts T1 on step 1; a MIDI-only template
otherwise leaves the audio track's playing-Part pointer unset during the
120-frame probe. A remix without the bus (RIG HOSTS puts its DELAY on T1,
whose page 2 holds MODE and TIME) does the same with an effect of its own
that has a page-2 MODE and value (MODULATION's MODE and TONE in octabam):
on stock DELAY, T1's default, the cells reach nothing.

The checks are:

  frame   pokes cells into every bank's part-0 window (bytes 30, 31 of the
          stock scene block; scene 0: T1 FX2 MODE = 1 and TIME = 100;
          scene 1: TIME = 20), selects scenes 0/1,
          clears both scene-disable bytes, sets the fader and the stock
          weight table, runs 120 frames with the transport on, and reads
          T1's voice record (0x80000110, both pings): at fader 64 MODE must
          snap to the A side (1) and TIME lerp to 60; at fader 0 the B side
          alone: MODE the knob (measured by a run with no cells),
          TIME 20. The three runs are three boots side by side (each is one
          LOAD PROJECT): a cell poked once the
          transport has started never reaches the live lane, with or
          without a transport restart (measured 28 Sep 2026), so each
          needs the machine as it was after the load: the port loads once
          and forks one child per run (`ot_emu --scenario`), the editor
          pass a fourth.
  editor  calls the FX2 page-2 editor `0x4003a9dc(value slot, 2 ticks)` on T1 with
          scene A held (0x460d169c = 1): the Part byte and the live lane
          must not move; scene 0's cells in the Part DB's part-0 window
          and its SRAM twin must hold one lock (track 0, FX2 slot 5) whose
          value is the knob's plus the ticks' step. Then, on the same boot
          (`ot_emu --step`), cell 0 is poked to 50 and the call repeated:
          the same cell updated, the other seven empty. Then the same with
          FUNCTION held (0x46100b1d bit 5): the cell empty. Then all eight cells
          are poked with other locks and the call repeated: the turn is
          dropped, the cells unchanged.
  panel   the gesture from the panel (--live-script): T1, FX2 SETUP open,
          SCENE A held, knob E turned three times (the first turn in SETUP
          only shows the readout): scene 0 must hold one cell, T1 FX2 slot
          4, and the Part byte must still be the knob's. Then SCENE B held,
          knob D: scene B's block holds one cell, T1 FX2 slot 3, and the
          Part's slot 3 is unchanged. A held scene installs its own knob
          handler (0x40053498 for A, 0x40052e98 for B) over every encoder,
          so the `editor` call is not what the panel does (TRAPS.md
          trap-scene-encoders).
  paste   the stock scene copy `0x400274cc(0, 0)` and paste
          `0x40027578(0, 3)` on part 0 with cells in scene 0: scene 3's
          cells equal scene 0's.
  display the SETUP window's pixels: SCENE A held and a page-2 knob turned,
          the lock drawn highlighted; at the key's release the Part's
          dials, and at its next hold event the lock again. FX2 SETUP with
          the effect above; with RIG HOSTS, FX1 SETUP with an FX1 effect of
          the remix (BusDelay's SETUP window draws no page-2 dial).
  push    a knob pushed with SCENE A or B held over the open window: a lock
          cleared at the release, an unlocked knob locked to the Part's
          value, a lock turned while pushed kept, a ninth refused; page 1's
          locks untouched. With the window closed the push is stock's.

SKIPs without a project, without the port, or for a remix without SCENES
P2.
"""
import argparse, os, pathlib, re, shutil, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401
from remix import registry  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
EMU = ROOT / "out/emu/ot_emu"
PY = ROOT / ".venv/bin/python3"
OUT = ROOT / "out/scenesp2verify"
BLOB, BANK_STRIDE, PART_STRIDE = 0x400e21e0, 0x9b340, 0x18b2
CELL0, SEL_OFF = 0x8f400, 0x8ed90     # scene s, cell c at CELL0 + 0x100*s + 0x20*c
RECORDS, DBPTR, SRAM_PART = 0x80000110, 0x46c82456, 0x100a4ece
WEIGHTS, FADER, SCENE_HELD = 0x80003c60, 0x460d16c8, 0x460d169c
TRACK_CUR, PART_DISP = 0x80000000, 0x100b14cf
FX2_EDITOR, SCENE_COPY, SCENE_PASTE = 0x4003a9dc, 0x400274cc, 0x40027578
LANES = 0x80000810


def pokes_bytes(addr, data):
    return [f"{addr + i:#x}={v:#x}" for i, v in enumerate(data)]


def cell_pokes(window, cells):
    """cells: {(scene, cell): (key, value)} -> pokes into a part window."""
    out = []
    for (sc, c), (key, val) in cells.items():
        out += pokes_bytes(window + CELL0 + 0x100 * sc + 0x20 * c, [key, val])
    return out


def cells_of(dump):
    """A 0x100-byte dump of one scene's blocks -> its eight (key, value) cells."""
    return [(dump[0x20 * c + 30], dump[0x20 * c + 31]) for c in range(8)]


EMPTY = (0xff, 0xff)


def weights(xf):
    hi = (-258 * xf) & 0xffff
    lo = (0x8000 + 258 * xf) & 0xffff
    w = (hi << 16) | lo
    out = []
    for t in range(10):
        out += pokes_bytes(WEIGHTS + 4 * t, w.to_bytes(4, "big"))
    return out + pokes_bytes(FADER, xf.to_bytes(4, "big"))


def run(cmd, log):
    with open(log, "w") as f:
        f.write(" ".join(cmd) + "\n"); f.flush()
        r = subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT)
    if r.returncode:
        sys.exit(f"verify_scenes_p2: ot_emu exit {r.returncode} -- {log}")
    return log.read_text()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("remix", nargs="?", default=os.environ.get("REMIX"))
    ap.add_argument("--project", default=os.environ.get("OT_PROJECT", ""))
    ap.add_argument("--set-name", default="OCTABAM")
    ap.add_argument("--name", default="SCENESP2")
    ap.add_argument("--image", default="")
    ap.add_argument("--out", default="", help="scratch dir (default out/scenesp2verify)")
    a = ap.parse_args()
    global OUT
    if a.out:
        OUT = pathlib.Path(a.out)
    remix = registry.remix(a.remix)
    if "SCENES P2" not in remix.modules:
        print(f"  [ -- ] verify_scenes_p2: {a.remix} carries no SCENES P2"); return 0
    if not a.project:
        print("  [SKIP] verify_scenes_p2: no project (OT_PROJECT=<dir> or --project)"); return 0
    # A generated empty project (tools/hw/ot_fresh.py) is accepted since 15 Nov 2026: the fixture puts its effect on
    # T1, activates T1 and pokes every cell it reads, and the knob run measures the B side (passed on octabam).
    if not EMU.is_file():
        print("  [SKIP] verify_scenes_p2: no port binary (make emu-cf)"); return 0
    pdir = pathlib.Path(a.project).expanduser()
    if not (pdir / "project.work").is_file():
        sys.exit(f"verify_scenes_p2: {pdir} is not a project")
    OUT.mkdir(parents=True, exist_ok=True)
    image = pathlib.Path(a.image) if a.image else OUT / "mainos.bin"
    if not a.image:
        env = dict(os.environ, REMIX=a.remix, XBUS="1", SPEC="1"); env.setdefault("BUILD", "0")
        r = subprocess.run([sys.executable, str(ROOT / "tools/build/build_bus.py")], env=env,
                           capture_output=True, text=True, cwd=ROOT)
        if r.returncode:
            sys.exit(f"verify_scenes_p2: building {a.remix} failed:\n{(r.stdout + r.stderr)[-1500:]}")
        shutil.copy2(ROOT / "out/mainos_bus.bin", image)
    copy = OUT / "project"
    if copy.exists():
        shutil.rmtree(copy)
    copy.mkdir(parents=True)
    for f in pdir.iterdir():
        if f.is_file() and f.suffix.lower() == ".work":
            shutil.copy2(f, copy / f.name)
    # The combined EVENTS fixture has EUCLID rather than the bus effect
    # whose page-two MODE/TIME layout this gate originally assumed. Select
    # its real RATE/MIX pair in the disposable copy: a stepped selector and
    # a continuous value exercise the same snap/interpolation contract.
    select_slot, select_name, value_slot, value_name = 0, "MODE", 5, "TIME"
    # Without the bus's DELAY on T1 (RIG HOSTS wires a new project so) and without EUCLID, T1's FX2 is stock DELAY,
    # which has no page 2: the cells reached nothing and the records of all three runs were equal (octabam, a
    # generated project, 15 Nov 2026, the first run CI gave this gate a project: sambanks/octabam#1051). Put an
    # effect of the remix with a page-2 MODE and a page-2 value on T1 instead.
    fixture = None
    bound = registry.bound(remix)
    if "EUCLID" in remix.modules:
        fixture = (bound["EUCLID"], "RATE", 1, "MIX", 5, {"RATE": 0, "MIX": 64})
    # With AUX FRAME the bus engines run off the tracks (octabam-bus): T1 holds no BusDelay and needs the fixture too.
    elif "RIG HOSTS" not in remix.modules or "AUX FRAME" in remix.modules:
        for key in ("MODULATION", "SPECTRUM", "SHATTER", "VERBERATION"):
            m = bound.get(key)
            if key not in remix.modules or m is None or getattr(m, "mode_slot", None) != 6 or m.menu.fx2_id is None:
                continue
            named = [(i - 6, p.name.decode()) for i, p in enumerate(m.params) if i > 6 and p.name]
            if named:
                v_slot, v_name = named[0]
                fixture = (m, "MODE", 0, v_name, v_slot, {"MODE": 0, v_name: 64})
                break
    from hw import ot_project as otp
    if fixture is not None:
        effect, select_name, select_slot, value_name, value_slot, knobs = fixture
        defaults = otp.module_defaults(effect, knobs)
        otp.set_fx(copy, "fx2", 1, str(effect.menu.fx2_id),
                   page=defaults[:6], page2=defaults[6:], guard=False)
    # The 120-frame probe ends before step 2 at 120 BPM. Activate T1 on the first step so its native playing-Part
    # pointer is valid even when the supplied template has no audio trig (a MIDI-only one, or a generated empty
    # project: on octabam-bus's, 15 Nov 2026, fader 64 read B's values, MODE 0 and TIME 20, until T1 was active;
    # with it, MODE 1 and TIME 60). Every remix, the bus's MODE/TIME fixture too.
    for bank_file in copy.glob("bank*.work"):
        def activate(data):
            data[otp.trac_off(0, 0) + 7] |= 1
        otp._bank_write(copy, int(bank_file.stem[4:]), activate, guard=False)
    project_file = copy / "project.work"
    project_file.write_bytes(re.sub(rb"(SCENE_[AB]_MUTE=)1", rb"\g<1>0", project_file.read_bytes()))
    select_byte, value_byte = 48 + select_slot, 48 + value_slot
    card = OUT / "card.img"
    r = subprocess.run([str(PY), str(ROOT / "tools/emu/ot_emu/stage_card.py"), str(copy), a.set_name, a.name,
                        "--tree", str(OUT / "tree"), "--out", str(card)], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"verify_scenes_p2: stage_card failed:\n{r.stdout[-1000:]}{r.stderr[-1000:]}")
    base = [str(EMU), "--image", str(image), "--card", str(card), "--set", a.set_name, "--project", a.name,
            "--load-ms", "90000"]
    fails = 0

    def check(msg, ok):
        nonlocal fails
        print(f"  [{'ok' if ok else 'FAIL'}] {msg}")
        fails += not ok

    # ---- the frame pass ---------------------------------------------------
    # the cells (key = track<<4 | fx1<<3 | slot2): scene 0 / T1 / FX2 slot 5
    # (TIME) = 100 and slot 0 (MODE) = 1, scene 1 / T1 / slot 5 = 20 -- in
    # part 0 of every bank (the playing bank is the saved one, not bank 0)
    cells = {(0, 0): (value_slot, 100), (1, 0): (value_slot, 20), (0, 3): (select_slot, 1)}

    def frames(tag, cells, xf):
        """One frame run as a scenario: (log, args, dump)."""
        common = []
        for bank in range(16):
            common += cell_pokes(BLOB + bank * BANK_STRIDE, cells)
            common += pokes_bytes(BLOB + bank * BANK_STRIDE + SEL_OFF, [0, 1])
        common += ["0x80000006=0", "0x80000007=0"]
        tag_ = tag.replace(" ", "_")
        dump, log = OUT / f"rec_{tag_}.bin", OUT / f"frames_{tag_}.txt"
        args = ["--sequencer", "--internal-clock", "--frames", "120", "--main-level", "64",
                "--poke-trig", "2", "--poke", ";".join(common + weights(xf)),
                "--mem-dump", f"{RECORDS:#x},1024={dump}"]
        return log, args, dump

    # ---- the editor with a scene held: one boot, both seeds ----------------
    early = f"{TRACK_CUR:#x}=0;{SCENE_HELD + 3:#x}=1;{PART_DISP:#x}=0"
    # None: no lock yet; 50: cell 0 holds 50; "func": cell 0 holds 50 and
    # FUNCTION is held; "full": eight other locks
    FULL = {(0, c): (0x10 * (c // 6 + 1) + c % 6, 30 + c) for c in range(8)}
    SEEDS = (None, 50, "func", "full")
    KFUNC_ROW = 0x46100b1d                 # FUNCTION: row 5, bit 5

    def dumps_for(seed):
        d = OUT / f"editor_{seed}"
        d.mkdir(parents=True, exist_ok=True)
        return d, ";".join([f"{DBPTR:#x},4={d / 'dbptr.bin'}"]
                           + [f"{BLOB + b * BANK_STRIDE + CELL0 - 30:#x},256={d / f'scene_{b}.bin'}" for b in range(16)]
                           + [f"{BLOB + b * BANK_STRIDE + 0x8f084:#x},6={d / f'p2_{b}.bin'}" for b in range(16)]
                           + [f"{SRAM_PART + CELL0 - 30 - 0x8ed80:#x},256={d / 'scene_sram.bin'}",
                              f"{LANES + 0x38:#x},6={d / 'lane.bin'}"])

    def editor():
        """Both seeds as one scenario: (log, args)."""
        steps = []
        for seed in SEEDS:
            pokes = early
            seeded = ({(0, 0): (value_slot, seed)} if isinstance(seed, int) else {(0, 0): (value_slot, 50)} if seed == "func"
                      else FULL if seed == "full" else {})
            pokes += f";{KFUNC_ROW:#x}={0x20 if seed == 'func' else 0}"
            for b in range(16):
                pk = cell_pokes(BLOB + b * BANK_STRIDE, seeded)
                if pk:
                    pokes += ";" + ";".join(pk)
            steps += ["--step", f"-:poke:{pokes}", "--step", f"-:call:{FX2_EDITOR:#x},{value_slot},2",
                      "--step", f"-:dump:{dumps_for(seed)[1]}"]
        # the stock toast (NOTIFY): only the full seed's call says the scene is full
        return OUT / "editor.txt", steps + ["--watch-pc", "0x4005a2b8"]

    # ---- stock scene copy then paste: scene 0 -> scene 3 of part 0 ----------
    def paste():
        d = OUT / "paste"
        d.mkdir(parents=True, exist_ok=True)
        pokes = [f"{PART_DISP:#x}=0", "0x80000003=0"]
        for b in range(16):
            pokes += cell_pokes(BLOB + b * BANK_STRIDE, {(0, 0): (0x05, 77), (0, 5): (0x1b, 9)})
        dumps = ";".join([f"{DBPTR:#x},4={d / 'dbptr.bin'}"]
                         + [f"{BLOB + b * BANK_STRIDE + CELL0 - 30 + 0x100 * sc:#x},256={d / f's{sc}_{b}.bin'}"
                            for b in range(16) for sc in (0, 3)])
        return d, OUT / "paste.txt", ["--step", f"-:poke:{';'.join(pokes)}",
                                      "--step", f"-:call:{SCENE_COPY:#x},0,0",
                                      "--step", f"-:call:{SCENE_PASTE:#x},0,3",
                                      "--step", f"-:dump:{dumps}"]

    # ---- the panel: FX2 SETUP open, SCENE A held, knob E turned -------------
    # A held scene installs stock's scene-lock knob handler 0x40053498 over
    # every encoder, the SETUP window's page-2 editor included, so the editor
    # call above never happens from the panel; scene_knob_hook routes the turn
    # (measured 5 Nov 2026: no cell from the panel before the hook). In SETUP
    # the first turn shows the readout and the next ones edit.
    def panel():
        d = OUT / "panel"
        d.mkdir(parents=True, exist_ok=True)
        t, lines = 1500, []

        def ev(x, gap):
            nonlocal t
            lines.append(f"{t} {x}"); t += gap
        for k, gap in ((0x32, 400), (0x10, 300), (0x26, 250), (0x26, 60), (0x26, 400)):
            ev(f"key {k:#x} down", 40); ev(f"key {k:#x} up", gap)
        ev("key 0x19 down", 300)                   # SCENE A
        for _ in range(3):
            ev("enc 4 2", 300)                     # knob E: FX2 page-2 slot 4
        ev("key 0x19 up", 600)
        ev("key 0x1a down", 300)                   # SCENE B: its own handler, 0x40052e98
        for _ in range(3):
            ev("enc 3 2", 300)                     # knob D: FX2 page-2 slot 3
        ev("key 0x1a up", 600)
        script = d / "panel.script"
        script.write_text("\n".join(lines + [f"{t} quit"]) + "\n")
        dumps = ";".join([f"{DBPTR:#x},4={d / 'dbptr.bin'}"]
                         + [f"{BLOB + b * BANK_STRIDE + CELL0 - 30:#x},4096={d / f'scene_{b}.bin'}" for b in range(16)]
                         + [f"{BLOB + b * BANK_STRIDE + SEL_OFF:#x},2={d / f'sel_{b}.bin'}" for b in range(16)]
                         + [f"{BLOB + b * BANK_STRIDE + 0x8f084:#x},6={d / f'p2_{b}.bin'}" for b in range(16)])
        return d, OUT / "panel.txt", ["--live-script", str(script), "--mem-dump", dumps]

    # the knob alone: the same run with no cells, so what fader 0
    # (the B side, which holds no MODE lock) must read is measured from the
    # project: T1's MODE is 1 in the stress fixture's part 0 and 0 in
    # OCTABAM89_setgate's (a literal 0 failed `make accept`, 26 Sep 2026)
    # ONE load, four scenarios forked from it (ot_emu --scenario, 29 Sep
    # 2026): the three frame runs and the editor pass each start from the
    # same loaded machine. Until then each was its own LOAD PROJECT, three
    # side by side and one after.
    specs = {tag: frames(tag, pl, xf)
             for tag, pl, xf in (("knob", {}, 0), ("fader 64", cells, 64), ("fader 0", cells, 0))}
    elog, eargs = editor()
    pdir_, plog, pargs = paste()
    ndir, nlog, nargs = panel()
    scen = ([f"{log} " + " ".join(args) for log, args, _ in specs.values()]
            + [f"{elog} " + " ".join(eargs), f"{plog} " + " ".join(pargs), f"{nlog} " + " ".join(nargs)])
    cmd = base + ["--dsp"] + [x for s in scen for x in ("--scenario", s)]
    run(cmd, OUT / "port.txt")
    results = {}
    for tag, (log, _, dump) in specs.items():
        text = log.read_text()
        rec = dump.read_bytes() if dump.is_file() else bytes(1024)
        results[tag] = ("frames run : 120" in text, [rec[ping * 0x200:ping * 0x200 + 64] for ping in (0, 1)])
    editor_text = elog.read_text()
    for tag, (ran, _) in results.items():
        check(f"{tag}: 120 frames ran", ran)
    recs = {tag: r for tag, (_, r) in results.items()}
    knob = recs["knob"]
    knob_mode = knob[0][select_byte]
    check(f"knob alone: both pings read T1 {select_name} {knob_mode}", knob[1][select_byte] == knob_mode)
    for xf, want_mode, want_time, why in ((64, 1, 60, "the A side, a select snaps"),
                                          (0, knob_mode, 20, "the knob, B alone")):
        for ping, r in enumerate(recs[f"fader {xf}"]):
            check(f"fader {xf}: ping {ping} T1 {select_name} (record byte {select_byte}) = {r[select_byte]} (want {want_mode}: {why})",
                  r[select_byte] == want_mode)
            check(f"fader {xf}: ping {ping} T1 {value_name} (record byte {value_byte}) = {r[value_byte]} (want {want_time})",
                  r[value_byte] == want_time)

    # ---- the editor's checks ------------------------------------------------
    check(f"editor: all {len(SEEDS)} calls returned", editor_text.count("returned, d0") == len(SEEDS))
    for seed in SEEDS:
        d = dumps_for(seed)[0]
        db = int.from_bytes((d / "dbptr.bin").read_bytes(), "big")
        bank = (db - BLOB) // BANK_STRIDE
        got = cells_of((d / f"scene_{bank}.bin").read_bytes())
        sram = cells_of((d / "scene_sram.bin").read_bytes())
        lane = (d / "lane.bin").read_bytes()
        part = (d / f"p2_{bank}.bin").read_bytes()
        knob = part[value_slot]
        if seed == "full":
            want = [FULL[(0, c)] for c in range(8)]
            check(f"editor (seed full): eight locks held, the turn dropped ({got})", got == want)
            check(f"editor (seed full): the Part byte ({knob}) and the lane ({lane[value_slot]}) did not take the turn",
                  knob == lane[value_slot])
            hits = [l for l in editor_text.splitlines() if l.startswith("watch-pc") and "hit(s)" in l]
            n = int(hits[0].split(":")[1].split()[0]) if hits else 0
            check(f"editor (seed full): the toast says so, 8 PAGE-2 LOCKS (NOTIFY called {n}x over the {len(SEEDS)} "
                  f"calls; the other seeds take the turn)", n == 1)
            continue
        check(f"editor (seed {seed}): the SRAM twin's scene 0 cells match bank {bank}'s part 0", sram == got)
        if seed == "func":
            check(f"editor (seed func): FUNCTION + turn removed the lock ({got[0]})", got[0][0] & 0x80 and
                  got[1:] == [EMPTY] * 7)
            continue
        check(f"editor (seed {seed}): cell 0 = T1 FX2 slot {value_slot} ({got[0][0]:#04x}), cells 1-7 empty",
              got[0][0] == value_slot and got[1:] == [EMPTY] * 7)
        start = seed if seed is not None else knob
        check(f"editor (seed {seed}): value {got[0][1]} moved up from {start} by the ticks", start < got[0][1] <= start + 4)
        check(f"editor (seed {seed}): the Part byte ({knob}) and the lane ({lane[value_slot]}) did not take the turn",
              knob == lane[value_slot] and knob != got[0][1])

    # ---- copy and paste -------------------------------------------------------
    ptext = plog.read_text()
    check("paste: copy and paste returned", ptext.count("returned, d0") == 2)
    db = int.from_bytes((pdir_ / "dbptr.bin").read_bytes(), "big")
    bank = (db - BLOB) // BANK_STRIDE
    s0 = cells_of((pdir_ / f"s0_{bank}.bin").read_bytes())
    s3 = cells_of((pdir_ / f"s3_{bank}.bin").read_bytes())
    check(f"paste: scene 0 holds the two locks ({s0[0]}, {s0[5]})", s0[0] == (0x05, 77) and s0[5] == (0x1b, 9))
    check(f"paste: scene 3's cells equal scene 0's in bank {bank}", s3 == s0)

    # ---- the panel ------------------------------------------------------------
    db = int.from_bytes((ndir / "dbptr.bin").read_bytes(), "big") if (ndir / "dbptr.bin").is_file() else BLOB
    bank = (db - BLOB) // BANK_STRIDE
    blocks = (ndir / f"scene_{bank}.bin").read_bytes() if (ndir / f"scene_{bank}.bin").is_file() else bytes(4096)
    sel = (ndir / f"sel_{bank}.bin").read_bytes() if (ndir / f"sel_{bank}.bin").is_file() else bytes(2)
    got = cells_of(blocks[0x100 * sel[0]:0x100 * sel[0] + 0x100])
    got_b = cells_of(blocks[0x100 * sel[1]:0x100 * sel[1] + 0x100])
    part = (ndir / f"p2_{bank}.bin").read_bytes() if (ndir / f"p2_{bank}.bin").is_file() else bytes(6)
    mine = [c for c in got if c[0] == 0x04]
    check(f"panel: SETUP + SCENE A + knob E wrote one T1 FX2 slot 4 cell in scene 0 ({got})",
          len(mine) == 1 and sum(c != EMPTY for c in got) == 1)
    knob4 = recs["knob"][0][52]                    # FX2 page-2 slot 4 in the record, no cells
    check(f"panel: the Part's slot 4 byte ({part[4]}) is the knob's ({knob4}): the turn went to the lock",
          bool(mine) and part[4] == knob4)
    mine_b = [c for c in got_b if c[0] == 0x03]
    knob3 = recs["knob"][0][51]                    # FX2 page-2 slot 3 in the record, no cells
    check(f"panel: SETUP + SCENE B + knob D wrote one T1 FX2 slot 3 cell in scene {sel[1]} ({got_b})",
          len(mine_b) == 1 and sum(c != EMPTY for c in got_b) == 1)
    check(f"panel: the Part's slot 3 byte ({part[3]}) is the knob's ({knob3}): scene B's turn went to the lock",
          bool(mine_b) and part[3] == knob3)
    # The display case needs page-2 dials in the SETUP window. With RIG HOSTS, T1's FX2 is BusDelay, whose SETUP
    # window draws none (its page 2 is the TEMPO window's): the case turned a knob that drew nothing. It runs on
    # T1's FX1 instead, with an FX1 effect of the remix that draws a page-2 value, on a card of its own.
    disp_card, disp_page, disp_slot, disp_name = card, "fx2", value_slot, value_name
    if "RIG HOSTS" in remix.modules:
        for key in ("MODULATION", "SPECTRUM", "CHARACTER"):
            m = bound.get(key)
            if key not in remix.modules or m is None:
                continue
            named = [(i - 6, p.name.decode()) for i, p in enumerate(m.params) if i > 6 and p.name]
            if not named:
                continue
            disp_slot, disp_name = named[0]
            dcopy = OUT / "display-project"
            if dcopy.exists():
                shutil.rmtree(dcopy)
            shutil.copytree(copy, dcopy)
            defaults = otp.module_defaults(m, {disp_name: 64})
            otp.set_fx(dcopy, "fx1", 1, key, page=defaults[:6], page2=defaults[6:], guard=False)
            disp_card, disp_page = OUT / "display-fx1.img", "fx1"
            r = subprocess.run([str(PY), str(ROOT / "tools/emu/ot_emu/stage_card.py"), str(dcopy), a.set_name, a.name,
                                "--tree", str(OUT / "display-tree"), "--out", str(disp_card)],
                               cwd=ROOT, capture_output=True, text=True)
            if r.returncode:
                sys.exit(f"verify_scenes_p2: stage_card (display) failed:\n{r.stdout[-1000:]}{r.stderr[-1000:]}")
            break
        else:
            sys.exit(f"verify_scenes_p2: {a.remix} has RIG HOSTS and no FX1 effect with a page-2 value for the display case")
    display(image, disp_card, a.set_name, a.name, disp_slot, disp_name, check, disp_page, remix, bound)
    print(f"verify_scenes_p2: {'FAIL' if fails else 'ok'} ({fails} failure(s))")
    return 1 if fails else 0


def display(image, card, set_name, project, slot, name, check, page="fx2", remix=None, bound=None):
    """The FX2 (or FX1) SETUP window while a scene key is held, from the panel's own pixels (no RAM writes, no draw
    calls): a page-2 lock is drawn at once and highlighted, as a page-1 scene lock is, and the window shows
    the Part again at the key's release and the lock again at its hold event. Until 25 Nov 2026 the window
    kept the Part's look until it next drew itself (the key's release), and never highlighted a lock."""
    sys.path[:0] = [str(ROOT / "tools/verify"), str(ROOT / "tools/panel")]
    from stems_panel import MenuPort
    run_card = OUT / "display-card.img"
    shutil.copy2(card, run_card)
    grid = (60, 10, 128, 64)                       # SETUP's six page-2 dials

    def crop(p):
        x0, y0, x1, y1 = grid
        return tuple(v for row in p.screen()[y0:y1] for v in row[x0:x1])

    def until(p, want, ms):
        """ms until the dials match `want` (a predicate), at 10 ms steps, or None."""
        for t in range(10, ms + 1, 10):
            p.run(10)
            if want(crop(p)):
                return t
        return None

    with MenuPort(image, run_card, set_name, project, True, log_path=OUT / "display.log",
                  extra=("--load-ms", "90000")) as p:
        p.settle()
        p.press("t1", settle=300)
        key, kind = f"pg_{page}", 4 if page == "fx2" else 3   # 0x460d1684: 3 FX1 page, 4 FX2 page
        p.press(key, hold=180, settle=180)
        p.press(key, hold=30, settle=30)
        p.press(key, hold=180, settle=400)
        check(f"display: the {page.upper()} SETUP window is open",
              p.long(0x460d1684) == kind and p.long(0x460d175c) != 0)
        p.run(2500)                                # the last turn's animation over
        part = crop(p)
        p.key("scene_a", True)
        p.run(400)                                 # past the hold event
        check("display: SCENE A held with no page-2 lock: the dials are the Part's", crop(p) == part)
        p.proc.command(f"knob {48 + slot} 3", "ok")
        ink = sum(1 for v in part if v)
        t = until(p, lambda c: c != part and sum(1 for v in c if v) > ink + 40, 300)
        check(f"display: SCENE A + knob {name}: the lock drawn highlighted within 300 ms ({t} ms)", t is not None)
        p.run(2500)
        locked = crop(p)
        check("display: the highlighted lock stays after the turn's animation",
              sum(1 for v in locked if v) > ink + 40)
        p.key("scene_a", False)
        t = until(p, lambda c: c == part, 300)
        check(f"display: SCENE A let go: the Part's dials again within 300 ms ({t} ms)", t is not None)
        p.run(500)
        p.key("scene_a", True)
        t = until(p, lambda c: c == locked, 600)
        check(f"display: SCENE A held again: the lock at the hold event ({t} ms)", t is not None and locked != part)
        p.key("scene_a", False)
        p.run(300)

        # ---- 8-lock scene limit, toast, already-locked edit, clear & relock ----
        notify = 0x4005a2b8
        db = p.long(DBPTR)
        cur_part = p.peek(PART_DISP, 1)[0]
        db_part = db + PART_STRIDE * cur_part
        sram_part = SRAM_PART - 0x8ed80 + PART_STRIDE * cur_part
        sel_a, sel_b = p.peek(db_part + SEL_OFF, 2)
        p2_off = 0x8f084 if page == "fx2" else 0x8f07e
        fx1_bit = 0x08 if page == "fx1" else 0
        part_val = p.peek(db_part + p2_off + slot, 1)[0]

        def scene_cells(sc):
            return cells_of(p.peek(db_part + CELL0 - 30 + 0x100 * sc, 256))

        def set_scene_cells(sc, items):
            for c, (k, v) in enumerate(items):
                pair = bytes([k, v])
                p.poke(db_part + CELL0 + 0x100 * sc + 0x20 * c, pair)
                p.poke(sram_part + CELL0 + 0x100 * sc + 0x20 * c, pair)

        def arm_notify():
            p.proc.command(f"watch {notify:#x}", "ok")
            p.proc.command("hits", "hits")

        def pop_notify():
            rep = p.proc.command("hits", "hits").split()
            n = int(rep[1].split("=")[1])
            msgs = [p.cstr(int(h.split(":")[8], 16)) for h in rep[2:] if len(h.split(":")) > 8]
            return n, msgs

        full8 = [(0x10 * (c // 6 + 1) + c % 6, 30 + c) for c in range(8)]
        for skey, sc, label in (("scene_a", sel_a, "SCENE A"), ("scene_b", sel_b, "SCENE B")):
            set_scene_cells(sc, full8)
            p.key(skey, True)
            p.run(400)
            pre = [row[:] for row in p.screen()]
            arm_notify()
            p.proc.command(f"knob {48 + slot} 3", "ok")
            p.run(120)
            n_hit, msgs = pop_notify()
            check(f"limit ({label}): 9th page-2 turn shows 8 PAGE-2 LOCKS ({n_hit}x: {msgs}) and draws on LCD",
                  n_hit == 1 and msgs == ["8 PAGE-2 LOCKS"] and p.screen() != pre)
            check(f"limit ({label}): 8 cells and Part byte ({part_val}) undisturbed",
                  scene_cells(sc) == full8 and p.peek(db_part + p2_off + slot, 1)[0] == part_val)
            p.key(skey, False)
            p.run(1500)

        # Already-locked knob among the 8 edits normally with no toast; FUNC+turn clears it; new 8th lock succeeds.
        own_key = fx1_bit | slot
        set_scene_cells(sel_a, full8[:7] + [(own_key, 40)])
        p.key("scene_a", True)
        p.run(400)
        arm_notify()
        p.proc.command(f"knob {48 + slot} 2", "ok")
        p.run(120)
        n_hit, _ = pop_notify()
        got = scene_cells(sel_a)
        check(f"limit (already locked): edits cell 7 ({got[7]}) with no toast ({n_hit} hits)",
              n_hit == 0 and got[:7] == full8[:7] and got[7][0] == own_key and 40 < got[7][1] <= 44)
        p.key("func", True)
        p.run(60)
        p.proc.command(f"knob {48 + slot} -2", "ok")
        p.run(120)
        p.key("func", False)
        p.run(60)
        got = scene_cells(sel_a)
        check(f"limit (clear): FUNC + turn freed cell 7 ({got[7]})",
              bool(got[7][0] & 0x80) and got[:7] == full8[:7])
        arm_notify()
        p.proc.command(f"knob {48 + slot} 3", "ok")
        p.run(120)
        n_hit, _ = pop_notify()
        got = scene_cells(sel_a)
        check(f"limit (relock): new 8th lock stored ({got[7]}) with no toast ({n_hit} hits), Part kept ({part_val})",
              n_hit == 0 and got[:7] == full8[:7] and got[7][0] == own_key and got[7][1] > part_val
              and p.peek(db_part + p2_off + slot, 1)[0] == part_val)
        p.key("scene_a", False)
        p.run(300)

        # A knob push toggles the held scene's page-2 lock, as on page 1, and leaves the page-1 locks behind the
        # window alone. The push is the panel's row 0x27, bit = the knob.
        def push(down, settle=120):
            p.proc.command(f"key 0x27 {(1 << slot) if down else 0:#x}", "ok")
            p.run(settle)

        def page1(sc):
            d = p.peek(db_part + CELL0 - 30 + 0x100 * sc, 256)
            return [d[0x20 * c:0x20 * c + 30] for c in range(8)]

        def part_byte():
            return p.peek(db_part + p2_off + slot, 1)[0]

        for skey, sc, label in (("scene_a", sel_a, "SCENE A"), ("scene_b", sel_b, "SCENE B")):
            set_scene_cells(sc, [(own_key, 40)] + [EMPTY] * 7)
            p1 = page1(sc)
            p.key(skey, True)
            p.run(400)
            push(True)
            held = scene_cells(sc)
            push(False)
            got = scene_cells(sc)
            check(f"push ({label}): a push on a lock keeps it until the release ({held[0]}), which clears it ({got[0]})",
                  held[0] == (own_key, 40) and all(k & 0x80 for k, _ in got))
            p.run(2500)
            check(f"push ({label}): the cleared lock's dial is the Part's again", crop(p) == part)
            push(True)
            push(False)
            got = scene_cells(sc)
            check(f"push ({label}): a push on an unlocked knob locks it to the Part's value ({got[0]}, Part {part_val})",
                  got[0] == (own_key, part_val) and all(k & 0x80 for k, _ in got[1:]))
            push(True)
            p.proc.command(f"knob {48 + slot} 2", "ok")
            p.run(120)
            push(False)
            got = scene_cells(sc)
            check(f"push ({label}): a lock turned while pushed is kept ({got[0]})",
                  got[0][0] == own_key and got[0][1] > part_val)
            set_scene_cells(sc, full8)
            arm_notify()
            push(True)
            push(False)
            n_hit, msgs = pop_notify()
            check(f"push ({label}): a ninth lock is refused with the toast ({n_hit}x: {msgs})",
                  scene_cells(sc) == full8 and n_hit == 1 and msgs == ["8 PAGE-2 LOCKS"])
            check(f"push ({label}): page 1's locks and the Part's value did not move",
                  page1(sc) == p1 and part_byte() == part_val)
            set_scene_cells(sc, [EMPTY] * 8)
            p.key(skey, False)
            p.run(1500)

        # the window closed: the push is stock's page-1 toggle
        set_scene_cells(sel_a, [(own_key, 40)] + [EMPTY] * 7)
        p1 = page1(sel_a)
        p.press("no", settle=400)
        check("push (window closed): NO closed the SETUP window", p.long(0x460d175c) == 0)
        p.key("scene_a", True)
        p.run(400)
        push(True)
        push(False)
        check("push (window closed): page 1's lock toggled, the page-2 lock kept",
              page1(sel_a) != p1 and scene_cells(sel_a)[0] == (own_key, 40))
        push(True)
        push(False)
        check("push (window closed): a second push takes page 1's lock off", page1(sel_a) == p1)
        p.key("scene_a", False)
        set_scene_cells(sel_a, [EMPTY] * 8)
        p.run(300)

        # TEMPO BUS edits a hosted engine's Part bytes through page-2 locks. A remix whose engines run off any track
        # (octabam-bus) hosts none; its bus controls' scene locks are verify_aux_scenes'.
        hosted = (remix is not None and "TEMPO BUS" in remix.modules and bound and "DELAY SERVER" in bound
                  and bound["DELAY SERVER"].menu.fx2_id in p.peek(db_part + 0x8ed88, 8))
        if hosted:
            p.press("tempo", settle=300)
            p.press("down", settle=120)                # DELAY box row 1: TIME (FX2 page-2 slot 5)
            fx2_ids = list(p.peek(db_part + 0x8ed88, 8))
            dly_trk = fx2_ids.index(bound["DELAY SERVER"].menu.fx2_id)
            dly_off = db_part + 0x8f084 + 30 * dly_trk + 5
            dly_part = p.peek(dly_off, 1)[0]
            delta = -3 if dly_part >= 120 else 3
            tb_full8 = [((((dly_trk + 1 + c // 6) % 8) << 4) | (c % 6), 30 + c) for c in range(8)]
            set_scene_cells(sel_a, tb_full8)
            p.key("scene_a", True)
            p.run(250)
            pre_tb = [row[:] for row in p.screen()]
            arm_notify()
            p.proc.command(f"knob 48 {delta}", "ok")
            p.run(150)
            n_hit, msgs = pop_notify()
            check(f"tempo-bus limit: 9th page-2 turn shows 8 PAGE-2 LOCKS ({n_hit}x: {msgs}) and draws on LCD",
                  n_hit == 1 and msgs == ["8 PAGE-2 LOCKS"] and p.screen() != pre_tb)
            check(f"tempo-bus limit: 8 cells and host Part TIME ({dly_part}) undisturbed",
                  scene_cells(sel_a) == tb_full8 and p.peek(dly_off, 1)[0] == dly_part)
            p.run(1500)
            tb_key = (dly_trk << 4) | 5
            set_scene_cells(sel_a, tb_full8[:7] + [(tb_key, 50)])
            arm_notify()
            p.proc.command("knob 48 3", "ok")
            p.run(150)
            n_hit, _ = pop_notify()
            got = scene_cells(sel_a)
            check(f"tempo-bus limit (already locked): edits cell 7 ({got[7]}) with no toast ({n_hit} hits)",
                  n_hit == 0 and got[:7] == tb_full8[:7] and got[7] == (tb_key, 53))
            p.proc.command("key 0x27 0x1", "ok")       # encoder A push
            p.run(50)
            p.proc.command("key 0x27 0x0", "ok")       # encoder A release (no turn -> lockclr)
            p.run(150)
            got = scene_cells(sel_a)
            check(f"tempo-bus limit (clear): encoder push/release freed cell 7 ({got[7]})",
                  bool(got[7][0] & 0x80) and got[:7] == tb_full8[:7])
            arm_notify()
            p.proc.command(f"knob 48 {delta}", "ok")
            p.run(150)
            n_hit, _ = pop_notify()
            got = scene_cells(sel_a)
            check(f"tempo-bus limit (relock): new 8th lock stored ({got[7]}) with no toast ({n_hit} hits)",
                  n_hit == 0 and got[:7] == tb_full8[:7] and got[7] == (tb_key, dly_part + delta)
                  and p.peek(dly_off, 1)[0] == dly_part)
            p.key("scene_a", False)
            p.run(200)
            p.press("tempo", settle=200)

        p.proc.command("watch off", "ok")


if __name__ == "__main__":
    sys.exit(main())
