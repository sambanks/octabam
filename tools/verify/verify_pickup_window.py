#!/usr/bin/env python3
"""verify_pickup_window -- Standalone emulator gate for PICKUP WINDOW (DIV + SHFT).

Verifies all PICKUP WINDOW behaviors on Pickup track T1 under ot_emu (one boot
forked across all scenarios via --scenario):
  1. full         Default DIV=1 (1/1) plays full recorded loop [0, END).
  2. div_qtr      DIV=8 (1/4), SHFT=0 narrows playback window to [0, END/4).
  3. div_eig_shft DIV=12 (1/8), SHFT=64 shifts window to [((END-len)*64)//127, +len).
  4. restore_full Returning to DIV=1 (1/1) cleanly restores full [0, END) playback.
  5. odub_bypass  Entering Overdub (REC1) while DIV=12, SHFT=64 bypasses windowing
                  and restores full [0, END) so overdub writes stay aligned.
  6. func_snap    Holding FUNC while turning Encoder C snaps cleanly across even
                  power-of-2 divisions (1/1 [1] -> 1/2 [5] -> 1/4 [8]).

Usage:
    .venv/bin/python3 tools/verify/verify_pickup_window.py [REMIX] [--keep]
"""
import argparse
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools")); import toolpath  # noqa: E402,F401
sys.path.insert(0, str(ROOT / "tools/hw"))
import ot_project as op  # noqa: E402
from remix import registry  # noqa: E402

EMU = ROOT / "out/emu/ot_emu"
PY = ROOT / ".venv/bin/python3"
OUT = ROOT / "out/verify_pickup_window"

VOICE_BASE = 0x800049D8
SLOT_BASE = 0x100B14F0
SLOT_STRIDE = 1096
SMOOTH_T1_DIV = 0x80000A54    # T1 SRC param 2 (DIV) smooth lane high byte
SMOOTH_T1_SHFT = 0x80000A56   # T1 SRC param 3 (SHFT) smooth lane high byte

SRC_KEY = 0x22                # Playback / SRC page
REC_AB = 0x2B                 # REC1 (Record / Overdub)
REC_CD = 0x2C                 # REC2 (Play / Stop)
FUNC_KEY = 0x2D               # FUNC


def key(ms, code, hold=60):
    return [f"{ms} key {code:#x} down", f"{ms + hold} key {code:#x} up"]


def make_pickup_project(image, proj_dir):
    fresh_root = OUT / "_fresh"
    fresh_proj = fresh_root / "image" / "PROJECT 000000"
    if not (fresh_proj / "bank01.work").is_file():
        shutil.rmtree(fresh_root, ignore_errors=True)
        r = subprocess.run(
            [str(PY), str(ROOT / "tools/hw/ot_fresh.py"), "--image", str(image),
             "--out", str(fresh_root)],
            cwd=ROOT, capture_output=True, text=True,
        )
        if r.returncode or not (fresh_proj / "bank01.work").is_file():
            sys.exit(f"verify_pickup_window: ot_fresh failed:\n{r.stdout[-800:]}{r.stderr[-800:]}")
    shutil.rmtree(proj_dir, ignore_errors=True)
    shutil.copytree(fresh_proj, proj_dir)

    for bname in ("bank01.work", "bank01.strd"):
        bp = proj_dir / bname
        if not bp.is_file():
            continue
        data = bytearray(bp.read_bytes())
        for p in range(op.NPARTS_ALL):
            part = op.PART_BASE + p * op.PART_STRIDE
            data[part + op.MTYPE_OFF + 0] = 4  # T1 = PICKUP
            data[part + 0x2D3 + 0 * 5 + op.SLOT_KIND["pickup"]] = 0x80  # R1
            rec = part + op.REC_SETUP_OFF
            data[rec + op.REC_FIELDS.index("INAB")] = 1     # A B
            data[rec + op.REC_FIELDS.index("INCD")] = 0
            data[rec + op.REC_FIELDS.index("RLEN")] = 64    # MAX
            data[rec + op.REC_FIELDS.index("TRIG")] = 1     # ONE2
            data[rec + op.REC_FIELDS.index("SRC3")] = 0
            data[rec + op.REC_FIELDS.index("LOOP")] = 1     # ON
            data[rec + op.REC_FIELDS.index("FIN")] = 0
            data[rec + op.REC_FIELDS.index("FOUT")] = 0
            data[rec + op.REC_FIELDS.index("QREC")] = 0
            data[rec + op.REC_FIELDS.index("QPL")] = 0
        data[-2:] = (sum(data[0x10:-2]) & 0xFFFF).to_bytes(2, "big")
        bp.write_bytes(data)

    for pname in ("project.work", "project.strd"):
        pp = proj_dir / pname
        if not pp.is_file():
            continue
        txt = pp.read_text(errors="replace")
        for k, v in [("MIDI_CLOCK_RECEIVE", "0"), ("DYNAMIC_RECORDERS", "1"), ("TEMPOx24", "2880")]:
            if f"{k}=" in txt:
                txt = re.sub(rf"^{k}=.*$", f"{k}={v}", txt, flags=re.M)
            else:
                txt += f"\r\n{k}={v}\r\n"
        pp.write_text(txt)


def stage_card(proj_dir):
    card = OUT / "card_pw.img"
    r = subprocess.run(
        [str(PY), str(ROOT / "tools/emu/ot_emu/stage_card.py"), str(proj_dir),
         "OCTABAM", "PW", "--tree", str(OUT / "tree_pw"), "--out", str(card)],
        cwd=ROOT, capture_output=True, text=True,
    )
    if r.returncode:
        sys.exit(f"verify_pickup_window: stage_card failed:\n{r.stdout[-800:]}{r.stderr[-800:]}")
    return card


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("remix", nargs="?", default=os.environ.get("REMIX", "test/pickup-window"))
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()

    remix = registry.remix(a.remix)
    if "PICKUP WINDOW" not in remix.modules:
        print(f"  [ -- ] verify_pickup_window: {a.remix} carries no PICKUP WINDOW")
        return 0
    if not EMU.is_file():
        print("  [SKIP] verify_pickup_window: no port binary (make emu-cf)")
        return 0

    OUT.mkdir(parents=True, exist_ok=True)
    if not a.keep:
        env = dict(os.environ, REMIX=a.remix, XBUS="1", SPEC="1")
        env.setdefault("BUILD", "0")
        r = subprocess.run([sys.executable, str(ROOT / "tools/build/build_bus.py")],
                           env=env, capture_output=True, text=True, cwd=ROOT)
        if r.returncode:
            sys.exit(f"verify_pickup_window: build failed:\n{(r.stdout + r.stderr)[-1500:]}")

    image = OUT / "mainos.bin"
    shutil.copy2(ROOT / "out/mainos_bus.bin", image)
    proj_dir = OUT / "PW_PROJ"
    make_pickup_project(image, proj_dir)
    card = stage_card(proj_dir)

    r1_slot = SLOT_BASE + 128 * SLOT_STRIDE
    dumps = {
        "end": (r1_slot + 0x130, 4),
        "v0": (VOICE_BASE, 168),
        "div": (SMOOTH_T1_DIV, 1),
    }

    lines_base = key(400, REC_AB) + key(1770, REC_CD)
    lines_qtr = lines_base + [f"1950 poke {SMOOTH_T1_DIV:#x}=0x08;{SMOOTH_T1_SHFT:#x}=0x00"]
    lines_eig = lines_base + [f"1950 poke {SMOOTH_T1_DIV:#x}=0x0c;{SMOOTH_T1_SHFT:#x}=0x40"]
    lines_rst = lines_eig + [f"2250 poke {SMOOTH_T1_DIV:#x}=0x01"]
    lines_odub = lines_eig + key(2250, REC_AB)  # enter Overdub while DIV=1/8, SHFT=64
    lines_snap = (
        key(300, SRC_KEY)
        + [
            f"500 key {FUNC_KEY:#x} down",
            "560 enc 2 1",       # 1/1 (1) -> 1/2 (5)
            "640 enc 2 1",       # 1/2 (5) -> 1/4 (8)
            f"720 key {FUNC_KEY:#x} up",
        ]
    )

    specs = [
        ("full",         lines_base, 2100),
        ("div_qtr",      lines_qtr,  2400),
        ("div_eig_shft", lines_eig,  2450),
        ("restore_full", lines_rst,  2550),
        ("odub_bypass",  lines_odub, 2550),
        ("func_snap",    lines_snap, 1000),
    ]

    cmd = [
        str(EMU), "--image", str(image), "--card", str(card), "--set", "OCTABAM", "--project", "PW",
        "--load-ms", "90000", "--mkii", "--dsp", "--internal-clock",
        "--main-level", "64",
        "--audio-in", "tones", "--audio-in-from-boot",
        "--scenario-jobs", "4",
    ]
    meta = {}
    for tag, lines, qms in specs:
        script = OUT / f"{tag}.script"
        script.write_text("\n".join(lines + [f"{qms} quit"]) + "\n")
        files = {k: OUT / f"{tag}_{k}.bin" for k in dumps}
        for p in files.values():
            p.unlink(missing_ok=True)
        log_path = OUT / f"{tag}.txt"
        rel = lambda p: str(p.relative_to(ROOT))
        mem_arg = ";".join(f"{addr:#x},{n}={rel(files[k])}" for k, (addr, n) in dumps.items())
        cmd += ["--scenario", f"{rel(log_path)} --live-script {rel(script)} --mem-dump {mem_arg}"]
        meta[tag] = (files, log_path)

    t0 = time.monotonic()
    parent_log = OUT / "batch.txt"
    with open(parent_log, "w") as lf:
        rc = subprocess.run(cmd, cwd=ROOT, stdout=lf, stderr=subprocess.STDOUT).returncode
    print(f"  [emu ] pickup-window ({len(specs)} scenarios): {time.monotonic() - t0:.1f}s wall (rc={rc})", flush=True)
    if rc:
        sys.exit(f"verify_pickup_window: ot_emu failed (rc={rc}) -- see {parent_log}")

    res = {}
    for tag, (files, log_path) in meta.items():
        if not all(p.is_file() for p in files.values()):
            sys.exit(f"verify_pickup_window: {tag} missing dumps -- see {log_path}")
        res[tag] = {k: p.read_bytes() for k, p in files.items()}

    fails = []
    end = struct.unpack(">I", res["full"]["end"])[0]
    v_full = struct.unpack(">6i", res["full"]["v0"][48:72])
    print(f"  [win ] full         : start={v_full[0]:6d} end={v_full[1]:6d} ph={v_full[5]:6d} (END={end})")
    if not (55000 <= end <= 66000):
        fails.append(f"unexpected END={end}")
    if not (v_full[0] == 0 and v_full[1] == end):
        fails.append(f"full loop mismatch: {v_full[:2]} vs (0, {end})")

    v_qtr = struct.unpack(">6i", res["div_qtr"]["v0"][48:72])
    exp_qtr = end // 4
    print(f"  [win ] DIV=1/4      : start={v_qtr[0]:6d} end={v_qtr[1]:6d} ph={v_qtr[5]:6d} (expect len={exp_qtr})")
    if not (v_qtr[0] == 0 and abs((v_qtr[1] - v_qtr[0]) - exp_qtr) <= 1 and v_qtr[0] <= v_qtr[5] < v_qtr[1]):
        fails.append(f"DIV=1/4 mismatch: {v_qtr} (expected len {exp_qtr})")

    v_eig = struct.unpack(">6i", res["div_eig_shft"]["v0"][48:72])
    exp_eig_len = end // 8
    exp_eig_start = ((end - exp_eig_len) * 64) // 127
    print(f"  [win ] 1/8+SHFT=64  : start={v_eig[0]:6d} end={v_eig[1]:6d} ph={v_eig[5]:6d} (expect start={exp_eig_start}, len={exp_eig_len})")
    if not (abs(v_eig[0] - exp_eig_start) <= 2 and abs((v_eig[1] - v_eig[0]) - exp_eig_len) <= 1 and v_eig[0] <= v_eig[5] < v_eig[1]):
        fails.append(f"DIV=1/8+SHFT=64 mismatch: {v_eig} (expected start {exp_eig_start}, len {exp_eig_len})")

    v_rst = struct.unpack(">6i", res["restore_full"]["v0"][48:72])
    print(f"  [win ] restore 1/1  : start={v_rst[0]:6d} end={v_rst[1]:6d} ph={v_rst[5]:6d} (expect 0..{end})")
    if not (v_rst[0] == 0 and v_rst[1] == end):
        fails.append(f"DIV=1 restore mismatch: {v_rst[:2]} vs (0, {end})")

    v_odub = struct.unpack(">6i", res["odub_bypass"]["v0"][48:72])
    odub_flag = res["odub_bypass"]["v0"][2]
    print(f"  [win ] overdub byp  : start={v_odub[0]:6d} end={v_odub[1]:6d} voice+2={odub_flag:#x} (expect 0..{end})")
    if odub_flag == 0 or not (v_odub[0] == 0 and v_odub[1] == end):
        fails.append(f"overdub bypass mismatch: voice+2={odub_flag:#x}, bounds={v_odub[:2]} vs (0, {end})")

    snap_div = res["func_snap"]["div"][0]
    print(f"  [snap] [FUNC]+DIVx2 : DIV={snap_div} (expect 8 = 1/4)")
    if snap_div != 8:
        fails.append(f"[FUNC]+DIV even snap mismatch: got DIV={snap_div}, expected 8 (1/4)")

    if fails:
        for f in fails:
            print(f"  [FAIL] {f}")
        return 1
    print("  [PASS] verify_pickup_window: 1/1, DIV=1/4, DIV=1/8+SHFT=64, 1/1 restore, overdub bypass, [FUNC]+DIV snap")
    return 0


if __name__ == "__main__":
    sys.exit(main())
