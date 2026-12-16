#!/usr/bin/env python3
"""Replay a user's project in the port and say which frames ran long, and what ran in them.

    make frames PROJECT=<dir> [SCRIPT=keys.script] [IMAGE=out/mainos_bus.bin] [BUILD_LOG=bus.log] [DSP=1] [AUDIO=0]
    python3 tools/emu/frames.py PROJECT [--script FILE] [--image FILE] [--build-log FILE] [--dsp] [--no-audio]
                                [--mkii] [--bank N] [--out DIR] [--window MS]

A unit report ("it lags when I switch kits") becomes one repeatable run, without a flash:

  1. stage   the project on a card. A project exported from the unit carries no samples, so every PATH= in
             project.work gets a generated WAV (stereo 16-bit 44.1 kHz noise; 2 s for a name that reads as a
             one-shot, 30 s otherwise). Their sound does not matter to the ColdFire; their length and channels do,
             because the card streams them. --no-audio stages none.
  2. play    the panel script (`--live-script` lines, `<emulated ms> key 0x28 down` ...; default: PLAY, then 10 s)
             with `--frame-profile`, then `tools/build/cf_frames.py` on the rows.
  3. split   the run into --window ms windows (default 1000) after PLAY and pick the HOT one (the frame interrupt's
             highest mean share) and the CALM one (its lowest).
  4. blame   run again with `--coverage-window` on each (a scripted run is deterministic, so the second run sees the
             same frames), attribute both with `cf_scan.py profile`, and print what the hot window adds over the calm
             one, by owner (module, cave, stock) and, for stock, by 256-byte page.

The image is what `make bus` last wrote unless --image says otherwise; out/platform must be the same build's (cf_scan).
--build-log (the output of that `make bus`) names the ROM caves; without it they count as stock.
Counts are instructions at the port's --ips (3990 a sample): the port reads lower than the unit's CFIRE.
Writes everything under --out (default out/frames/<project name>).
"""
import argparse
import json
import pathlib
import random
import re
import shutil
import statistics
import subprocess
import sys
import wave

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/emu"), str(ROOT / "tools/build")]
import cf_frames  # noqa: E402

EMU = ROOT / "out/emu/ot_emu"
ONE_SHOT = re.compile(r"one.?shot|/hits/|hihat|kick|snare|clap|\bbd\b|\bsd\b|\bhh", re.I)
DEFAULT_SCRIPT = ["1500 key 0x28 down", "1540 key 0x28 up", "11540 quit"]
FRAME_MS = 16 / 44.1


def sample_paths(project):
    """Every distinct PATH=../AUDIO/... in project.work, relative to the set folder."""
    out = []
    text = (pathlib.Path(project) / "project.work").read_text(errors="replace")
    for line in text.splitlines():
        if line.startswith("PATH=../") and len(line) > len("PATH=../"):
            p = line[len("PATH=../"):].strip()
            if p not in out:
                out.append(p)
    return out


def generate_audio(paths, into, seed=1):
    """One noise WAV per path; returns stage_card's "<src>:<card path>" pairs."""
    into.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    second = bytes(rng.getrandbits(8) & 0x3f if k % 2 else rng.getrandbits(8) for k in range(44100 * 4))
    pairs = []
    for i, p in enumerate(paths):
        f = into / f"{i:03d}.wav"
        with wave.open(str(f), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(44100)
            for _ in range(2 if ONE_SHOT.search(p) else 30):
                w.writeframes(second)
        pairs.append(f"{f}:{p}")
    return pairs


def stage(project, out, audio):
    pairs = generate_audio(sample_paths(project), out / "audio") if audio else []
    mb = 64 + 16 * ((sum((out / "audio" / f"{i:03d}.wav").stat().st_size for i in range(len(pairs))) >> 20) // 16 + 2)
    cmd = [sys.executable, str(ROOT / "tools/emu/ot_emu/stage_card.py"), str(project), "OCTABAM", "PROF",
           "--tree", str(out / "tree"), "--out", str(out / "card.img"), "--image-mb", str(mb)]
    for p in pairs:
        cmd += ["--audio", p]
    subprocess.run(cmd, check=True, cwd=ROOT, capture_output=True)
    shutil.rmtree(out / "tree", ignore_errors=True)
    return len(pairs)


def port(a, out, extra, log, env=None):
    cmd = [str(EMU), "--image", str(a.image), "--card", str(out / "card.img"), "--set", "OCTABAM", "--project", "PROF",
           "--load-ms", "90000", "--live-script", str(out / "keys.script")] + extra
    if a.dsp:
        cmd.append("--dsp")
    if a.mkii:
        cmd.append("--mkii")
    if a.bank is not None:
        cmd += ["--bank", str(a.bank)]
    with open(log, "w") as f:
        f.write(" ".join(cmd) + "\n")
        f.flush()
        r = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=ROOT, env=env)
    text = pathlib.Path(log).read_text(errors="replace")
    if r.returncode or "ILLEGAL" in text:
        sys.exit(f"frames: the port failed (exit {r.returncode}) -- {log}")
    return text


def windows(rows, budget, width, start_ms):
    """Mean frame-interrupt share per window of `width` ms from `start_ms`: [(from, to, mean%, worst%)]."""
    out, cur, lo = [], [], None
    for r in rows:
        if r["ms"] < start_ms:
            continue
        if lo is None:
            lo = r["ms"]
        if r["ms"] >= lo + width:
            if cur:
                s = [x["isr"] * 100.0 / budget for x in cur]
                out.append((lo, lo + width, statistics.fmean(s), max(s)))
            cur, lo = [], lo + width
        cur.append(r)
    return out


def owners_isr(rep):
    """{owner: instructions at mask 5 and 6} from cf_scan's attribution."""
    def at(m, k):
        return m.get(k, 0) + m.get(str(k), 0)
    return {k: at(v["by_mask"], 5) + at(v["by_mask"], 6) for k, v in rep["owners"].items()}


def stock_pages(levels):
    pages = {}
    for line in pathlib.Path(levels).read_text().splitlines():
        a, m, n = line.split()
        pc = int(a, 16)
        if m in ("5", "6") and 0x40000400 <= pc < 0x40110000 and not 0x4000aad0 <= pc < 0x4000d9b0:
            pages[pc & ~0xff] = pages.get(pc & ~0xff, 0) + int(n)
    return pages


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("project")
    ap.add_argument("--script", help="a --live-script file (default: PLAY, then 10 s)")
    ap.add_argument("--image", default=str(ROOT / "out/mainos_bus.bin"))
    ap.add_argument("--platform", default=str(ROOT / "out/platform"))
    ap.add_argument("--build-log")
    ap.add_argument("--dsp", action="store_true", help="run both DSP cores (about 5x slower; the ColdFire counts move little)")
    ap.add_argument("--no-audio", dest="audio", action="store_false")
    ap.add_argument("--mkii", action="store_true", help="answer as an MKII panel (the reporter's unit)")
    ap.add_argument("--bank", type=int)
    ap.add_argument("--window", type=float, default=1000.0, help="window width, ms (default 1000)")
    ap.add_argument("--out")
    ap.add_argument("--reuse", action="store_true", help="report from the files a previous run left in --out")
    a = ap.parse_args()
    project = pathlib.Path(a.project).resolve()
    out = pathlib.Path(a.out or ROOT / "out/frames" / re.sub(r"\W+", "_", project.name)).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if not EMU.exists():
        sys.exit("frames: no port -- make emu-cf")
    if not pathlib.Path(a.image).exists():
        sys.exit(f"frames: no image {a.image} -- make bus REMIX=...")

    if not a.reuse:
        n = stage(project, out, a.audio)
        print(f"staged {project.name}: {n} generated sample(s)")
    script = pathlib.Path(a.script).read_text().splitlines() if a.script else DEFAULT_SCRIPT
    (out / "keys.script").write_text("\n".join(script) + "\n")
    play_ms = next((float(l.split()[0]) for l in script if re.search(r"\bkey 0x28 down\b", l)), 0.0)

    if not a.reuse:
        port(a, out, ["--frame-profile", str(out / "frames.txt")], out / "run.log")
    ips, rows = cf_frames.load(out / "frames.txt")
    budget = ips * cf_frames.FRAME_SAMPLES
    # The script's clock is frames from the transport's start after the load, which is where the frame interrupts
    # (and so the rows) begin: script ms = (row frame - first row frame + 1) x 16 / 44.1 (before any `wait` shifts it).
    f0 = rows[0]["frame"] - 1 if rows else 0
    script_ms = lambda r: (r["frame"] - f0) * FRAME_MS           # noqa: E731
    t_play = next((r["ms"] for r in rows if script_ms(r) >= play_ms), rows[-1]["ms"] if rows else 0.0)
    print(f"\nrows from {rows[0]['ms']:.0f} ms emulated (script 0); PLAY at {t_play:.0f} ms")
    cf_frames.report(ips, [r for r in rows if r["ms"] >= t_play], top=8)
    w = windows(rows, budget, a.window, t_play)
    if len(w) < 2:
        print("\nfrom PLAY on the run is shorter than two windows: no hot/calm comparison")
        return
    hot, calm = max(w, key=lambda x: x[2]), min(w, key=lambda x: x[2])
    t0 = rows[0]["ms"] - FRAME_MS
    for tag, x in (("hot ", hot), ("calm", calm)):
        print(f"{tag} window {x[0]:.0f}..{x[1]:.0f} ms (script {x[0] - t0:.0f}..{x[1] - t0:.0f}): "
              f"frame interrupt mean {x[2]:.1f}%, worst {x[3]:.1f}%")

    import os
    import cf_scan
    reps = {}
    for tag, (lo, hi, _m, _x) in (("hot", hot), ("calm", calm)):
        env = dict(os.environ, OT_PROFILE_LEVELS=str(out / f"levels_{tag}.txt"))
        if not a.reuse:
            port(a, out, ["--coverage", str(out / f"cov_{tag}.txt"), "--coverage-window", f"{lo:.3f}:{hi:.3f}"],
                 out / f"run_{tag}.log", env)
        lines = (out / f"levels_{tag}.txt").read_text().splitlines()
        platform = pathlib.Path(a.platform)
        reps[tag] = cf_scan.attribute(lines, cf_scan.unit_ranges(platform, a.build_log),
                                      cf_scan.text_symbols(platform / "runtime/runtime.elf"), 5)
        (out / f"profile_{tag}.json").write_text(json.dumps(reps[tag], indent=1))
    per = a.window / FRAME_MS * budget / 100.0          # instructions that make one point of a frame, over a window
    h, c = owners_isr(reps["hot"]), owners_isr(reps["calm"])
    delta = sorted(((h.get(k, 0) - c.get(k, 0), k) for k in set(h) | set(c)), reverse=True)
    print(f"\nwhat the hot window adds over the calm one (points of a frame, frame interrupt and above):")
    print(f"  {'owner':28} {'hot':>7} {'calm':>7} {'added':>7}   hottest routines in the hot window")
    for d, k in delta:
        if abs(d) / per < 0.1:
            continue
        hottest = ", ".join(s for s, _n in reps["hot"]["owners"].get(k, {}).get("hottest", [])[:3])
        print(f"  {k:28} {h.get(k, 0) / per:7.2f} {c.get(k, 0) / per:7.2f} {d / per:+7.2f}   {hottest}")
    hp, cp = stock_pages(out / "levels_hot.txt"), stock_pages(out / "levels_calm.txt")
    pg = sorted(((hp.get(k, 0) - cp.get(k, 0), k) for k in set(hp) | set(cp)), reverse=True)[:6]
    if pg and pg[0][0] / per >= 0.1:
        print("\n  stock, by 256-byte page (look them up: sym.py, docs/firmware/):")
        for d, k in pg:
            if d / per >= 0.1:
                print(f"    {k:#010x}  {d / per:+6.2f}")
    print(f"\nfiles: {out}")


if __name__ == "__main__":
    main()
