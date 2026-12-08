"""verify_neighbor_return -- a NEIGHBOR chain plays out of its source track.

    python3 tools/verify/verify_neighbor_return.py REMIX [--project DIR]

The fixture is the project (OT_PROJECT, --project or ~/.octabam_project)
with, in every part of banks 1 and 2: T1 a THRU machine on inputs A|B, T2 a
NEIGHBOR, both with FX1 and FX2 SEND and a trig on step 1 of every pattern,
T2's AMP VOL at 127 (so the chain's output is about 12 dB above T1's own
sound and the two cannot be mistaken). T3-T8 are left as the project has
them, with no trigs. The input is seeded noise on A and B.

The selected image (out/mainos_bus.bin) and the stock OS (out/raw) each boot
once, with the same script of pokes at frames after the transport start:
T1's LEVEL byte (0x80000c50) to 0 and back, then T2's (0x80000c52), then
T1's MUTE bit (0x8000000a bit 0), then T2's (bit 1). At the end of each
window the mixer page the frame builder wrote ([0x80003c10]: per track cue,
MAIN, XLV, split) is dumped, and MAIN OUT is measured over the window.

Checks, with NEIGHBOR RETURN: in every window T1's cue and MAIN are 0 and
T2's record is T1's own (levels, mute); MAIN OUT is silent while T1's level
is 0 or T1 is muted and plays while T2's level is 0 or T2 is muted; while
it plays it is as loud as stock's chain (within 1 dB), so the signal is the
chain's, through T2. Control, stock: the same windows give the opposite
pattern (T2 governs), so the fixture and the pokes reach what they claim.

What it cannot see: a unit; SOLO, CUE and the crossfader (they reach MAIN
through the same record: the cue and XLV words are checked to move, not
heard); a chain longer than two tracks or on T5-T8 (the same loop per
core). SKIPs without a project or the port.
"""
import argparse, contextlib, io, math, os, pathlib, shutil, struct, subprocess, sys, wave

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools")); import toolpath  # noqa: E402,F401
sys.path.insert(0, str(ROOT / "tools/verify"))
from remix import registry  # noqa: E402
import gatekit  # noqa: E402

EMU = ROOT / "out/emu/ot_emu"
PY = ROOT / ".venv/bin/python3"
OUT = ROOT / "out/neighbor_return"
STOCK_IMAGE = ROOT / "out/raw/section_3_MAIN_OS.bin"
BASE = 0x40000400
SITE, SITE_STOCK = 0x40004E22, bytes.fromhex("2239800000e0")

THRU, NEIGHBOR = 2, 3
BANKS = (1, 2)
THRU_PAGE = 0x33 + 12            # stems_fixture.py: INAB, VOL, ---, INCD, VOL
LEVEL = 0x80000c50               # + 2t: track t's LEVEL byte (the builder smooths it into 0x80000c60)
MUTE = 0x8000000a                # MUTE_STATE's mute byte, bit t
PAGE_PTR, RING, RING_LEN = 0x80003c10, 0x80005460, 0x200

# (frame after the transport start, pokes, name, who should be heard: None = nobody)
W = 100
SCRIPT = (
    (10, ((LEVEL, 127), (LEVEL + 2, 127)), "both at 127"),
    (1 * W, ((LEVEL, 0),), "T1 LEVEL 0"),
    (2 * W, ((LEVEL, 127), (LEVEL + 2, 0)), "T2 LEVEL 0"),
    (3 * W, ((LEVEL + 2, 127), (MUTE, 1)), "T1 muted"),
    (4 * W, ((MUTE, 2),), "T2 muted"),
    (5 * W, ((MUTE, 0),), "unmuted"),
)
FRAMES = 6 * W
SETTLE = 40                      # frames a change takes to reach MAIN OUT (the level ramp, the page ring)


def fixture(pdir, card):
    import ot_project
    import emu_card
    ot_project.guard_backup = lambda: None
    src = OUT / "project"
    if src.exists():
        shutil.rmtree(src)
    src.mkdir(parents=True)
    for f in pdir.iterdir():
        if f.is_file() and f.suffix.lower() in (".work", ".strd"):
            shutil.copy2(f, src / f.name)
    for bank in BANKS:
        for part in (1, 2, 3, 4):
            ot_project.set_machine_type(src, bank, part, 1, THRU, mirror=True, guard=False)
            ot_project.set_machine_type(src, bank, part, 2, NEIGHBOR, mirror=True, guard=False)
        for pat in range(16):
            for t in (0, 1):
                ot_project.set_pattern_trig(src, bank, pat, t, 1, guard=False)

        def mut(data):
            for p in range(ot_project.NPARTS_ALL):
                off = ot_project.PART_BASE + p * ot_project.PART_STRIDE
                b = off + THRU_PAGE                        # T1: INAB 1 (A|B stereo) at VOL 127, INCD off
                data[b], data[b + 1], data[b + 3], data[b + 4] = 1, 127, 0, 0x40
                data[off + ot_project.P1_OFF - 3 + 1 * ot_project.TRACK_STRIDE] = 127   # T2's AMP VOL
        ot_project._bank_write(src, bank, mut, guard=False)
    for t in (1, 2):
        ot_project.set_fx(src, "fx1", t, "SEND", guard=False)
        ot_project.set_fx(src, "fx2", t, "SEND", guard=False)
    data, name = emu_card.stage_project(src, "NRET", "NRET", tree=str(OUT / "tree"))
    card.write_bytes(data)
    noise(OUT / "in.wav")
    return name


def noise(path, seconds=12, amp=8192):
    """Four channels (C, D, A, B: ot_emu --audio-in's order), seeded noise on A and B."""
    import array, random
    rng = random.Random(0x4E42)
    n = 44100 * seconds
    data = array.array("h")
    for _ in range(n):
        data.extend((0, 0, rng.randint(-amp, amp), rng.randint(-amp, amp)))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(4); w.setsampwidth(2); w.setframerate(44100)
        w.writeframes(data.tobytes())


def run(tag, image, card, project):
    c = OUT / f"{tag}.img"
    shutil.copy2(card, c)
    cmd = [EMU, "--image", image, "--card", c, "--set", "NRET", "--project", project, "--load-ms", "90000",
           "--dsp", "--audio-in", OUT / "in.wav", "--audio-out", OUT / tag,
           "--sequencer", "--internal-clock", "--frames", FRAMES, "--main-level", "64", "--pre-roll", "40"]
    for i, (frame, pokes, _) in enumerate(SCRIPT):
        cmd += ["--step", f"{frame}:poke:" + ";".join(f"{a:#x}={v}" for a, v in pokes)]
        end = SCRIPT[i + 1][0] if i + 1 < len(SCRIPT) else FRAMES
        cmd += ["--step", f"{end - 2}:dump:{PAGE_PTR:#x},4={OUT / f'{tag}.{i}.ptr'};"
                          f"{RING:#x},{RING_LEN}={OUT / f'{tag}.{i}.ring'}"]
    log = OUT / f"{tag}.txt"
    with open(log, "w") as f:
        f.write(" ".join(map(str, cmd)) + "\n"); f.flush()
        r = subprocess.run(list(map(str, cmd)), cwd=ROOT, stdout=f, stderr=subprocess.STDOUT)
    if r.returncode:
        sys.exit(f"verify_neighbor_return: ot_emu exit {r.returncode} -- {log}")
    pages = []
    for i in range(len(SCRIPT)):
        ptr = int.from_bytes((OUT / f"{tag}.{i}.ptr").read_bytes(), "big")
        ring = (OUT / f"{tag}.{i}.ring").read_bytes()
        off = ptr - RING
        page = ring[off:off + 0x50] if 0 <= off <= RING_LEN - 0x50 else b""
        pages.append([struct.unpack_from(">4H", page, 8 * t) if page else None for t in range(8)])
    return pages, main_out(OUT / f"{tag}_core0.wav"), log.read_text()


def main_out(path):
    """MAIN L from core 0's TX0 (words 2 and 3 are MAIN L and R, verify_stems.main_capture)."""
    with wave.open(str(path)) as w:
        n, c = w.getnframes(), w.getnchannels()
        raw = w.readframes(n)
    return [int.from_bytes(raw[(i * c + 2) * 3:(i * c + 2) * 3 + 3], "little", signed=True) for i in range(n)]


def windows(pcm):
    """RMS (dBFS) of each script window's settled part. The capture ends with the run's last
    frame, so a window's samples are counted back from the end of the WAV."""
    end = len(pcm)
    out = []
    for i, (frame, _, _) in enumerate(SCRIPT):
        stop = SCRIPT[i + 1][0] if i + 1 < len(SCRIPT) else FRAMES
        a = end - (FRAMES - frame - SETTLE) * 16
        b = end - (FRAMES - stop) * 16
        seg = pcm[max(a, 0):max(b, 0)]
        ms = sum(x * x for x in seg) / max(len(seg), 1)
        out.append(10 * math.log10(ms / float(1 << 46)) if ms else -200.0)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("remix", nargs="?", default=os.environ.get("REMIX"))
    ap.add_argument("--project", default=os.environ.get("OT_PROJECT", ""))
    a = ap.parse_args()
    GATE = gatekit.Gate()
    check = GATE.check
    remix = registry.remix(a.remix)
    if "NEIGHBOR RETURN" not in remix.modules:
        GATE.na("verify_neighbor_return", f"{a.remix} carries no NEIGHBOR RETURN"); return 0
    project = a.project
    if not project and pathlib.Path("~/.octabam_project").expanduser().is_file():
        project = pathlib.Path("~/.octabam_project").expanduser().read_text().strip()
    if not project:
        GATE.skip("verify_neighbor_return", "no project (OT_PROJECT=<dir>, --project or ~/.octabam_project)"); return 0
    if not EMU.is_file():
        GATE.skip("verify_neighbor_return", "no port binary (make emu-cf)"); return 0
    pdir = pathlib.Path(project).expanduser()
    if not (pdir / "project.work").is_file():
        sys.exit(f"verify_neighbor_return: {pdir} is not a project")
    image = ROOT / "out/mainos_bus.bin"
    img = image.read_bytes()
    check("the image carries the detour at 0x40004e22 (the builder's NEIGHBOR loop)",
          img[SITE - BASE:SITE - BASE + 6][:2] == bytes.fromhex("4ef9")
          and STOCK_IMAGE.read_bytes()[SITE - BASE:SITE - BASE + 6] == SITE_STOCK)
    OUT.mkdir(parents=True, exist_ok=True)
    card = OUT / "card.img"
    with contextlib.redirect_stdout(io.StringIO()):     # ot_project prints a line per edit
        name = fixture(pdir, card)

    res = {tag: run(tag, im, card, name) for tag, im in (("module", image), ("stock", STOCK_IMAGE))}
    for tag, (pages, pcm, log) in res.items():
        check(f"{tag}: every page was dumped", all(p[0] is not None for p in pages))
        print(f"  {tag}: MAIN OUT per window (dBFS): "
              + ", ".join(f"{SCRIPT[i][2]} {v:.1f}" for i, v in enumerate(windows(pcm))))
        for i, p in enumerate(pages):
            print(f"    {SCRIPT[i][2]:12} T1 {' '.join(f'{w:04x}' for w in p[0])}   "
                  f"T2 {' '.join(f'{w:04x}' for w in p[1])}")
    mp, mpcm, _ = res["module"]
    sp, spcm, _ = res["stock"]
    mw, sw = windows(mpcm), windows(spcm)
    # LEVEL 0 leaves MAIN at the smoothing's floor, about 51 dB under LEVEL 127; a mute is digital silence.
    LOUD, DROP = -30.0, 40.0

    # the mixer page
    check("module: T1's cue and MAIN are 0 in every window", all(p[0][:2] == (0, 0) for p in mp))
    ok = True
    for i, p in enumerate(mp):
        t1 = sp[i][0]                       # stock's T1 record: its own (MAIN zeroed by stock's loop)
        ok &= p[1][2] == t1[2] and p[1][3] == t1[3]
    check("module: T2's XLV and split are T1's", ok)
    up = lambda p: p[1][1] >= 0x7000         # T2's MAIN at LEVEL 127 (0x7f00 settled)
    down = lambda p: p[1][1] < 0x100          # LEVEL 0 settles at 0x003f (the smoothing's floor), a mute at 0
    check("module: T2's MAIN follows T1's LEVEL and mute, not T2's",
          [up(p) for p in mp] == [True, False, True, False, True, True] and down(mp[1]) and down(mp[3]))
    check("stock: T1's MAIN is 0 (the NEIGHBOR loop) and T2's MAIN follows T2",
          all(p[0][1] == 0 for p in sp) and [up(p) for p in sp] == [True, True, False, True, False, True]
          and down(sp[2]) and down(sp[4]))

    # MAIN OUT
    names = [s[2] for s in SCRIPT]
    hear = {"module": (True, False, True, False, True, True), "stock": (True, True, False, True, False, True)}
    for tag, ws in (("module", mw), ("stock", sw)):
        for i, v in enumerate(ws):
            want = hear[tag][i]
            muted = "muted" in names[i]
            check(f"{tag}: MAIN OUT {'plays' if want else 'is silent' if muted else 'drops'} with {names[i]} "
                  f"({v:.1f} dBFS)",
                  v > LOUD if want else (v <= -200.0 if muted else v < ws[0] - DROP))
    check(f"module: the chain is as loud as stock's ({mw[0]:.1f} vs {sw[0]:.1f} dBFS): it is T2's output",
          abs(mw[0] - sw[0]) < 1.0)
    print(f"verify_neighbor_return: {'ok' if not GATE.fails else 'FAILED'} ({len(GATE.fails)} failure(s)) -- {OUT}")
    return GATE.exit_code()


if __name__ == "__main__":
    sys.exit(main())
