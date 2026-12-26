#!/usr/bin/env python3
"""Verify OCTA303 SEAM and SAWWW chained at the DSP per-track source seam.

Checks:
  1. Standalone bit-identity: `sawww`, `octa303-seam`, `analog-bassdrum` and
     `octabam-bus` build byte-identical images and identical build reports
     against `<base>:tools/build/build_bus.py` (default `origin/main`), and
     `modules/sawww/ssaw.asm` + `modules/octa303-seam/o3h.asm` have zero diff.
  2. Stock DSP form precedent: `verify_dsp_forms.py octa303-sawww` passes with
     0 refused forms, and `gen_ssaw.py --check` passes.
  3. DSP source-seam cycle pricer: `cycle_count.py --verify --seam` and
     `REMIX=octa303-sawww cycle_count.py --json` price all 7 modes across
     `SAWWW`, `OCTA303 SEAM` and `ANALOG BD` and prove zero-word markers.
  4. Full ColdFire + dual-DSP56367 (`ot_emu`) coexistence on Core B:
     - Track 1: OCTA303 (hybrid seam, F#2 = 92.5 Hz, panned hard LEFT)
     - Track 2: SAWWW (C4 major 3-note chord = 261.6 / 329.6 / 392.0 Hz, panned hard RIGHT)
     - Track 3: plain FLEX sample (`SLOT=001`, 1575.0 Hz pure sine, panned CENTER)
     All three tracks play simultaneously on Core B (`Payload B`), rendering
     their expected spectral peaks onto `MAIN L` and `MAIN R` while `--dsp-peek`
     confirms `T1` updates `X:$7c00..$7c3f` only and `T2` updates
     `X:$7b40..$7b7f` only with zero cross-range state corruption.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import wave

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/hw"), str(ROOT / "tools/harness")]
import toolpath  # noqa: E402,F401
import ot_project as otp  # noqa: E402
from ab_fixture import prepare  # noqa: E402

OUT = pathlib.Path(os.environ.get("SEAM_VERIFY_OUT", ROOT / "out/dsp_source_seam")).resolve()
GIT = shutil.which("git") or "/Library/Developer/CommandLineTools/usr/bin/git"

SAMPLE_REL = "AUDIO/SEAM_FLEX.wav"
SAMPLE_FRAMES = 44100
FLEX_FREQ_HZ = 1575.0       # 44100 / 28 = exact 28-sample integer period
O3_TUNE = 58                # F#2 = 92.4986 Hz (raw 64 = C3 = 130.8128 Hz)
SW_TUNE = 76                # C4 = 261.6256 Hz; CHRD 3 (MAJ) -> C4, E4, G4
C3_HZ = 130.8127826502993

FAILS: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    tag = "PASS" if ok else "FAIL"
    print(f"  [{tag}] {label}" + (f"  ({detail})" if detail else ""), flush=True)
    if not ok:
        FAILS.append(label)


def _tool_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ)
    path_parts = ["/opt/homebrew/bin", "/Library/Developer/CommandLineTools/usr/bin"]
    env["PATH"] = ":".join(path_parts + [env.get("PATH", "")])
    if extra:
        env.update(extra)
    return env


def _build_with_current(remix: str) -> tuple[str, str]:
    env = _tool_env({"REMIX": remix, "XBUS": "1", "SPEC": "1"})
    r = subprocess.run(
        [sys.executable, str(ROOT / "tools/build/build_bus.py")],
        cwd=ROOT, env=env, capture_output=True, text=True,
    )
    if r.returncode != 0:
        raise RuntimeError(f"current build_bus failed for {remix}:\n{r.stderr or r.stdout[-1200:]}")
    img_sha = hashlib.sha256((ROOT / "out/mainos_bus.bin").read_bytes()).hexdigest()
    rep_sha = hashlib.sha256(r.stdout.encode()).hexdigest()
    return img_sha, rep_sha


def _build_with_base(base_ref: str, remix: str) -> tuple[str, str]:
    base_code = subprocess.check_output(
        [GIT, "show", f"{base_ref}:tools/build/build_bus.py"],
        cwd=ROOT, text=True,
    )
    runner = (
        "import pathlib, sys\n"
        f"p = pathlib.Path({str(ROOT / 'tools/build/build_bus.py')!r})\n"
        "src = sys.stdin.read()\n"
        "g = {'__name__': '__main__', '__file__': str(p)}\n"
        "exec(compile(src, str(p), 'exec'), g)\n"
    )
    env = _tool_env({"REMIX": remix, "XBUS": "1", "SPEC": "1"})
    r = subprocess.run(
        [sys.executable, "-c", runner],
        input=base_code, cwd=ROOT, env=env, capture_output=True, text=True,
    )
    if r.returncode != 0:
        raise RuntimeError(f"{base_ref} build_bus failed for {remix}:\n{r.stderr or r.stdout[-1200:]}")
    img_sha = hashlib.sha256((ROOT / "out/mainos_bus.bin").read_bytes()).hexdigest()
    rep_sha = hashlib.sha256(r.stdout.encode()).hexdigest()
    return img_sha, rep_sha


def check_bit_identity(base_ref: str) -> None:
    print("1. Standalone bit-identity against", base_ref)
    diff = subprocess.run(
        [GIT, "diff", base_ref, "--",
         "modules/sawww/ssaw.asm",
         "modules/octa303-seam/o3h.asm",
         "modules/octa303-seam/manifest.py"],
        cwd=ROOT, capture_output=True, text=True,
    )
    check("standalone ssaw.asm and o3h.asm untouched vs base",
          diff.returncode == 0 and diff.stdout == "")

    gen = subprocess.run(
        [sys.executable, str(ROOT / "tools/supersaw/gen_ssaw.py"), "--check"],
        cwd=ROOT, env=_tool_env(), capture_output=True, text=True,
    )
    check("gen_ssaw.py --check current", gen.returncode == 0, gen.stdout.strip())

    for remix in ("sawww", "octa303-seam", "analog-bassdrum", "octabam-bus"):
        base_img, base_rep = _build_with_base(base_ref, remix)
        cur_img, cur_rep = _build_with_current(remix)
        check(
            f"REMIX={remix} image + report bit-identical to {base_ref}",
            (cur_img, cur_rep) == (base_img, base_rep),
            f"img={cur_img[:12]} report={cur_rep[:12]}",
        )


def check_forms_and_cycles() -> pathlib.Path:
    print("2. Combined octa303-sawww build, DSP forms and source-seam cycle pricer")
    OUT.mkdir(parents=True, exist_ok=True)
    env = _tool_env({"REMIX": "octa303-sawww", "XBUS": "1", "SPEC": "1"})
    b = subprocess.run(
        [sys.executable, str(ROOT / "tools/build/build_bus.py")],
        cwd=ROOT, env=env, capture_output=True, text=True,
    )
    check("REMIX=octa303-sawww builds cleanly", b.returncode == 0)
    if b.returncode != 0:
        print(b.stderr or b.stdout[-1500:])
        sys.exit(1)
    check(
        "combined curve bank is 3226 words (2755 + 471 <= 4096)",
        "X:0x04840..0x054da (3226 words)" in b.stdout,
    )
    check(
        "source seam chained on both payloads A (P:0x39c) and B (P:0x1a2)",
        "HOOK          P:0x0039c    OCTA303 SEAM oh01s" in b.stdout
        and "HOOK          P:0x0039c -> SAWWW sw01s" in b.stdout
        and "HOOK          P:0x001a2    OCTA303 SEAM oh01s" in b.stdout
        and "HOOK          P:0x001a2 -> SAWWW sw01s" in b.stdout,
    )
    built_image = OUT / "octa303_sawww.bin"
    shutil.copy2(ROOT / "out/mainos_bus.bin", built_image)

    vf = subprocess.run(
        [sys.executable, str(ROOT / "tools/verify/verify_dsp_forms.py"), "octa303-sawww"],
        cwd=ROOT, env=_tool_env(), capture_output=True, text=True,
    )
    check(
        "verify_dsp_forms.py octa303-sawww passes with 0 refused forms",
        vf.returncode == 0 and "0 refused" in vf.stdout,
    )

    cv = subprocess.run(
        [sys.executable, str(ROOT / "tools/build/cycle_count.py"), "--verify", "--seam"],
        cwd=ROOT, env=_tool_env({"REMIX": "octa303-sawww"}), capture_output=True, text=True,
    )
    check("cycle_count.py --verify --seam passes", cv.returncode == 0)

    cj = subprocess.run(
        [sys.executable, str(ROOT / "tools/build/cycle_count.py"), "--json"],
        cwd=ROOT, env=_tool_env({"REMIX": "octa303-sawww"}), capture_output=True, text=True,
    )
    data = json.loads(cj.stdout) if cj.returncode == 0 else {}
    seam = data.get("source_seam", {})
    check(
        "cycle_count.py --json prices SAWWW (ssaw_chain, 337w) and OCTA303 SEAM (o3h, 1004w)",
        cj.returncode == 0
        and seam.get("SAWWW", {}).get("p_words") == 337
        and seam.get("OCTA303 SEAM", {}).get("p_words") == 1004
        and set(seam.get("SAWWW", {}).get("modes", {})) == {"1-note", "3-note chord"}
        and set(seam.get("OCTA303 SEAM", {}).get("modes", {})) == {"sleep", "plain", "all-4 dEVILish"},
    )
    return built_image


def _find_project_template(image: pathlib.Path) -> pathlib.Path:
    env_proj = os.environ.get("OT_PROJECT")
    if env_proj and pathlib.Path(env_proj).is_dir():
        return pathlib.Path(env_proj)
    dot = pathlib.Path.home() / ".octabam_project"
    if dot.exists():
        p = pathlib.Path(dot.read_text().strip())
        if p.is_dir():
            return p
    common = subprocess.check_output(
        [GIT, "rev-parse", "--git-common-dir"], cwd=ROOT, text=True
    ).strip()
    cache_root = (ROOT / common).resolve() / "octabam-fresh-cache"
    if cache_root.is_dir():
        for entry in sorted(cache_root.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            if (entry / "_done").exists() and (entry / "NOPROJ" / "project.work").exists():
                return entry / "NOPROJ"
    fresh_out = OUT / "fresh"
    subprocess.run(
        [sys.executable, str(ROOT / "tools/hw/ot_fresh.py"),
         "--image", str(image), "--out", str(fresh_out), "--name", "seam"],
        cwd=ROOT, env=_tool_env(), check=True,
    )
    return fresh_out / "seam" / "NOPROJ"


def _write_flex_sine(path: pathlib.Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    amp = 14000
    buf = bytearray()
    for n in range(SAMPLE_FRAMES):
        s = int(round(amp * math.sin(2.0 * math.pi * FLEX_FREQ_HZ * n / 44100.0)))
        buf += struct.pack("<hh", s, s)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(buf)


def _attach_flex_slot1(dest: pathlib.Path) -> None:
    block = (
        "[SAMPLE]\r\nTYPE=FLEX\r\nSLOT=001\r\nPATH=../" + SAMPLE_REL
        + "\r\nTRIM_BARSx100=100\r\nLOOP_BARSx100=100\r\nBPMx24=2880"
        + "\r\nTSMODE=0\r\nLOOPMODE=1\r\nGAIN=48"
        + "\r\nTRIGQUANTIZATION=-1\r\n[/SAMPLE]\r\n\r\n"
    ).encode()
    for name in ("project.work", "project.strd"):
        p = dest / name
        if not p.exists():
            continue
        raw = p.read_bytes()
        raw = re.sub(
            rb"\[SAMPLE\]\r?\nTYPE=FLEX\r?\nSLOT=001\r?\n.*?\[/SAMPLE\]\r?\n\r?\n",
            b"", raw, flags=re.S,
        )
        at = raw.find(b"[SAMPLE]")
        if at < 0:
            raise RuntimeError(f"{p}: missing [SAMPLE] section")
        p.write_bytes(raw[:at] + block + raw[at:])
    for name in ("markers.work", "markers.strd"):
        p = dest / name
        if not p.exists():
            continue
        data = bytearray(p.read_bytes())
        offset = 0x16
        data[offset:offset + 784] = struct.pack(">III", 0, SAMPLE_FRAMES, 0) + bytes(772)
        data[-2:] = (sum(data[0x10:-2]) & 0xFFFF).to_bytes(2, "big")
        p.write_bytes(data)


def _band_mag(sig: np.ndarray, sr: int, target_hz: float, tol_hz: float = 5.0) -> float:
    x = sig - np.mean(sig)
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)))) / max(len(x), 1)
    freqs = np.fft.rfftfreq(len(x), 1.0 / sr)
    mask = np.abs(freqs - target_hz) <= tol_hz
    return float(np.max(spec[mask])) if np.any(mask) else 0.0


def _parse_dsp_peek(log_text: str) -> dict[int, list[int]]:
    """Parse `core 1 X:0x07b00: ...` hex lines emitted by ot_emu --dsp-peek."""
    mem: dict[int, int] = {}
    line_re = re.compile(r"^\s*core\s+1\s+X:0x([0-9a-fA-F]+):\s+([0-9a-fA-F ]+)\s*$")
    for line in log_text.splitlines():
        m = line_re.match(line)
        if not m:
            continue
        base = int(m.group(1), 16)
        for idx, tok in enumerate(m.group(2).split()):
            mem[base + idx] = int(tok, 16)
    return {
        0x7B00: [mem.get(0x7B00 + i, 0) for i in range(256)],
        0x7C00: [mem.get(0x7C00 + i, 0) for i in range(256)],
    }


def check_emu_three_tracks(image: pathlib.Path) -> None:
    print("3. Full ot_emu ColdFire + dual-DSP56367 3-track Core B render & X-RAM isolation")
    emu = pathlib.Path(os.environ.get("SWW_EMU", ROOT / "out/emu/ot_emu"))
    if not emu.exists():
        check("ot_emu binary present", False, f"missing {emu}")
        return

    template = _find_project_template(image)
    work = OUT / "emu_coexist"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    fixture = prepare(template, work / "project")
    wav_sample = work / "SEAM_FLEX.wav"
    _write_flex_sine(wav_sample)
    _attach_flex_slot1(fixture)

    mask = (0x1111).to_bytes(8, "big")  # steps 1, 5, 9, 13
    for bank_path in sorted(fixture.glob("bank*.work")):
        def mutate(data: bytearray) -> None:
            for pi in range(8):
                base_no9 = otp.PART_BASE + pi * otp.PART_STRIDE
                base = base_no9 + 9
                for trk in (0, 1, 2):
                    data[base + 0x12 + 2 * trk] = 108  # track LEVEL: headroom for 3 tracks

                # Track 1 (Core B slot 0): OCTA303 hybrid seam, F#2 (92.5 Hz), hard LEFT
                data[base + 0x22 + 0] = 1
                data[base + 60 + 30 * 0:base + 63 + 30 * 0] = b"TB\x01"
                data[base + 0x30 + 30 * 0:base + 0x36 + 30 * 0] = bytes((O3_TUNE, 96, 32, 32, 100, 0))
                data[base + 0x1E0 + 30 * 0:base + 0x1E6 + 30 * 0] = bytes((0, 0, 64, 0, 32, 64))
                data[base + 0x120 + 24 * 0:base + 0x126 + 24 * 0] = bytes((0, 127, 127, 64, 0, 127))

                # Track 2 (Core B slot 1): SAWWW C4 major 3-note chord, hard RIGHT
                data[base + 0x22 + 1] = 1
                data[base + 60 + 30 * 1:base + 63 + 30 * 1] = b"SW\x01"
                data[base + 0x30 + 30 * 1:base + 0x36 + 30 * 1] = bytes((SW_TUNE, 0, 0, 3, 40, 0))
                data[base + 0x1E0 + 30 * 1:base + 0x1E6 + 30 * 1] = bytes((0, 2, 0, 64, 64, 0))
                data[base + 0x120 + 24 * 1:base + 0x126 + 24 * 1] = bytes((0, 127, 127, 64, 127, 127))

                # Track 3 (Core B slot 2): plain FLEX sample SLOT=001 (1575 Hz sine), CENTER
                data[base + 0x22 + 2] = 1
                data[base + 60 + 30 * 2:base + 63 + 30 * 2] = b"\0\0\0"
                data[base_no9 + 0x2D3 + 5 * 2 + 1] = 0  # SLOT=001
                data[base + 0x30 + 30 * 2:base + 0x36 + 30 * 2] = bytes((64, 0, 127, 127, 0, 64))
                data[base + 0x1E0 + 30 * 2:base + 0x1E6 + 30 * 2] = bytes((1, 0, 0, 64, 0, 0))
                data[base + 0x120 + 24 * 2:base + 0x126 + 24 * 2] = bytes((0, 127, 127, 64, 64, 127))

            for pat in range(16):
                for trk in (0, 1, 2):
                    at = otp.trac_off(pat, trk)
                    data[at:at + 8] = mask

        otp._bank_write(fixture, int(bank_path.stem[4:]), mutate, guard=False)
    otp.write_stored(fixture)

    card = work / "card.img"
    subprocess.run(
        [sys.executable, str(ROOT / "tools/emu/ot_emu/stage_card.py"),
         str(fixture), "OCTABAM", "RIG",
         "--tree", str(work / "tree"),
         "--audio", f"{wav_sample}:{SAMPLE_REL}",
         "--out", str(card)],
        cwd=ROOT, env=_tool_env(), check=True, stdout=subprocess.DEVNULL,
    )

    audio_prefix = work / "audio"
    cmd = [
        str(emu),
        "--image", str(image),
        "--card", str(card),
        "--set", "OCTABAM",
        "--project", "RIG",
        "--load-ms", "20000",
        "--sequencer",
        "--internal-clock",
        "--bank", "0",
        "--frames", "2400",
        "--dsp",
        "--main-level", "64",
        "--audio-out", str(audio_prefix),
        "--dsp-peek", "1:X:7b00,256;1:X:7c00,256",
    ]
    log_path = work / "port.log"
    with log_path.open("w") as logf:
        logf.write(" ".join(cmd) + "\n")
        logf.flush()
        r = subprocess.run(cmd, cwd=ROOT, env=_tool_env(), stdout=logf, stderr=subprocess.STDOUT, timeout=900)
    log_text = log_path.read_text()
    check("ot_emu exited 0 with zero ILLEGAL faults",
          r.returncode == 0 and "ILLEGAL" not in log_text, f"rc={r.returncode}")

    wav_path = work / "audio_core0.wav"
    check("audio_core0.wav written", wav_path.exists())
    if not wav_path.exists():
        return

    with wave.open(str(wav_path), "rb") as w:
        sr, ch, width, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        raw = np.frombuffer(w.readframes(n), dtype=np.uint8).reshape(-1, ch, width).astype(np.int32)
    v = raw[:, :, 0] | (raw[:, :, 1] << 8) | (raw[:, :, 2] << 16)
    v = np.where(v & 0x800000, v - (1 << 24), v) / float(1 << 23)
    main_l = v[:, 2]
    main_r = v[:, 3]
    act = np.nonzero((np.abs(main_l) > 1e-4) | (np.abs(main_r) > 1e-4))[0]
    check("MAIN L/R active audio rendered (> 0.5 s)", len(act) > int(0.5 * sr), f"active={len(act)} frames")
    if len(act) <= int(0.5 * sr):
        return

    seg_l = main_l[act[0]:]
    seg_r = main_r[act[0]:]

    o3_hz = C3_HZ * (2.0 ** ((O3_TUNE - 64) / 12.0))
    sw_freqs = [C3_HZ * (2.0 ** ((SW_TUNE - 64 + semi) / 12.0)) for semi in (0, 4, 7)]

    o3_l = _band_mag(seg_l, sr, o3_hz)
    o3_r = _band_mag(seg_r, sr, o3_hz)
    check(
        f"T1 OCTA303 SEAM F#2 ({o3_hz:.1f} Hz) sounds on MAIN L (panned left)",
        o3_l > 2e-3 and o3_l > 8.0 * max(o3_r, 1e-9),
        f"L={o3_l:.5f} R={o3_r:.5f}",
    )

    for semi_name, f_hz in zip(("C4", "E4", "G4"), sw_freqs):
        m_l = _band_mag(seg_l, sr, f_hz)
        m_r = _band_mag(seg_r, sr, f_hz)
        check(
            f"T2 SAWWW chord tone {semi_name} ({f_hz:.1f} Hz) sounds on MAIN R (panned right)",
            m_r > 6e-4 and m_r > 10.0 * max(m_l, 1e-9),
            f"L={m_l:.5f} R={m_r:.5f}",
        )

    fl_l = _band_mag(seg_l, sr, FLEX_FREQ_HZ)
    fl_r = _band_mag(seg_r, sr, FLEX_FREQ_HZ)
    bal_err = abs(fl_l - fl_r) / max(fl_l, fl_r, 1e-9)
    check(
        f"T3 plain FLEX sine ({FLEX_FREQ_HZ:.1f} Hz) sounds centered on MAIN L & R",
        fl_l > 5e-3 and fl_r > 5e-3 and bal_err < 0.05,
        f"L={fl_l:.5f} R={fl_r:.5f} diff={100 * bal_err:.2f}%",
    )

    peek = _parse_dsp_peek(log_text)
    x7b = peek[0x7B00]
    x7c = peek[0x7C00]
    t1_7c_nz = sum(1 for w in x7c[0:64] if w != 0)
    other_7c_nz = sum(1 for w in x7c[64:256] if w != 0)
    t2_7b_nz = sum(1 for w in x7b[64:128] if w != 0)
    other_7b_nz = sum(1 for w in (x7b[0:64] + x7b[128:256]) if w != 0)
    check(
        "Core 1 X:$7c00..$7cff holds T1 OCTA303 SEAM state only (T2..T4 slots clean)",
        t1_7c_nz >= 20 and other_7c_nz == 0,
        f"T1_nonzero={t1_7c_nz}/64 other_nonzero={other_7c_nz}/192",
    )
    check(
        "Core 1 X:$7b00..$7bff holds T2 SAWWW state only (T1,T3,T4 slots clean)",
        t2_7b_nz >= 20 and other_7b_nz == 0,
        f"T2_nonzero={t2_7b_nz}/64 other_nonzero={other_7b_nz}/192",
    )


def main() -> int:
    base_ref = sys.argv[1] if len(sys.argv) > 1 else "origin/main"
    check_bit_identity(base_ref)
    built_image = check_forms_and_cycles()
    check_emu_three_tracks(built_image)
    if FAILS:
        print(f"\nverify_dsp_source_seam: FAILED ({len(FAILS)} check(s): {', '.join(FAILS)})")
        return 1
    print("\nverify_dsp_source_seam: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
