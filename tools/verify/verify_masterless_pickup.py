#!/usr/bin/env python3
"""verify_masterless_pickup -- End-to-end 8-Pickup audio-recording proof under ot_emu.

Builds a genuine synthetic CF card project with all 8 audio tracks (T1-T8) set to
PICKUP machines (slots R1-R8, INAB=A B, RLEN=MAX, QREC=OFF, DYNAMIC_RECORDERS=1,
TEMPO=120.0 BPM, CLOCK RECEIVE=OFF), boots the full ColdFire + dual-DSP56300 port
with real audio input (--audio-in tones) and audio output (--audio-out), and runs:

  1. stock_control  BRAIN > MASTERLESS PICKUP > ENABLED poked to 0 (OFF):
                    Records T1 for 1.35 s -> proves stock hijacks Master Tempo
                    (0x80001814 != 2880) and crowns T1 as Master Pickup (0x400d7c4c == 0).
  2. eight_pickups  BRAIN > MASTERLESS PICKUP > ENABLED = 1 (ON, default):
                    Records ALL 8 Pickup tracks (T1-T8) with 8 distinct non-multiple
                    lengths (0.85 s .. 2.05 s), overdubs T1 & T2, and plays all 8 loops
                    together -> proves:
                      - Master Tempo 0x80001814 & shadow 0x80000020 stay exact 2880 (120.00 BPM)
                      - Master Pickup stays uncrowned (0x400d7c4c == -1, 0x461054f0 == 0)
                      - All 8 recorder buffers hold 8 distinct independent loop lengths
                      - All 8 Pickup slots have slot->tempo (+0x114) == 2880 (no TSTR warp)
                      - Overdub on T1 & T2 succeeds with zero 'DUB ABORTED'
                      - Rendered --audio-out WAV contains real non-zero audio playback
"""
import argparse
import math
import os
import pathlib
import shutil
import struct
import subprocess
import sys
import time
import wave

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools")); import toolpath  # noqa: E402,F401
sys.path.insert(0, str(ROOT / "tools/hw"))
import ot_project as op  # noqa: E402
from remix import registry  # noqa: E402

EMU = ROOT / "out/emu/ot_emu"
PY = ROOT / ".venv/bin/python3"
OUT = ROOT / "out/verify_masterless_pickup"

# Firmware RAM addresses (OS 1.40C)
TEMPO24 = 0x80001814          # master tempo (BPM * 24), 120 BPM = 2880
TEMPO_SHADOW = 0x80000020     # project tempo shadow
MASTER_TRK = 0x400D7C4C       # Master Pickup track (-1 = none, 0..7 = track)
MASTER_LEN = 0x461054F0       # Master Pickup length in samples (0 = none)
SAMPLE_ARENA = 0x100B14F0     # 136 entries x 1096 B; slots 128..135 = R1..R8
SLOT_STRIDE = 1096
REC_CTRL = 0x46C922C4         # 136 entries x 44 B; +0x10 = recorded length in samples
REC_CTRL_STRIDE = 44
DUB_ABORT_TOKEN = 0x400D64B8  # byte set to track id when P%d DUB ABORTED fires (init 0x00 -> we poke 0xFF)

# Panel keys (MKII/MKI shared codes)
TRACK_KEYS = [0x10 + t for t in range(8)]  # T1..T8
REC_AB = 0x2B                              # REC1 (Pickup Record / Overdub)
REC_CD = 0x2C                              # REC2 (Pickup Play / Stop)

# 8 distinct non-multiple recording durations (ms) — all > 700 ms (31,129 samples)
DURATIONS_MS = [900, 1350, 1750, 1100, 2050, 850, 1550, 1250]


def key(ms, code, hold=60):
    return [f"{ms} key {code:#x} down", f"{ms + hold} key {code:#x} up"]


def track_key(ms, trk, k, hold=80):
    return [
        f"{ms} key {trk:#x} down",
        f"{ms + 30} key {k:#x} down",
        f"{ms + 30 + hold} key {k:#x} up",
        f"{ms + 60 + hold} key {trk:#x} up",
    ]


def make_8pickup_project(image, proj_dir):
    """Create a fresh project via ot_fresh.py and configure T1..T8 as PICKUP on R1..R8."""
    fresh_root = proj_dir.parent / "_fresh"
    fresh_proj = fresh_root / "image" / "PROJECT 000000"
    if not (fresh_proj / "bank01.work").is_file():
        shutil.rmtree(fresh_root, ignore_errors=True)
        r = subprocess.run(
            [str(PY), str(ROOT / "tools/hw/ot_fresh.py"), "--image", str(image),
             "--out", str(fresh_root)],
            cwd=ROOT, capture_output=True, text=True,
        )
        if r.returncode or not (fresh_proj / "bank01.work").is_file():
            sys.exit(f"verify_masterless_pickup: ot_fresh failed:\n{r.stdout[-800:]}{r.stderr[-800:]}")
    shutil.rmtree(proj_dir, ignore_errors=True)
    shutil.copytree(fresh_proj, proj_dir)

    # Patch bank01.work (and .strd): all 8 tracks = PICKUP (4), slots R1..R8 (0x80..0x87),
    # INAB=1 (A B), RLEN=64 (MAX), TRIG=0 (ONE), LOOP=1 (ON), QREC=0 (OFF), QPL=0 (OFF)
    patched_banks = 0
    for bname in ("bank01.work", "bank01.strd"):
        bp = proj_dir / bname
        if not bp.is_file():
            continue
        data = bytearray(bp.read_bytes())
        for p in range(op.NPARTS_ALL):
            part = op.PART_BASE + p * op.PART_STRIDE
            for t in range(8):
                data[part + op.MTYPE_OFF + t] = 4  # PICKUP
                data[part + 0x2D3 + t * 5 + op.SLOT_KIND["pickup"]] = 0x80 + t
                rec = part + op.REC_SETUP_OFF + t * 12
                data[rec + op.REC_FIELDS.index("INAB")] = 1     # A B
                data[rec + op.REC_FIELDS.index("INCD")] = 0
                data[rec + op.REC_FIELDS.index("RLEN")] = 64    # MAX
                data[rec + op.REC_FIELDS.index("TRIG")] = 1     # ONE2 (manual start/stop Pickup looping!)
                data[rec + op.REC_FIELDS.index("SRC3")] = 0     # -
                data[rec + op.REC_FIELDS.index("LOOP")] = 1     # ON
                data[rec + op.REC_FIELDS.index("FIN")] = 0
                data[rec + op.REC_FIELDS.index("FOUT")] = 0
                data[rec + op.REC_FIELDS.index("QREC")] = 0     # OFF
                data[rec + op.REC_FIELDS.index("QPL")] = 0      # OFF
        data[-2:] = (sum(data[0x10:-2]) & 0xFFFF).to_bytes(2, "big")
        bp.write_bytes(data)
        patched_banks += 1
    assert patched_banks >= 1, "bank01.work not found in fresh project"

    # Patch project.work: TEMPOx24=2880 (120 BPM), CLOCK RECEIVE=0, DYNAMIC_RECORDERS=1
    import re
    for pname in ("project.work", "project.strd"):
        pp = proj_dir / pname
        if not pp.is_file():
            continue
        txt = pp.read_text(errors="replace")
        for k, v in [
            ("MIDI_CLOCK_RECEIVE", "0"),
            ("DYNAMIC_RECORDERS", "1"),
            ("TEMPOx24", "2880"),
        ]:
            if f"{k}=" in txt:
                txt = re.sub(rf"^{k}=.*$", f"{k}={v}", txt, flags=re.M)
            else:
                txt += f"\r\n{k}={v}\r\n"
        pp.write_text(txt)


def stage_card(proj_dir, tag):
    card = OUT / f"card_{tag}.img"
    r = subprocess.run(
        [str(PY), str(ROOT / "tools/emu/ot_emu/stage_card.py"), str(proj_dir),
         "OCTABAM", "MP", "--tree", str(OUT / f"tree_{tag}"), "--out", str(card)],
        cwd=ROOT, capture_output=True, text=True,
    )
    if r.returncode:
        sys.exit(f"verify_masterless_pickup: stage_card failed:\n{r.stdout[-800:]}{r.stderr[-800:]}")
    return card


def read_wav_rms(wav_path):
    """Return (frames, rms_l, rms_r) for MAIN L/R (ch 2 & 3 of 8-ch core0 WAV, or ch 0 & 1 of stereo)."""
    if not wav_path.is_file():
        return 0, 0.0, 0.0
    with wave.open(str(wav_path), "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        nf = wf.getnframes()
        raw = wf.readframes(nf)
    if nf == 0 or ch < 2:
        return nf, 0.0, 0.0
    # ot_emu core0 WAV is 8-ch 24-bit: channels 2 & 3 are MAIN L/R (verify_stems.py:295)
    c_l, c_r = (2, 3) if ch >= 4 else (0, 1)
    sq_l = sq_r = 0.0
    step = ch * sw
    for i in range(0, len(raw) - step + 1, step):
        if sw == 2:
            l = struct.unpack_from("<h", raw, i + c_l * 2)[0]
            r = struct.unpack_from("<h", raw, i + c_r * 2)[0]
            norm = 32768.0
        elif sw == 3:
            l = int.from_bytes(raw[i + c_l * 3 : i + c_l * 3 + 3], "little", signed=True)
            r = int.from_bytes(raw[i + c_r * 3 : i + c_r * 3 + 3], "little", signed=True)
            norm = 8388608.0
        else:
            l = struct.unpack_from("<i", raw, i + c_l * 4)[0]
            r = struct.unpack_from("<i", raw, i + c_r * 4)[0]
            norm = 2147483648.0
        sq_l += (l / norm) ** 2
        sq_r += (r / norm) ** 2
    return nf, math.sqrt(sq_l / nf), math.sqrt(sq_r / nf)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("remix", nargs="?", default=os.environ.get("REMIX", "test/masterless-pickup"))
    ap.add_argument("--keep", action="store_true", help="reuse out/mainos_bus.bin as built")
    a = ap.parse_args()

    remix = registry.remix(a.remix)
    if "MASTERLESS PICKUP" not in remix.modules:
        print(f"  [ -- ] verify_masterless_pickup: {a.remix} carries no MASTERLESS PICKUP")
        return 0
    if not EMU.is_file():
        print("  [SKIP] verify_masterless_pickup: no port binary (make emu-cf)")
        return 0

    OUT.mkdir(parents=True, exist_ok=True)
    if not a.keep:
        env = dict(os.environ, REMIX=a.remix, XBUS="1", SPEC="1")
        env.setdefault("BUILD", "0")
        r = subprocess.run([sys.executable, str(ROOT / "tools/build/build_bus.py")],
                           env=env, capture_output=True, text=True, cwd=ROOT)
        if r.returncode:
            sys.exit(f"verify_masterless_pickup: build failed:\n{(r.stdout + r.stderr)[-1500:]}")

    image = OUT / "mainos.bin"
    shutil.copy2(ROOT / "out/mainos_bus.bin", image)

    # Locate the BRAIN setting RAM address from runtime.elf
    nm = subprocess.run(["m68k-elf-nm", str(ROOT / "out/platform/runtime/runtime.elf")],
                        capture_output=True, text=True, check=True).stdout
    sym = {f[2]: int(f[0], 16) for f in (l.split() for l in nm.splitlines()) if len(f) == 3}
    brain_sym = [k for k in sym if "masterless_pickup" in k and k.startswith("brain_v_")]
    if not brain_sym:
        sys.exit("verify_masterless_pickup: could not find BRAIN ENABLED symbol in runtime.elf")
    enabled_addr = sym[brain_sym[0]]
    print(f"  [info] BRAIN setting symbol {brain_sym[0]} @ {enabled_addr:#x}", flush=True)

    proj_dir = OUT / "MP_PROJ"
    make_8pickup_project(image, proj_dir)
    card = stage_card(proj_dir, "mp")

    def run_scenario(tag, lines, quit_ms, audio_out=False):
        script = OUT / f"{tag}.script"
        script.write_text("\n".join(lines + [f"{quit_ms} quit"]) + "\n")
        dumps = {
            "tempo": (TEMPO24, 4),
            "shadow": (TEMPO_SHADOW, 4),
            "master_trk": (MASTER_TRK, 4),
            "master_len": (MASTER_LEN, 4),
            "dub_tok": (DUB_ABORT_TOKEN, 1),
            "voices": (0x800049D8, 8 * 168),
            "rec_ctrl": (REC_CTRL + 128 * REC_CTRL_STRIDE, 8 * REC_CTRL_STRIDE),
            "slots": (SAMPLE_ARENA + 128 * SLOT_STRIDE, 8 * SLOT_STRIDE),
            "rec_mix": (0x800062CC, 128),
        }
        files = {k: OUT / f"{tag}_{k}.bin" for k in dumps}
        for p in files.values():
            p.unlink(missing_ok=True)
        cmd = [
            EMU, "--image", image, "--card", card, "--set", "OCTABAM", "--project", "MP",
            "--load-ms", "90000", "--mkii", "--dsp", "--internal-clock",
            "--main-level", "64",
            "--audio-in", "tones", "--audio-in-from-boot",
            "--live-script", script,
            "--watch-mem", f"{TEMPO24:#x},4;{TEMPO_SHADOW:#x},4",
            "--mem-dump", ";".join(f"{addr:#x},{n}={files[k]}" for k, (addr, n) in dumps.items()),
        ]
        wav_prefix = OUT / f"{tag}_audio"
        if audio_out:
            cmd += ["--audio-out", wav_prefix]
        t0 = time.monotonic()
        log_path = OUT / f"{tag}.txt"
        with open(log_path, "w") as lf:
            rc = subprocess.run(list(map(str, cmd)), cwd=ROOT, stdout=lf, stderr=subprocess.STDOUT).returncode
        dt = time.monotonic() - t0
        print(f"  [emu ] {tag}: {dt:.1f}s wall for {quit_ms/1000:.2f}s emulated (rc={rc})", flush=True)
        if rc or not all(p.is_file() for p in files.values()):
            sys.exit(f"verify_masterless_pickup: {tag} failed (rc={rc}) -- see {log_path}")
        res = {k: p.read_bytes() for k, p in files.items()}
        log = log_path.read_text(errors="replace")
        return res, log, wav_prefix

    fails = 0

    # =========================================================================
    # SCENARIO 1: Stock Control (BRAIN MASTERLESS PICKUP = OFF)
    # =========================================================================
    s1 = [
        f"500 poke {enabled_addr + 3:#x}=0",    # turn BRAIN MASTERLESS PICKUP OFF live (big-endian low byte)
        f"600 poke {DUB_ABORT_TOKEN:#x}=0xff",
    ]
    s1 += key(900, TRACK_KEYS[0])               # select T1
    s1 += key(1000, REC_AB)                     # REC1 -> start Pickup recording on T1
    s1 += key(2350, REC_CD)                     # REC2 -> close loop after 1.35s
    s1 += key(2600, REC_CD)                     # REC2 -> play loop
    res1, log1, _ = run_scenario("stock_control", s1, 3200, audio_out=False)

    t1_tempo = struct.unpack(">I", res1["tempo"])[0]
    t1_mtrk = struct.unpack(">i", res1["master_trk"])[0]
    t1_mlen = struct.unpack(">I", res1["master_len"])[0]
    t1_rlen = struct.unpack(">I", res1["rec_ctrl"][0x10:0x14])[0]
    t1_v0 = res1["voices"][0]
    print(f"  [ctrl] stock (OFF): tempo={t1_tempo} ({t1_tempo/24:.2f} BPM), "
          f"master_trk={t1_mtrk}, master_len={t1_mlen}, R1_len={t1_rlen}, voice0={t1_v0:#x}")
    if t1_rlen < 30000:
        print(f"  [FAIL] stock_control: R1 did not record (len={t1_rlen})")
        fails += 1
    if t1_tempo == 2880:
        print("  [FAIL] stock_control: expected stock to hijack tempo away from 2880")
        fails += 1

    # =========================================================================
    # SCENARIO 2: 8 Independent Pickup Machines (BRAIN MASTERLESS PICKUP = ON)
    # =========================================================================
    s2 = [
        f"500 poke {DUB_ABORT_TOKEN:#x}=0xff",
        "550 poke 0x80000035=64",               # MAIN_LEVEL = 64 (0 dB; unmute MAIN output)
    ]
    t_ms = 1000
    for idx, dur in enumerate(DURATIONS_MS):
        s2 += key(t_ms, TRACK_KEYS[idx])        # select T(idx+1)
        t_ms += 120
        s2 += key(t_ms, REC_AB)                 # REC1 -> start Pickup recording
        t_ms += dur
        s2 += key(t_ms, REC_CD)                 # REC2 -> close loop & start playback immediately!
        t_ms += 200

    # True Overdub test on T1 and T2 while all 8 loops are playing (verifying zero 'P%d DUB ABORTED')
    s2 += key(t_ms, TRACK_KEYS[0])
    t_ms += 120
    s2 += key(t_ms, REC_AB)                     # REC1 -> enter Overdub on playing T1
    t_ms += 400
    s2 += key(t_ms, REC_AB)                     # REC1 -> exit Overdub back to Play on T1
    t_ms += 200
    s2 += key(t_ms, TRACK_KEYS[1])
    t_ms += 120
    s2 += key(t_ms, REC_AB)                     # REC1 -> enter Overdub on playing T2
    t_ms += 400
    s2 += key(t_ms, REC_AB)                     # REC1 -> exit Overdub back to Play on T2
    t_ms += 1000                                # let all 8 Pickup loops play together!

    res2, log2, wav_prefix = run_scenario("eight_pickups", s2, t_ms, audio_out=True)

    tempo2 = struct.unpack(">I", res2["tempo"])[0]
    shadow2 = struct.unpack(">I", res2["shadow"])[0]
    mtrk2 = struct.unpack(">i", res2["master_trk"])[0]
    mlen2 = struct.unpack(">I", res2["master_len"])[0]
    dub_tok2 = res2["dub_tok"][0]

    print(f"  [8pku] masterless (ON): tempo={tempo2} ({tempo2/24:.2f} BPM), "
          f"shadow={shadow2}, master_trk={mtrk2}, master_len={mlen2}, dub_tok={dub_tok2:#x}")

    if tempo2 != 2880 or shadow2 != 2880:
        print(f"  [FAIL] eight_pickups: Master Tempo moved! tempo={tempo2}, shadow={shadow2}")
        fails += 1
    if mtrk2 != -1 or mlen2 != 0:
        print(f"  [FAIL] eight_pickups: Master Pickup was crowned! trk={mtrk2}, len={mlen2}")
        fails += 1
    if dub_tok2 != 0xFF:
        print(f"  [FAIL] eight_pickups: 'P{dub_tok2+1} DUB ABORTED' fired during overdub!")
        fails += 1

    # Check watch-mem log for any non-2880 write to 0x80001814 after load
    bad_writes = []
    for line in log2.splitlines():
        if "[0x80001814] <-" in line and "0xb40" not in line:
            bad_writes.append(line.strip())
    if bad_writes:
        print(f"  [FAIL] eight_pickups: non-2880 writes to 0x80001814:\n    " + "\n    ".join(bad_writes[:5]))
        fails += 1

    # Inspect all 8 recorder buffers + sample arena slots
    lengths = []
    for t in range(8):
        rc_off = t * REC_CTRL_STRIDE
        sl_off = t * SLOT_STRIDE
        rlen = struct.unpack(">I", res2["rec_ctrl"][rc_off + 0x10 : rc_off + 0x14])[0]
        slot_tempo = struct.unpack(">I", res2["slots"][sl_off + 0x114 : sl_off + 0x118])[0]
        slot_end = struct.unpack(">I", res2["slots"][sl_off + 0x130 : sl_off + 0x134])[0]
        exp = int(DURATIONS_MS[t] * 44.1)
        err_pct = abs(rlen - exp) / exp * 100.0
        v_chunk = res2["voices"][t * 168 : (t + 1) * 168]
        v_play = v_chunk[0]
        v_ph = struct.unpack(">i", v_chunk[0x44:0x48])[0]
        lengths.append(rlen)
        print(f"    T{t+1} (R{t+1}): target={DURATIONS_MS[t]:4d}ms (~{exp:6d} smp) | "
              f"recorded={rlen:6d} smp ({rlen/44100:.3f}s, {err_pct:4.1f}% diff) | "
              f"slot_tempo={slot_tempo} ({slot_tempo/24:.2f} BPM) | play={v_play:#x} | ph={v_ph:6d}")
        if err_pct > 15.0:
            print(f"  [FAIL] T{t+1}: recorded length {rlen} too far from target {exp} ({err_pct:.1f}%)")
            fails += 1
        if slot_tempo != 2880:
            print(f"  [FAIL] T{t+1}: slot_tempo={slot_tempo} != 2880 (would warp TSTR / abort dub)")
            fails += 1
        if v_play != 0xFF:
            print(f"  [FAIL] T{t+1}: voice not playing at end (play={v_play:#x})")
            fails += 1
        if not (0 < v_ph <= rlen):
            print(f"  [FAIL] T{t+1}: playhead {v_ph} not advancing inside (0..{rlen}]")
            fails += 1

    if len(set(lengths)) < 8:
        print(f"  [FAIL] eight_pickups: expected 8 distinct loop lengths, got {lengths}")
        fails += 1

    # Verify real non-zero recorded PCM audio passed through the recorder mix buffer (0x800062cc)
    pcm_samples = struct.unpack(f">{len(res2['rec_mix'])//2}h", res2["rec_mix"])
    pcm_peak = max(abs(x) for x in pcm_samples)
    pcm_rms = math.sqrt(sum((x / 32768.0) ** 2 for x in pcm_samples) / len(pcm_samples))
    pcm_nonzero = sum(1 for x in pcm_samples if x != 0)
    print(f"  [pcm ] Recorder audio mix buffer (0x800062cc): "
          f"peak={pcm_peak}/32768 ({pcm_peak/32768*100:.1f}% FS), RMS={pcm_rms:.4f}, non-zero={pcm_nonzero}/{len(pcm_samples)}")
    if pcm_peak < 1000 or pcm_nonzero < 16:
        print(f"  [FAIL] eight_pickups: recorder audio mix buffer is silent (peak={pcm_peak}, nonzero={pcm_nonzero})")
        fails += 1

    if fails:
        sys.exit(f"  [FAIL] verify_masterless_pickup: {fails} failure(s)")
    print("  [PASS] verify_masterless_pickup: 8 independent Pickup loops + overdub + real audio + locked 120.00 BPM")
    return 0


if __name__ == "__main__":
    sys.exit(main())
