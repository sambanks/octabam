#!/usr/bin/env python3
"""The demand loader under the port: DLPUMP loads and withdraws an effect as the tracks use it, DLCOPY publishes it.

    python3 tools/verify/verify_dlload.py [REMIX] [--project DIR]       (default test/dlspike)

Builds the remix (default test/dlspike: MODULATION on demand; octabam: four effects) and runs scenarios on the
staged project, each on its own boot, setting track effect ids by poking the live arrays
(0x80000ec4 FX1, 0x80000ecc FX2) and the Part bytes behind them. Effects are numbered as in
Remix.window_demand (k):

  used       T1.. use effects 0..3 on FX1 from the start (one a block) -> each bound, its entry and code in the window
                                                          word for word, seen from both cores
  withdrawn  the same, T1's FX1 back to FILTER at 2 s  -> effect 0 unbound after DLPUMP's GRACE (the remix's: 2 s or 10 s), its span empty, the rest bound
  grace      effect 0 unused at 2 s and used again at 3 s -> still bound, loaded once
  reverb-takes  effect 0 unused at 2 s, a reverb on its block at 2.5 s -> unbound by 3.4 s, well inside the grace
  pick-reverb-unused  effect 0 loaded and unused: the FX2 chooser accepts a reverb on its block, no toast, effect withdrawn
  disk       effect 0 unused at 2 s, USB DISK MODE's flag set at 2.1 s -> still bound past DLPUMP's GRACE, nothing sent
  disk-left  effect 0 used in DISK MODE from before its load; the flag clears at 2 s -> loaded after, by one load
  unused     no track uses any                          -> none bound
  plate-ok / spring-ok  effect 0 in use with PLATE or SPRING REV on its block's track -> loaded, no toast (neither reaches the code)
  race       effect 0 in use, a DARK REV on its block 60 ms later (inside the load debounce) -> never loaded, no block received
  toast text  each effect's toast strings (EVICT Tn FX2 1ST, EVICT <name> 1ST; a soft effect's SC KEY OFF: Tn FX2 / REV) name the track of its own block and the effect's chooser name, and its table row's soft flag is set for a stock_dsp effect only (the generated table)
  two-b, two-a, two-ab-b, two-ab-a  effect 0 on two tracks of one core, and on one track of each core: the instances each have their own r7 (a pcwatch on the proc)
  runs-b<k> / runs-a<k>  T1 (core B) / T5 (core A) uses effect k -> its loaded proc is reached on that core (--dsp-pcwatch)
  reverb-late effect 0 in use and loaded, then at 2 s the FX2 of its block's track becomes DARK REV (a route the choosers do not guard) -> effect 0 moves to its second home
  blocked    effect 0 in use, and the FX2 of its first home's track is DARK REV -> effect 0 is loaded into its second home, no toast
  both-blocked  DARK REV on the FX2 of every home's track -> not loaded, a toast at the next page key
  stuck      effect 0 loaded in its first home, DARK REV already on its other homes' tracks, then on the first's -> it stays, a toast
  moveback   effect 0 loaded in its second home (DARK REV on its first's track), that track back to DELAY at 3 s, DARK REV
             on the second's at 5 s -> effect 0 moves back to its first home (the move that froze a unit, 28 Oct 2026)
  pick-reverb-t4  the same move with the panel's keys: effect 0 in its second home, its first's track back to DELAY at 3 s,
             then DARK REV picked from the FX2 chooser on the second home's track -> the reverb is taken, effect 0 back in its first home
  pick / pick-blocked  T2's chooser (FX1, else FX2; NONE, DOWN to its row, YES) picks effect 0; with the block's track on DARK REV
             the chooser leaves T2's FX1 as it was

`--section core|guard|pick|pick-move|pick-stuck|runs[,..]` runs those scenarios only (the CI units,
reach.SPLIT_GATE_SECTIONS), each part from its own load: `core` is used, withdrawn, grace, the two DISK MODE scenarios, unused and the toast text;
`guard` the reverb guard's load and move scenarios (or, with no guard, the stock reverb ids) with `used` for its
no-toast check; `pick` the effect's chooser scenarios (pick, pick-blocked, pick-both-blocked); `pick-move` the reverb
picks that move the effect (pick-reverb, pick-reverb-t4); `pick-stuck` the reverb picks where it cannot move
(pick-reverb-stuck, pick-reverb-unused); `runs` the runs-* and two-* scenarios. None runs them all. The pick
sections hold at most three scenarios each, so each runs as one wave of OCTABAM_GATE_JOBS (default 3).

Cannot see: the hardware's host-write timing, other projects' use of X:0x2840..0x3fff.
"""
import argparse, json, os, pathlib, re, shutil, subprocess, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401

ROOT = pathlib.Path(__file__).resolve().parents[2]
EMU = ROOT / "out/emu/ot_emu"
PY = ROOT / ".venv/bin/python3"
OUT = ROOT / "out/dlload"
_JOBS = os.environ.get("OCTABAM_GATE_JOBS", "")
JOBS = int(_JOBS) if _JOBS.strip() else 3        # 0 = every scenario at once; unset = 3 (see the launch loop)
STAGE = 0x2900
FX1_LIVE, FX2_LIVE = 0x80000EC4, 0x80000ECC
FX1_PART, FX2_PART = 0x8ED80, 0x8ED88            # a Part's FX ids of track 1, from its bank's base (Part p: + p * PART_STRIDE)
# Every Part of every bank (TRAPS.md trap-otemu-part): the bank the load edits is the one at [0x46c82456], and the chooser
# opens on the Part's id, not the live array's. Until 15 Nov 2026 the gate wrote one Part, 0x402A75E0: bank index 2's
# Part 1. The load edits bank index 0 (a generated project and a unit-made one, 15 Nov 2026), so every chooser pick
# started from the track's own effect instead of NONE and walked past its row (sambanks/octabam#1075).
BANK0, BANK_STRIDE, PART_STRIDE = 0x400E21E0, 0x9B340, 0x18B2
PARTS = [BANK0 + b * BANK_STRIDE + p * PART_STRIDE for b in range(16) for p in range(4)]
FILTER, PLATE, SPRING, DARK = 0x04, 0x14, 0x15, 0x16      # DARK REV is the reverb whose buffer reaches the demand effect's code
KEYS = dict(no=0x32, fx1=0x25, fx2=0x26, down=0x20, yes=0x31, **{f"t{i + 1}": 0x10 + i for i in range(8)})
MEDIUM = 0x460BB422         # nonzero in USB DISK MODE: DLPUMP waits
TOAST = 0x4005A2B8          # the firmware's message popup: every decision the loader makes on a chooser ends here
FAILS = []


def check(what, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {what}" + (f"  {detail}" if detail else ""))
    if not ok:
        FAILS.append(what)


def poke(live, part, track, value):
    """The live id and the same track's id in every Part of every bank (`part` is the offset in a bank)."""
    return ";".join([f"{live + track:#x}={value:#x}"] + [f"{base + part + track:#x}={value:#x}" for base in PARTS])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("remix", nargs="?", default="test/dlspike")
    ap.add_argument("--project", default=os.environ.get("OT_PROJECT", ""))
    ap.add_argument("--set-name", default="BRAINSET")
    ap.add_argument("--name", default="BRAINPRJ")
    ap.add_argument("--ms", type=int, default=7000)
    ap.add_argument("--section", default="", help="comma-separated parts to run: core, guard, pick, runs (default all)")
    a = ap.parse_args()
    project = a.project
    if not project and pathlib.Path("~/.octabam_project").expanduser().is_file():
        project = pathlib.Path("~/.octabam_project").expanduser().read_text().strip()
    if not project:
        print("  [SKIP] verify_dlload: no project (OT_PROJECT=<dir>, --project or ~/.octabam_project)"); return 0
    # A generated empty project (tools/hw/ot_fresh.py) is accepted since 15 Nov 2026: with every Part poked and
    # the remix's GRACE waited out, octabam passes all 80 checks on one (it failed 8 to 12 before, on a generated
    # and on a unit-made project alike: sambanks/octabam#1075).
    if not EMU.is_file():
        print("  [SKIP] verify_dlload: no port binary (make emu-cf)"); return 0
    OUT.mkdir(parents=True, exist_ok=True)

    env = dict(os.environ, REMIX=a.remix, XBUS="1", SPEC="1")
    env.setdefault("BUILD", "0")
    r = subprocess.run([sys.executable, str(ROOT / "tools/build/build_bus.py")], env=env, capture_output=True,
                       text=True, cwd=ROOT)
    if r.returncode:
        sys.exit(f"verify_dlload: building {a.remix} failed:\n{(r.stdout + r.stderr)[-1500:]}")
    image = OUT / "mainos.bin"
    shutil.copy2(ROOT / "out/mainos_bus.bin", image)
    recs = list(json.loads((ROOT / "out/dsp/demand_records.json").read_text()).items())
    from remix import registry
    RX = registry.remix(a.remix)
    order = list(RX.window_demand)
    # A remix whose stock reverbs are gone (octabam-verbs: Remix.dry, or a row of ours on their ids) builds no reverb
    # guard and its loader blocks for no id: the guard's scenarios do not apply, and three of its own replace them.
    GUARDED = bool(RX.window_guard)
    # DLPUMP's GRACE (modules/dlpump/manifest.py): 10 s unless the remix pins 2 s (test/dlspike does, for the port
    # gates). `withdrawn` runs past it. Until 15 Nov 2026 every scenario assumed 2 s, and on octabam (10 s) MODULATION
    # was still bound when the run ended at 7 s (sambanks/octabam#1075).
    pin = (RX.settings or {}).get(("octabam.dlpump", "GRACE"))
    GRACE_MS = 2000 if str(getattr(pin, "value", pin)) == "2 S" else 10000
    VERB = registry.bound(RX).get("VERBERATION") if "VERBERATION" in RX.modules else None
    recs = [dict(next(r for key, r in recs if key == k), key=k) for k in order]
    rec = recs[0]
    mod_id = rec["id"]

    copy = OUT / "project"
    shutil.rmtree(copy, ignore_errors=True)
    copy.mkdir(parents=True)
    for f in pathlib.Path(project).expanduser().iterdir():
        if f.is_file() and f.suffix.lower() == ".work":
            shutil.copy2(f, copy / f.name)

    # one effect a block: the window has four, so with more demand effects than that the ones past the fourth are
    # left out of `used` (each still loads and runs on its own: runs-b<k>, runs-a<k>)
    used = recs[:4]
    every = ";".join(poke(FX1_LIVE, FX1_PART, t, r["id"]) for t, r in enumerate(used))
    block_track = {0: 6, 1: 7, 2: 2, 3: 3}[(rec["addr"] - 0x30000) >> 14 & 3]       # modules/dlpump/manifest.py
    # the chooser that lists effect 0 (FX1 when it has a row there) and its row, from the image's id -> row tables
    img = image.read_bytes()
    row1, row2 = (int.from_bytes(img[addr + 4 * mod_id - 0x40000400:][:4], "big") for addr in (0x400D60D0, 0x400D6150))
    chooser, row = ("fx1", row1) if row1 else ("fx2", row2)
    if not row:
        sys.exit(f"verify_dlload: {rec['key']} (id 0x{mod_id:02x}) is on neither chooser")
    live, part, slot = (FX1_LIVE, FX1_PART, 0) if chooser == "fx1" else (FX2_LIVE, FX2_PART, 8)
    ALT = rec["homes"][1]["addr"]                                                   # its second home
    alt_track = {0: 6, 1: 7, 2: 2, 3: 3}[(ALT - 0x30000) >> 14 & 3]                 # the FX2 track whose slot shares that block
    # DARK REV on the FX2 of every home's track but the first (octabam's MODULATION has four homes), and on all of them
    others = ";".join(poke(FX2_LIVE, FX2_PART, {0: 6, 1: 7, 2: 2, 3: 3}[(h["addr"] - 0x30000) >> 14 & 3], DARK)
                      for h in rec["homes"][1:])
    both = poke(FX2_LIVE, FX2_PART, block_track, DARK) + ";" + others
    every_first = poke(FX1_LIVE, FX1_PART, 0, mod_id)
    reverb_row = int.from_bytes(img[0x400D6150 + 4 * DARK - 0x40000400:][:4], "big")     # DARK REV's row on the FX2 chooser
    scenarios = {
        "used": (every, []),
        "withdrawn": (every, [(2000, poke(FX1_LIVE, FX1_PART, 0, FILTER))]),          # quits past the grace (below)
        "unused": ("", []),
        "disk": (poke(FX1_LIVE, FX1_PART, 0, mod_id),
                 [(2000, poke(FX1_LIVE, FX1_PART, 0, FILTER)), (2100, f"{MEDIUM + 3:#x}=1")]),
        "disk-left": (poke(FX1_LIVE, FX1_PART, 0, mod_id) + f";{MEDIUM + 3:#x}=1", [(2000, f"{MEDIUM + 3:#x}=0")]),
        "plate-ok": (poke(FX1_LIVE, FX1_PART, 0, mod_id) + ";" + poke(FX2_LIVE, FX2_PART, block_track, PLATE), []),      # reverbs the code is clear of
        "spring-ok": (poke(FX1_LIVE, FX1_PART, 0, mod_id) + ";" + poke(FX2_LIVE, FX2_PART, block_track, SPRING), []),
        "race": (poke(FX1_LIVE, FX1_PART, 0, mod_id), [(60, both)]),     # a reverb on every home 60 ms behind the effect
        "grace": (poke(FX1_LIVE, FX1_PART, 0, mod_id),            # unused at 2 s, used again at 3 s: inside the 2 s grace
                  [(2000, poke(FX1_LIVE, FX1_PART, 0, FILTER)), (3000, poke(FX1_LIVE, FX1_PART, 0, mod_id))]),
        "reverb-late": (poke(FX1_LIVE, FX1_PART, 0, mod_id), [(2000, poke(FX2_LIVE, FX2_PART, block_track, DARK))]),
        "blocked": (poke(FX1_LIVE, FX1_PART, 0, mod_id) + ";" + poke(FX2_LIVE, FX2_PART, block_track, DARK), []),      # its first home is under DARK REV
        "both-blocked": (poke(FX1_LIVE, FX1_PART, 0, mod_id) + ";" + both, []),                                         # every home is
        "stuck": (poke(FX1_LIVE, FX1_PART, 0, mod_id) + ";" + others,
                  [(2000, poke(FX2_LIVE, FX2_PART, block_track, DARK))]),                                              # loaded, then nowhere to move to
        "pick": (poke(live, part, 1, 0), []),
        "pick-blocked": (poke(live, part, 1, 0) + ";" + poke(FX2_LIVE, FX2_PART, block_track, DARK), []),
        "pick-both-blocked": (poke(live, part, 1, 0) + ";" + both, []),
        # the move that froze a unit (28 Oct 2026): loaded in the second home, then back to the first when a reverb arrives on the second's track
        "moveback": (poke(FX1_LIVE, FX1_PART, 0, mod_id) + ";" + poke(FX2_LIVE, FX2_PART, block_track, DARK),
                     [(3000, poke(FX2_LIVE, FX2_PART, block_track, 0x08)), (5000, poke(FX2_LIVE, FX2_PART, alt_track, DARK))]),
        # the same with the panel's keys, as on the unit: the reverb is picked on the second home's track from the chooser
        # the second home's track starts on NONE, as pick-reverb's does: the chooser opens on the Part's id
        "pick-reverb-t4": (every_first + ";" + poke(FX2_LIVE, FX2_PART, block_track, DARK) + ";"
                           + poke(FX2_LIVE, FX2_PART, alt_track, 0),
                           [(3000, poke(FX2_LIVE, FX2_PART, block_track, 0x08))]),
        "pick-reverb": (every_first + ";" + poke(FX2_LIVE, FX2_PART, block_track, 0), []),
        "pick-reverb-stuck": (every_first + ";" + poke(FX2_LIVE, FX2_PART, block_track, 0) + ";" + others, []),
        "pick-reverb-unused": (every_first + ";" + poke(FX2_LIVE, FX2_PART, block_track, 0),
                               [(2000, poke(FX1_LIVE, FX1_PART, 0, FILTER))]),         # loaded, but no track uses it
        "reverb-takes": (poke(FX1_LIVE, FX1_PART, 0, mod_id),                           # unused at 2 s, a reverb arrives at 2.5 s
                         [(2000, poke(FX1_LIVE, FX1_PART, 0, FILTER)), (2500, poke(FX2_LIVE, FX2_PART, block_track, DARK))]),
    }
    if not GUARDED:
        for t in ("plate-ok", "spring-ok", "race", "reverb-late", "blocked", "both-blocked", "stuck", "pick-blocked", "pick-both-blocked", "moveback", "pick-reverb-t4", "pick-reverb", "pick-reverb-stuck", "pick-reverb-unused", "reverb-takes"):
            del scenarios[t]
        scenarios["dark-id-ok"] = (poke(FX1_LIVE, FX1_PART, 0, mod_id) + ";" + poke(FX2_LIVE, FX2_PART, block_track, DARK), [])
        scenarios["dark-id-both-ok"] = (poke(FX1_LIVE, FX1_PART, 0, mod_id) + ";" + both, [])
        if VERB is not None:
            scenarios["verb-ok"] = (poke(FX1_LIVE, FX1_PART, 0, mod_id) + ";"
                                    + poke(FX2_LIVE, FX2_PART, block_track, VERB.menu.fx2_id), [])
    watch = {}
    for k, r in enumerate(recs):                                   # every effect, on a track of each core
        scenarios[f"runs-b{k}"] = (poke(FX1_LIVE, FX1_PART, 0, r["id"]), [])      # T1 is on core B
        scenarios[f"runs-a{k}"] = (poke(FX1_LIVE, FX1_PART, 4, r["id"]), [])      # T5 is on core A
        watch[f"runs-b{k}"], watch[f"runs-a{k}"] = f"1:{r['proc']:x}", f"0:{r['proc']:x}"
    TWO = {"two-b": ((0, 1), 1, 2), "two-a": ((4, 5), 0, 2),             # tag: (tracks, watched core, instances it sees)
           "two-ab-b": ((0, 4), 1, 1), "two-ab-a": ((0, 4), 0, 1)}       # one track on each core, the same effect
    for tag, (tracks, core, _) in TWO.items():
        scenarios[tag] = (";".join(poke(FX1_LIVE, FX1_PART, t, rec["id"]) for t in tracks), [])
        watch[tag] = f"{core}:{rec['proc']:x}"
    # --section: the scenarios of the parts asked for (the checks below read only theirs)
    parts = ("core", "guard", "pick", "pick-move", "pick-stuck", "runs")
    want = set(x for x in a.section.split(",") if x) or set(parts)
    if want - set(parts):
        sys.exit(f"verify_dlload: no section {', '.join(sorted(want - set(parts)))} (have {', '.join(parts)})")
    def part(tag):
        if tag.startswith(("runs-", "two-")):
            return {"runs"}
        if tag in ("pick-reverb", "pick-reverb-t4"):
            return {"pick-move"}
        if tag in ("pick-reverb-stuck", "pick-reverb-unused"):
            return {"pick-stuck"}
        if tag.startswith("pick"):
            return {"pick"}
        if tag == "used":
            return {"core", "guard"}
        if tag in ("withdrawn", "grace", "unused", "disk", "disk-left"):
            return {"core"}
        return {"guard"}
    scenarios = {t: v for t, v in scenarios.items() if part(t) & want}
    # ONE LOAD, the scenarios forked from it (ot_emu --scenario). Until 16 Nov 2026 every scenario was a boot and a
    # load of its own: measured on octabam with a generated project, 4 CPUs, three at a time, a run took about 270 s
    # of which the 7 s script took about 65 (a 13.5 s script took 61 s more) -- the boot and the 18.75 s load were
    # three quarters of 34 runs, and the gate did not finish in 75 minutes alone on a CI runner
    # (sambanks/octabam#1139, run 43823203810). A forked child takes its post-load options: the script, the first
    # pokes, the peeks, the dump, and its PC watch (--watch-pc on the toast or --dsp-pcwatch), which ot_emu arms at
    # the fork. A watch given to a child of a port without that arming is parsed and never armed: the checks that
    # want a toast or an arrival fail then, the ones that want none would pass.
    args, groups = {}, {}
    for tag, (first, later) in scenarios.items():
        lines = [f"{ms} poke {p}" for ms, p in later]
        if tag.startswith("pick"):
            t = 1500 if not tag.startswith("pick-reverb") else 3500   # after the load has landed
            if tag.startswith("pick-reverb"):
                keys = ((f"t{(alt_track if tag == 'pick-reverb-t4' else block_track) + 1}", 400), ("fx2", 160), ("fx2", 800)) + (("down", 500),) * reverb_row + (("yes", 1500),)
            else:
                keys = (("no", 400), ("t2", 400), (chooser, 160), (chooser, 800)) + (("down", 500),) * row + (("yes", 1500),)
            if tag.startswith("pick-reverb"):
                lines += [f"1500 key {KEYS['no']:#x} down", f"1540 key {KEYS['no']:#x} up"]
            for k, gap in keys:
                lines += [f"{t} key {KEYS[k]:#x} down", f"{t + 40} key {KEYS[k]:#x} up"]
                t += 40 + gap
        if tag in ("used", "blocked", "both-blocked", "stuck", "reverb-late", "plate-ok", "spring-ok",
                                             "dark-id-ok", "dark-id-both-ok", "verb-ok"):               # a page key after the decision: where a deferred toast shows
            lines += [f"{a.ms - 800} key {KEYS['fx1']:#x} down", f"{a.ms - 760} key {KEYS['fx1']:#x} up"]
        # the script is read in order, so a quit that is earlier than the last key waits for it; after a pick that moves
        # an effect, the reload (the debounce, then three sends) needs a few seconds past the last key
        end = (t + 3000) if tag in ('pick-reverb', 'pick-reverb-t4') else 3400 if tag == 'reverb-takes' else a.ms
        if tag in ("withdrawn", "disk"):
            end = max(end, 2000 + GRACE_MS + 1500)          # unused from 2 s; the withdraw lands in the frames after
        lines.append(f"{end} quit")
        (OUT / f"{tag}.script").write_text("\n".join(lines) + "\n")
        dump = OUT / f"{tag}_ids.bin"
        peeks = ";".join(f"{c}:X:{STAGE:x},1;{c}:X:{0x33DA3 + 8 * k:x},8;{c}:P:{r['addr']:x},{len(r['words'])}"
                         for c in (0, 1) for k, r in enumerate(recs))
        args[tag] = ["--live-script", OUT / f"{tag}.script", "--dsp-peek", peeks, "--mem-dump", f"{FX1_LIVE:#x},16={dump}"]
        if first:
            args[tag] += ["--step", "-:poke:" + first]
        args[tag] += ["--dsp-pcwatch", watch[tag]] if tag in watch else ["--watch-pc", f"{TOAST:#x}"]
        groups.setdefault((), []).append(tag)
    for tag in scenarios:
        (OUT / f"{tag}.txt").unlink(missing_ok=True)
        if any(" " in str(x) for x in args[tag]) or " " in str(OUT):
            sys.exit(f"verify_dlload: a space in {tag}'s arguments or in {OUT}: a --scenario line is split on spaces")
    # OCTABAM_GATE_JOBS caps the emulators running at once (each holds about 1 GB); unset it is 3, and 0 starts
    # every scenario together. Uncapped, the run held about 14 GB: on a 16 GB machine the kernel's memory killer
    # took it, and in CI (sambanks/octabam#1129, 15 Nov 2026, twice) the runner was shut down 2 minutes after
    # this gate started, taking the unit's other jobs with it. A group counts as its children (its load is one
    # emulator, and the parent only waits once they are forked).
    running = []
    def weight(tags):
        return min(len(tags), JOBS) if JOBS else len(tags)
    for n, (boot, tags) in enumerate(sorted(groups.items(), key=lambda g: -len(g[1]))):
        card = OUT / f"group{n}.img"
        r = subprocess.run([str(PY), str(ROOT / "tools/emu/ot_emu/stage_card.py"), str(copy), a.set_name, a.name,
                            "--tree", str(OUT / f"tree_group{n}"), "--out", str(card)], cwd=ROOT,
                           capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"verify_dlload: stage_card failed:\n{r.stdout[-800:]}{r.stderr[-800:]}")
        cmd = [EMU, "--image", image, "--card", card, "--set", a.set_name, "--project", a.name, "--load-ms", "90000",
               "--mkii", "--dsp", "--frame", *boot, "--scenario-jobs", weight(tags)]
        for tag in tags:
            cmd += ["--scenario", " ".join(map(str, [OUT / f"{tag}.txt", *args[tag]]))]
        while JOBS and running and sum(w for p, w in running if p.poll() is None) + weight(tags) > JOBS:
            time.sleep(0.5)
        fh = open(OUT / f"group{n}.txt", "w")
        running.append((subprocess.Popen(list(map(str, cmd)), cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT), weight(tags)))
        fh.close()
    for p, _w in running:
        p.wait()
    texts = {}
    for tag in scenarios:
        log = OUT / f"{tag}.txt"
        texts[tag] = log.read_text(errors="replace") if log.is_file() else ""
        if "ended on quit" not in texts[tag]:
            sys.exit(f"verify_dlload: the {tag} run did not finish -- {log} (its load: {OUT}/group*.txt)")

    def peek(tag, core, space, addr):
        m = re.search(rf"core {core} {space}:0x0*{addr:x}:([^\n]*)", texts[tag])
        return [int(t, 16) for t in m.group(1).split()] if m else []

    if "core" in want:
        core_checks(texts, peek, recs, used)
    def toasts(tag):
        m = re.search(r"watch-pc[^\n]*?(\d+) hit", texts[tag])
        return int(m.group(1)) if m else -1

    if "guard" in want and GUARDED:
        guard_checks(texts, peek, toasts, recs, rec, ALT, block_track, alt_track)
    if want & {"pick", "pick-move", "pick-stuck"} and GUARDED:
        pick_checks(texts, peek, toasts, recs, rec, ALT, block_track, alt_track, chooser, slot, mod_id, OUT, want)
    if "guard" in want and not GUARDED:
        print("no guard (the stock reverbs are gone):")
        for tag, what in (("dark-id-ok", "DARK REV's id on its block's FX2"), ("dark-id-both-ok", "DARK REV's id on every home's FX2"),
                          ("verb-ok", "VERBERATION on its block's FX2")):
            if tag not in texts:
                continue
            entry = peek(tag, 1, "X", 0x33DA3)
            check(f"{recs[0]['key']} loads in its first home with {what}, and no toast is shown",
                  entry[:1] == [0xB0A5ED] and entry[3] == rec["addr"] and toasts(tag) == 0,
                  f"{[hex(w) for w in entry[:8]]}, toast calls {toasts(tag)}")
        check("no toast when nothing collides", toasts("used") == 0, f"toast calls: used {toasts('used')}")
    if "pick" in want and not GUARDED:
        print("pick:")
        ids = (OUT / "pick_ids.bin").read_bytes()
        check(f"T2's {chooser.upper()} chooser picks {recs[0]['key']}", ids[slot + 1] == mod_id, f"{chooser} of T2 = 0x{ids[slot + 1]:02x}")
        check("no toast for a pick when nothing collides", toasts("pick") == 0, f"toast calls: pick {toasts('pick')}")
    if "runs" in want:
        runs_checks(texts, recs, rec, TWO)
    if "core" in want:
        toast_text_checks(order)
    print("PASS" if not FAILS else "FAIL")
    return 1 if FAILS else 0


def core_checks(texts, peek, recs, used):
    print("used:")
    for k, r in enumerate(used):
        n = len(r["words"])
        for c in (1, 0):
            entry = peek("used", c, "X", 0x33DA3 + 8 * k)
            check(f"core {c}: {r['key']} is bound with its entries and span",
                  entry[:5] == [0xB0A5ED, r["init"], r["proc"], r["addr"], r["addr"] + n], f"{[hex(w) for w in entry]}")
            if c == 1:
                check(f"{r['key']}: the copier counted three blocks received, none refused, three published (DLPROBE's counters)",
                      entry[5:8] == [3, 0, 3], f"{entry[5:8]}")
            code = peek("used", c, "P", r["addr"])
            # a block may end in zero words that are the code's own data, not code (SIDECHAIN_COMPRESSOR's key window and
            # counters, written once it runs): compared up to the last non-zero word of the record
            m = max((i for i, w in enumerate(r["words"]) if w), default=-1) + 1
            note = f" (its last {n - m} words are data the running code writes)" if m < n else ""
            check(f"core {c}: {r['key']}'s code is in the window, every word{note}",
                  code[:m] == r["words"][:m] and len(code) == n, f"{len(code)} of {n} words read")
    check("the doorbell was consumed", peek("used", 1, "X", STAGE) == [0])
    print("withdrawn:")
    entry = peek("withdrawn", 1, "X", 0x33DA3)
    check(f"{recs[0]['key']} is unbound and its span empty", entry[:1] == [0] and entry[3:5] == [0, 0], f"{[hex(w) for w in entry]}")
    for k, r in enumerate(used[1:], 1):
        check(f"{r['key']} stays bound", peek("withdrawn", 1, "X", 0x33DA3 + 8 * k)[:1] == [0xB0A5ED])
    print("grace:")
    entry = peek("grace", 1, "X", 0x33DA3)
    check(f"{recs[0]['key']} stays loaded through a short gap in use, and is not loaded a second time",
          entry[:1] == [0xB0A5ED] and entry[5:8] == [3, 0, 3], f"{[hex(w) for w in entry]}")
    print("disk mode:")
    entry = peek("disk", 1, "X", 0x33DA3)
    check(f"{recs[0]['key']} is not withdrawn in USB DISK MODE, however long it is unused", entry[:1] == [0xB0A5ED], f"{[hex(w) for w in entry]}")
    entry = peek("disk-left", 1, "X", 0x33DA3)
    check(f"{recs[0]['key']} is loaded once DISK MODE is left, by one load's three sends",
          entry[:1] == [0xB0A5ED] and entry[5:8] == [3, 0, 3], f"{[hex(w) for w in entry]}")
    print("unused:")
    for k, r in enumerate(recs):
        check(f"{r['key']} was never bound", peek("unused", 1, "X", 0x33DA3 + 8 * k)[:1] == [0])


def runs_checks(texts, recs, rec, TWO):
    print("runs:")
    for k, r in enumerate(recs):
        for tag, core in ((f"runs-b{k}", 1), (f"runs-a{k}", 0)):
            m = re.search(r"dsp pcwatch:[^\n]*\n((?: +\d+ [^\n]*\n)*)", texts[tag])
            arrivals = len(m.group(1).splitlines()) if m else None
            check(f"core {core}: {r['key']}'s loaded proc is reached on a track of that core", bool(arrivals),
                  f"arrivals at P:0x{r['proc']:x}: {arrivals}")
    print("instances:")
    for tag, (tracks, core, want) in TWO.items():
        m = re.search(r"dsp pcwatch:[^\n]*\n((?: +\d+ [^\n]*\n)*)", texts[tag])
        rows = [ln.split() for ln in m.group(1).splitlines()] if m else []
        bases = sorted({int(f[16], 16) for f in rows if len(f) > 16})
        check(f"{rec['key']} on tracks {[t + 1 for t in tracks]}: core {core} runs {want} instance(s), each with its own r7",
              len(bases) == want, f"{len(rows)} arrivals, r7 = {[hex(b) for b in bases]}")


def toast_text_checks(order):
    from remix import registry
    print("toast text:")
    inc = max((ROOT / "out/platform/runtime").glob("*_dlpump.inc/remix.inc"), key=lambda f: f.stat().st_mtime)
    text = inc.read_text()
    rows = [list(map(str.strip, m.split(","))) for m in re.findall(r"\.long\s+(0x[0-9a-f]+,\s*\d+,\s*dl_hm\d+[^\n]*)", text)]
    for k, key in enumerate(order):
        track = int(rows[k][1]) + 1
        name = registry.modules()[key].menu.fullname.decode().upper()[:10]
        need = re.search(rf'dl_need{k}: \.asciz "([^"]*)"', text).group(1)
        hold = re.search(rf'dl_hold{k}: \.asciz "([^"]*)"', text).group(1)
        soft = bool(registry.modules()[key].menu.stock_dsp)       # DLPUMP's soft effect (modules/dlpump/README.md)
        if soft:
            want_need, want_hold = f"SC KEY OFF: T{track} FX2", f"SC KEY OFF: T{track} REV"
        else:
            want_need, want_hold = f"EVICT T{track} FX2 1ST", f"EVICT {name} 1ST"
        check(f"{key}: its toasts name its block's track T{track}{' (soft: nothing is refused)' if soft else ''}",
              need == want_need and hold == want_hold, f"{need!r}, {hold!r}")
        check(f"{key}: its table row's soft flag is {int(soft)}", rows[k][7] == str(int(soft)), f"{rows[k][7]!r}")


def guard_checks(texts, peek, toasts, recs, rec, ALT, block_track, alt_track):
    """The reverb guard's load and move scenarios: a remix with Remix.window_guard (the stock reverbs run beside
    loaded code)."""
    print("reverb-late:")
    entry = peek("reverb-late", 1, "X", 0x33DA3)
    check(f"{recs[0]['key']} moves to its second home when a stock reverb that reaches its code arrives on its block "
          f"(P:0x{ALT:05x}), loaded twice and intact", entry[0] == 0xB0A5ED and entry[3] == ALT and entry[5:8] == [6, 0, 6],
          f"{[hex(w) for w in entry]}")
    print("blocked:")
    entry = peek("blocked", 1, "X", 0x33DA3)
    check(f"{recs[0]['key']} is loaded into its second home when the first is under a reverb that reaches it",
          entry[0] == 0xB0A5ED and entry[3] == ALT and entry[5:8] == [3, 0, 3], f"{[hex(w) for w in entry]}")
    print("both-blocked:")
    check(f"{recs[0]['key']} is not loaded when every home is under such a reverb", peek("both-blocked", 1, "X", 0x33DA3)[:1] == [0])
    print("stuck:")
    entry = peek("stuck", 1, "X", 0x33DA3)
    check(f"{recs[0]['key']} stays in its first home when a reverb reaches it and its other homes are taken",
          entry[0] == 0xB0A5ED and entry[3] == rec["addr"] and entry[5:8] == [3, 0, 3], f"{[hex(w) for w in entry]}")
    print("moveback:")
    entry = peek("moveback", 1, "X", 0x33DA3)
    check(f"{recs[0]['key']}, loaded in its second home, moves back to its first when a reverb that reaches the second arrives",
          entry[0] == 0xB0A5ED and entry[3] == rec["addr"] and entry[5:8] == [6, 0, 6], f"{[hex(w) for w in entry]}")
    print("race:")
    entry = peek("race", 1, "X", 0x33DA3)
    check(f"{recs[0]['key']} is not loaded when reverbs arrive on every home 60 ms after it (a project load writes the ids over a stretch of frames)",
          entry[:1] == [0] and entry[5:6] == [0], f"{[hex(w) for w in entry]}")
    check("an effect with no home free says so at the next page key, and one that loads in its second home does not",
          toasts("both-blocked") >= 1 and toasts("blocked") == 0, f"toast calls: both-blocked {toasts('both-blocked')}, blocked {toasts('blocked')}")
    check("a reverb that reaches a loaded effect that cannot move (and runs dry) says so at the next page key; a move shows none",
          toasts("stuck") >= 1 and toasts("reverb-late") == 0, f"toast calls: stuck {toasts('stuck')}, reverb-late {toasts('reverb-late')}")
    check("no toast when nothing collides", toasts("used") == 0, f"toast calls: {toasts('used')}")
    print("clear reverbs:")
    for tag, rname in (("plate-ok", "PLATE REV"), ("spring-ok", "SPRING REV")):
        entry = peek(tag, 1, "X", 0x33DA3)
        check(f"{recs[0]['key']} loads with {rname} on its block's FX2 (the reverb's buffer ends below the code), and no toast is shown",
              entry[:1] == [0xB0A5ED] and toasts(tag) == 0, f"{[hex(w) for w in entry[:8]]}, toast calls {toasts(tag)}")
    print("reverb-takes:")
    entry = peek("reverb-takes", 1, "X", 0x33DA3)
    check(f"a reverb arriving on an unused loaded effect's block takes it at once: {recs[0]['key']} is unbound 0.9 s later, inside the grace",
          entry[:1] == [0], f"{[hex(w) for w in entry]}")



def pick_checks(texts, peek, toasts, recs, rec, ALT, block_track, alt_track, chooser, slot, mod_id, OUT, want):
    """The reverb guard's chooser scenarios (pick*): the panel's picks of the effect and of a reverb on its block."""
    if "pick" in want:
        pick_effect_checks(toasts, recs, chooser, slot, mod_id, OUT)
    if "pick-move" in want:
        pick_move_checks(peek, toasts, recs, rec, ALT, block_track, alt_track, OUT)
    if "pick-stuck" in want:
        pick_stuck_checks(peek, toasts, recs, block_track, OUT)


def pick_effect_checks(toasts, recs, chooser, slot, mod_id, OUT):
    print("pick:")
    ids = {t: (OUT / f"{t}_ids.bin").read_bytes() for t in ("pick", "pick-blocked", "pick-both-blocked")}
    check(f"T2's {chooser.upper()} chooser picks {recs[0]['key']} when it can be loaded", ids["pick"][slot + 1] == mod_id, f"{chooser} of T2 = 0x{ids['pick'][slot + 1]:02x}")
    check("and picks it when only its first home is under a reverb that reaches it (it loads into the second)",
          ids["pick-blocked"][slot + 1] == mod_id, f"{chooser} of T2 = 0x{ids['pick-blocked'][slot + 1]:02x}")
    check("and leaves T2's effect as it was when every home is", ids["pick-both-blocked"][slot + 1] == 0,
          f"{chooser} of T2 = 0x{ids['pick-both-blocked'][slot + 1]:02x}")
    check("a refused pick shows a toast, an allowed one does not",
          toasts("pick-both-blocked") >= 1 and toasts("pick") == 0 and toasts("pick-blocked") == 0,
          f"toast calls: pick {toasts('pick')}, pick-blocked {toasts('pick-blocked')}, pick-both-blocked {toasts('pick-both-blocked')}")


def pick_move_checks(peek, toasts, recs, rec, ALT, block_track, alt_track, OUT):
    print("pick-reverb:")
    rv = (OUT / "pick-reverb_ids.bin").read_bytes()
    check(f"a stock reverb chosen on the FX2 slot of {recs[0]['key']}'s block is accepted while the effect has another home to move to",
          rv[8 + block_track] == DARK and toasts("pick-reverb") == 0,
          f"FX2 of track {block_track + 1} = 0x{rv[8 + block_track]:02x}, toast calls {toasts('pick-reverb')}")
    entry = peek("pick-reverb", 1, "X", 0x33DA3)
    check(f"and the effect moves: it is bound in its second home", entry[0] == 0xB0A5ED and entry[3] == ALT, f"{[hex(w) for w in entry]}")
    print("pick-reverb-t4:")
    rv = (OUT / "pick-reverb-t4_ids.bin").read_bytes()
    check(f"a stock reverb chosen on the FX2 slot of {recs[0]['key']}'s second home, while the code is there, is accepted",
          rv[8 + alt_track] == DARK and toasts("pick-reverb-t4") == 0,
          f"FX2 of track {alt_track + 1} = 0x{rv[8 + alt_track]:02x}, toast calls {toasts('pick-reverb-t4')}")
    entry = peek("pick-reverb-t4", 1, "X", 0x33DA3)
    check(f"and the effect moves back: it is bound in its first home", entry[0] == 0xB0A5ED and entry[3] == rec["addr"], f"{[hex(w) for w in entry]}")


def pick_stuck_checks(peek, toasts, recs, block_track, OUT):
    print("pick-reverb-stuck:")
    rv = (OUT / "pick-reverb-stuck_ids.bin").read_bytes()
    check(f"a stock reverb chosen there is refused when the other home is taken",
          rv[8 + block_track] == 0, f"FX2 of track {block_track + 1} = 0x{rv[8 + block_track]:02x}")
    check("and the refusal shows a toast", toasts("pick-reverb-stuck") >= 1, f"toast calls: {toasts('pick-reverb-stuck')}")
    print("pick-reverb-unused:")
    rv = (OUT / "pick-reverb-unused_ids.bin").read_bytes()
    check("a reverb chosen on the block of a loaded effect that no track uses is accepted, without a toast",
          rv[8 + block_track] == DARK and toasts("pick-reverb-unused") == 0,
          f"FX2 of track {block_track + 1} = 0x{rv[8 + block_track]:02x}, toast calls {toasts('pick-reverb-unused')}")
    check(f"and {recs[0]['key']} is withdrawn for it",
          peek("pick-reverb-unused", 1, "X", 0x33DA3)[:1] == [0])

if __name__ == "__main__":
    sys.exit(main())
