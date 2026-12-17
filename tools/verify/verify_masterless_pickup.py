#!/usr/bin/env python3
"""verify_masterless_pickup -- End-to-end MASTERLESS PICKUP verification under ot_emu.

Builds a genuine synthetic CF card project with all 8 audio tracks (T1-T8) set to
PICKUP machines (slots R1-R8, INAB=A B, RLEN=MAX, TRIG=ONE2, QREC=OFF, QPL=OFF,
DYNAMIC_RECORDERS=1, TEMPO=120.0 BPM, CLOCK RECEIVE=OFF), boots the full ColdFire +
dual-DSP56300 port with custom 8-slot PCM input WAVs (--audio-in) and 24-bit MAIN L/R
audio capture (--audio-out), and proves:

  1. stock_control        BRAIN ENABLED=0 (OFF): stock hijacks Master Tempo (!= 2880)
                          and crowns T1 as Master Pickup (master_trk == 0).
  2. eight_pickups        BRAIN ENABLED=1 (ON): records all 8 Pickup tracks (T1-T8)
                          with 8 distinct non-multiple lengths and 8 distinct input
                          frequencies (310..1720 Hz), then silences input:
                            - Master Tempo 0x80001814 & shadow 0x80000020 stay exact 2880
                            - Master Pickup stays uncrowned (master_trk == -1, len == 0)
                            - All 8 buffers hold 8 distinct lengths & slot->tempo == 2880
                            - Two snapshots 500 ms apart prove all 8 playheads advance
                              and wrap independently around their own loop lengths
                            - Goertzel spectral analysis of rendered MAIN L/R WAV during
                              the silent-input playback window proves every single track
                              (T1-T8) contributes real non-zero audio
  3. overdub_audio        Records T1 & T2 with 440 Hz, overdubs T1 & T2 with 1760 Hz,
                          then silences input and plays T2 alone and T1 alone:
                            - Zero 'P%d DUB ABORTED'
                            - Rendered MAIN L/R WAV proves BOTH 440 Hz (original) AND
                              1760 Hz (overdubbed layer) are audibly present in BOTH
                              T1's and T2's subsequent playback
  4. live_toggle          Tests flipping BRAIN > MASTERLESS PICKUP > ENABLED live in
                          BOTH directions while Pickup loops are playing:
                            - OFF -> ON: running Master/Slave state is preserved until
                              the next Pickup play/record event, which clears master_trk
                              (-1) / master_len (0) and lets T3 record independently
                              without changing tempo
                            - ON -> OFF: flipping OFF live restores stock Master crowning
                              and tempo hijack on the next Pickup recording
  5. tempo_change_tstr    Records T1 at 120.00 BPM (2880), changes Master Tempo to
                          144.00 BPM (3456 = 1.20x) via the TEMPO popup:
                            - With TSTR ON (AUTO + ATTR TIMESTRETCH=ON): playhead
                              advances at ~1.20x speed and stop/resume preserves 144 BPM
                            - With TSTR OFF (AUTO + ATTR TIMESTRETCH=OFF): grain engine
                              bypassed (repitch at ~1.20x) and stop/resume preserves 144 BPM
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import math
import os
import pathlib
import re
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
SLOT_TS_OFF = 0x110           # slot->ts_mode (ATTR TIMESTRETCH: 0=OFF, 2=ON)
SLOT_TEMPO_OFF = 0x114        # slot->tempo (BPM * 24)
REC_CTRL = 0x46C922C4         # 136 entries x 44 B; +0x10 = recorded length in samples
REC_CTRL_STRIDE = 44
DUB_ABORT_TOKEN = 0x400D64B8  # byte set to track id when P%d DUB ABORTED fires
VOICES_BASE = 0x800049D8      # 8 audio voices x 168 B; +0x00=play(0xff), +0x44=playhead

# Under --live-script (without --sequencer), ot_emu skips setMainLevelLive(64),
# leaving 0x80003c60..0x80003c87 zeroed; seed stock level-64 main gain words (0xbf7fc081).
GAIN_POKE = ";".join(
    f"{0x80003C60 + i:#x}={b:#x}" for i, b in enumerate(b"\xbf\x7f\xc0\x81" * 10)
)

# Panel keys (MKII/MKI shared codes)
TRACK_KEYS = [0x10 + t for t in range(8)]  # T1..T8
TEMPO_KEY = 0x18                           # TEMPO popup (row 35-32=3, bit 0)
REC_AB = 0x2B                              # REC1 (Pickup Record / Overdub)
REC_CD = 0x2C                              # REC2 (Pickup Play / Stop)
YES_KEY = 0x31                             # YES
PLAY_KEY = 0x3F                            # PLAY (wakes DSP audio mix bus)
LEVEL_ENC = 6                              # decimal encoder id for LEVEL (0x36) in live-script `enc`

# 8 distinct non-multiple recording durations (ms) — all > 700 ms (31,129 samples)
DURATIONS_MS = [900, 1350, 1750, 1100, 2050, 850, 1550, 1250]
# 8 distinct non-harmonic frequencies (Hz), one per Pickup track
TRACK_FREQS = [310.0, 430.0, 590.0, 730.0, 910.0, 1130.0, 1390.0, 1720.0]

SR = 44100


def key(ms, code, hold=60):
    return [f"{ms} key {code:#x} down", f"{ms + hold} key {code:#x} up"]


def write_segmented_wav(path, segments, sr=SR, amp=0.45):
    """Write an 8-channel 16-bit PCM WAV (filling all 8 ESAI RX0 slots) from [(dur_ms, freq_hz), ...]."""
    frames = bytearray()
    zero_frame = b"\x00" * 16
    for dur_ms, freq in segments:
        n = int(round(dur_ms * sr / 1000.0))
        if freq <= 0.0:
            frames.extend(zero_frame * n)
        else:
            w = 2.0 * math.pi * freq / sr
            scale = int(32767 * amp)
            for i in range(n):
                s = int(round(scale * math.sin(w * i)))
                frames.extend(struct.pack("<8h", s, s, s, s, s, s, s, s))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(8)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(frames)


def read_main_lr_window(wav_path, quit_ms, start_ms, end_ms):
    """Read mono-summed MAIN L/R samples from ot_emu aud_core0.wav anchored to quit_ms."""
    with wave.open(str(wav_path), "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        sr = wf.getframerate()
        nf = wf.getnframes()
        # The last frame of aud_core0.wav corresponds to quit_ms in the live script.
        s0 = max(0, min(nf, nf - int(round((quit_ms - start_ms) * sr / 1000.0))))
        s1 = max(s0, min(nf, nf - int(round((quit_ms - end_ms) * sr / 1000.0))))
        wf.setpos(s0)
        raw = wf.readframes(s1 - s0)
    c_l, c_r = (2, 3) if ch >= 4 else (0, 1)
    step = ch * sw
    out = []
    if sw == 3:
        for i in range(0, len(raw) - step + 1, step):
            l = int.from_bytes(raw[i + c_l * 3 : i + c_l * 3 + 3], "little", signed=True) / 8388608.0
            r = int.from_bytes(raw[i + c_r * 3 : i + c_r * 3 + 3], "little", signed=True) / 8388608.0
            out.append(0.5 * (l + r))
    elif sw == 2:
        for i in range(0, len(raw) - step + 1, step):
            l = struct.unpack_from("<h", raw, i + c_l * 2)[0] / 32768.0
            r = struct.unpack_from("<h", raw, i + c_r * 2)[0] / 32768.0
            out.append(0.5 * (l + r))
    return out, sr


def goertzel_mag(samples, freq, sr=SR):
    """Return normalized DFT magnitude (0..1) at exact frequency `freq` via Goertzel with Hann window."""
    n = len(samples)
    if n < 16:
        return 0.0
    k = freq * n / sr
    w = 2.0 * math.pi * k / n
    coeff = 2.0 * math.cos(w)
    s0 = s1 = s2 = 0.0
    inv_nm1 = 2.0 * math.pi / (n - 1)
    for i, x in enumerate(samples):
        xw = x * (0.5 - 0.5 * math.cos(inv_nm1 * i))
        s0 = xw + coeff * s1 - s2
        s2 = s1
        s1 = s0
    power = s1 * s1 + s2 * s2 - coeff * s1 * s2
    return 4.0 * math.sqrt(max(0.0, power)) / n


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
                data[rec + op.REC_FIELDS.index("TRIG")] = 1     # ONE2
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


def parse_state(res):
    out = {
        "tempo": struct.unpack(">I", res["tempo"])[0],
        "shadow": struct.unpack(">I", res["shadow"])[0],
        "master_trk": struct.unpack(">i", res["master_trk"])[0],
        "master_len": struct.unpack(">I", res["master_len"])[0],
        "dub_tok": res["dub_tok"][0],
        "tracks": [],
    }
    for t in range(8):
        rc_off = t * REC_CTRL_STRIDE
        sl_off = t * SLOT_STRIDE
        v_chunk = res["voices"][t * 168 : (t + 1) * 168]
        out["tracks"].append({
            "rlen": struct.unpack(">I", res["rec_ctrl"][rc_off + 0x10 : rc_off + 0x14])[0],
            "slot_ts": struct.unpack(">I", res["slots"][sl_off + SLOT_TS_OFF : sl_off + SLOT_TS_OFF + 4])[0],
            "slot_tempo": struct.unpack(">I", res["slots"][sl_off + SLOT_TEMPO_OFF : sl_off + SLOT_TEMPO_OFF + 4])[0],
            "play": v_chunk[0],
            "ts_bypass": v_chunk[0x1B],
            "ts_grain": struct.unpack(">I", v_chunk[0x40:0x44])[0],
            "ph": struct.unpack(">i", v_chunk[0x44:0x48])[0],
        })
    return out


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

    DUMPS = {
        "tempo": (TEMPO24, 4),
        "shadow": (TEMPO_SHADOW, 4),
        "master_trk": (MASTER_TRK, 4),
        "master_len": (MASTER_LEN, 4),
        "dub_tok": (DUB_ABORT_TOKEN, 1),
        "voices": (VOICES_BASE, 8 * 168),
        "rec_ctrl": (REC_CTRL + 128 * REC_CTRL_STRIDE, 8 * REC_CTRL_STRIDE),
        "slots": (SAMPLE_ARENA + 128 * SLOT_STRIDE, 8 * SLOT_STRIDE),
    }

    def run_batch(batch_tag, audio_in, on_cue, specs, jobs_n=3):
        """Boot ot_emu ONCE and fork all scenarios in `specs` via --scenario."""
        cmd = [
            str(EMU), "--image", str(image), "--card", str(card), "--set", "OCTABAM", "--project", "MP",
            "--load-ms", "90000", "--mkii", "--dsp", "--internal-clock",
            "--main-level", "64",
            "--audio-in", str(audio_in),
            "--audio-in-on-cue" if on_cue else "--audio-in-from-boot",
            "--scenario-jobs", str(jobs_n),
        ]
        meta = {}
        for tag, lines, quit_ms, audio_out in specs:
            script = OUT / f"{tag}.script"
            script.write_text("\n".join(lines + [f"{quit_ms} quit"]) + "\n")
            files = {k: OUT / f"{tag}_{k}.bin" for k in DUMPS}
            for p in files.values():
                p.unlink(missing_ok=True)
            log_path = OUT / f"{tag}.txt"
            rel = lambda p: str(p.relative_to(ROOT))
            mem_arg = ";".join(f"{addr:#x},{n}={rel(files[k])}" for k, (addr, n) in DUMPS.items())
            sc_parts = [
                rel(log_path),
                "--live-script", rel(script),
                "--watch-mem", f"{TEMPO24:#x},4;{TEMPO_SHADOW:#x},4",
                "--mem-dump", mem_arg,
            ]
            if audio_out:
                sc_parts += ["--audio-out", rel(OUT / f"{tag}_aud")]
            cmd += ["--scenario", " ".join(sc_parts)]
            meta[tag] = (files, log_path, OUT / f"{tag}_aud_core0.wav")
        t0 = time.monotonic()
        parent_log = OUT / f"batch_{batch_tag}.txt"
        with open(parent_log, "w") as lf:
            rc = subprocess.run(cmd, cwd=ROOT, stdout=lf, stderr=subprocess.STDOUT).returncode
        dt = time.monotonic() - t0
        print(f"  [emu ] batch {batch_tag:10s} ({len(specs)} scenarios): {dt:5.1f}s wall (rc={rc})", flush=True)
        if rc:
            sys.exit(f"verify_masterless_pickup: batch {batch_tag} failed (rc={rc}) -- see {parent_log}")
        out = {}
        for tag, (files, log_path, wav_path) in meta.items():
            if not all(p.is_file() for p in files.values()):
                sys.exit(f"verify_masterless_pickup: {tag} missing dumps -- see {log_path}")
            out[tag] = (
                parse_state({k: p.read_bytes() for k, p in files.items()}),
                log_path.read_text(errors="replace"),
                wav_path,
            )
        return out

    def run_single(tag, lines, quit_ms, audio_in, on_cue, audio_out=False):
        """Run a single ot_emu process (needed when --audio-out is requested, since --audio-out is top-level)."""
        script = OUT / f"{tag}.script"
        script.write_text("\n".join(lines + [f"{quit_ms} quit"]) + "\n")
        files = {k: OUT / f"{tag}_{k}.bin" for k in DUMPS}
        for p in files.values():
            p.unlink(missing_ok=True)
        wav_path = OUT / f"{tag}_aud_core0.wav"
        wav_path.unlink(missing_ok=True)
        cmd = [
            str(EMU), "--image", str(image), "--card", str(card), "--set", "OCTABAM", "--project", "MP",
            "--load-ms", "90000", "--mkii", "--dsp", "--internal-clock",
            "--main-level", "64",
            "--audio-in", str(audio_in),
            "--audio-in-on-cue" if on_cue else "--audio-in-from-boot",
            "--live-script", str(script),
            "--watch-mem", f"{TEMPO24:#x},4;{TEMPO_SHADOW:#x},4",
            "--mem-dump", ";".join(f"{addr:#x},{n}={files[k]}" for k, (addr, n) in DUMPS.items()),
        ]
        if audio_out:
            cmd += ["--audio-out", str(OUT / f"{tag}_aud")]
        t0 = time.monotonic()
        log_path = OUT / f"{tag}.txt"
        with open(log_path, "w") as lf:
            rc = subprocess.run(cmd, cwd=ROOT, stdout=lf, stderr=subprocess.STDOUT).returncode
        dt = time.monotonic() - t0
        print(f"  [emu ] {tag:22s}: {dt:5.1f}s wall for {quit_ms/1000:5.2f}s emu (rc={rc})", flush=True)
        if rc or not all(p.is_file() for p in files.values()):
            sys.exit(f"verify_masterless_pickup: {tag} failed (rc={rc}) -- see {log_path}")
        return {tag: (
            parse_state({k: p.read_bytes() for k, p in files.items()}),
            log_path.read_text(errors="replace"),
            wav_path,
        )}

    # -------------------------------------------------------------------------
    # Build custom 8-slot input WAVs for spectral proofs (Items #3 and #4)
    # -------------------------------------------------------------------------
    # 1) eight_tones.wav: each track gets its own unique frequency during its
    #    record window, then silence during the final 1.6 s playback window.
    s2_base = (
        key(120, YES_KEY)
        + [f"200 poke {GAIN_POKE}"]
        + key(280, PLAY_KEY)
        + [f"500 poke {DUB_ABORT_TOKEN:#x}=0xff", "500 audio start"]
    )
    eight_segs = [(500, 0.0)]  # 500..1000 ms (before T1 starts)
    t_ms = 1000
    for idx, (dur, freq) in enumerate(zip(DURATIONS_MS, TRACK_FREQS)):
        s2_base += key(t_ms, TRACK_KEYS[idx])
        t_ms += 120
        s2_base += key(t_ms, REC_AB)
        t_ms += dur
        s2_base += key(t_ms, REC_CD)
        t_ms += 200
        eight_segs.append((120 + dur + 200, freq))
    s2_play_start_ms = t_ms
    eight_segs.append((4000, 0.0))  # silence during all-8 playback verification!
    eight_wav = OUT / "eight_tones.wav"
    write_segmented_wav(eight_wav, eight_segs)
    s2_mid_ms = s2_play_start_ms + 1100
    s2_end_ms = s2_mid_ms + 500

    # 2) overdub_in.wav: sequential isolated proof on T1 first, then T2:
    #    - 500..2200 ms:  440 Hz  (T1 initial take 1000..2000 ms)
    #    - 2200..3100 ms: 1760 Hz (T1 overdub 2300..3000 ms)
    #    - 3100..4600 ms: silence (isolated T1 playback window 3250..4450 ms; T2 still empty!)
    #    - 4600..6250 ms: 440 Hz  (T1 stopped @ 4550 ms; T2 initial take 4800..6150 ms)
    #    - 6250..7300 ms: 1760 Hz (T2 overdub 6400..7200 ms)
    #    - 7300..9000 ms: silence (isolated T2 playback window 7450..8850 ms; T1 stopped!)
    s3 = (
        key(120, YES_KEY)
        + [f"200 poke {GAIN_POKE}"]
        + key(280, PLAY_KEY)
        + [f"500 poke {DUB_ABORT_TOKEN:#x}=0xff", "500 audio start"]
    )
    # T1 initial take (1000 ms of 440 Hz) -> overdub (700 ms of 1760 Hz) -> isolated T1 playback
    s3 += key(900, TRACK_KEYS[0])
    s3 += key(1000, REC_AB)
    s3 += key(2000, REC_CD)
    s3 += key(2300, REC_AB)
    s3 += key(3000, REC_AB)
    # Stop T1 after isolated T1 measurement window (3250..4450 ms)
    s3 += key(4550, REC_CD)
    # T2 initial take (1350 ms of 440 Hz) -> overdub (800 ms of 1760 Hz) -> isolated T2 playback
    s3 += key(4700, TRACK_KEYS[1])
    s3 += key(4800, REC_AB)
    s3 += key(6150, REC_CD)
    s3 += key(6400, REC_AB)
    s3 += key(7200, REC_AB)
    s3_end_ms = 9000
    overdub_wav = OUT / "overdub_in.wav"
    write_segmented_wav(overdub_wav, [
        (1700, 440.0),   # 500..2200 ms: T1 initial take
        (900,  1760.0),  # 2200..3100 ms: T1 overdub
        (1500, 0.0),     # 3100..4600 ms: silent input (isolated T1 playback!)
        (1650, 440.0),   # 4600..6250 ms: T2 initial take
        (1050, 1760.0),  # 6250..7300 ms: T2 overdub
        (2000, 0.0),     # 7300..9300 ms: silent input (isolated T2 playback!)
    ])

    # 3) Scenario 1: Stock Control (ENABLED = 0)
    # REC1 -> REC2 closes AND starts playing T1 immediately as Master Pickup!
    s1 = [
        f"500 poke {enabled_addr + 3:#x}=0",
        f"600 poke {DUB_ABORT_TOKEN:#x}=0xff",
    ]
    s1 += key(900, TRACK_KEYS[0])
    s1 += key(1000, REC_AB)
    s1 += key(2350, REC_CD)

    # 4) Scenario 4a: Live Toggle OFF -> ON (before & after next play/record event)
    s4_off_on_pre = [
        f"500 poke {enabled_addr + 3:#x}=0",  # start stock OFF
    ]
    s4_off_on_pre += key(900, TRACK_KEYS[0])
    s4_off_on_pre += key(1000, REC_AB)
    s4_off_on_pre += key(2350, REC_CD)        # T1 closes & plays as Master, tempo hijacked!
    s4_off_on_pre += key(2700, TRACK_KEYS[1])
    s4_off_on_pre += key(2800, REC_AB)        # T2 Slave record
    s4_off_on_pre += key(3800, REC_CD)        # T2 playing
    s4_off_on_pre += [f"4100 poke {enabled_addr + 3:#x}=1"]  # flip ON live while T1+T2 play!

    s4_off_on_post = list(s4_off_on_pre)
    # Trigger next Pickup record/play event after flipping ON:
    # stop & resume T1, then record independent T3 (950 ms)
    s4_off_on_post += key(4500, TRACK_KEYS[0])
    s4_off_on_post += key(4600, REC_CD)       # stop T1
    s4_off_on_post += key(4850, REC_CD)       # resume T1 -> mp_play_start clears master_trk/len!
    s4_off_on_post += key(5100, TRACK_KEYS[2])
    s4_off_on_post += key(5200, REC_AB)
    s4_off_on_post += key(6150, REC_CD)       # T3 closes (950 ms) & plays independently

    # 5) Scenario 4b: Live Toggle ON -> OFF while loops are playing
    s4_on_off = []
    s4_on_off += key(900, TRACK_KEYS[0])
    s4_on_off += key(1000, REC_AB)
    s4_on_off += key(2350, REC_CD)            # T1 masterless (1350 ms), tempo stays 2880
    s4_on_off += key(2550, TRACK_KEYS[1])
    s4_on_off += key(2650, REC_AB)
    s4_on_off += key(3600, REC_CD)            # T2 masterless (950 ms), tempo stays 2880
    s4_on_off += [f"3900 poke {enabled_addr + 3:#x}=0"]  # flip OFF live while T1+T2 play!
    # Stop T2 & T1, then record fresh take on T3 -> stock Master crowning & tempo hijack restored!
    s4_on_off += key(4100, REC_CD)            # stop T2
    s4_on_off += key(4250, TRACK_KEYS[0])
    s4_on_off += key(4350, REC_CD)            # stop T1
    s4_on_off += key(4550, TRACK_KEYS[2])
    s4_on_off += key(4650, REC_AB)
    s4_on_off += key(6000, REC_CD)            # close & play T3 (1350 ms) under stock OFF -> Master + hijack!

    # 6) Scenario 5: Tempo Change (120 -> 144 BPM = 1.20x) with TSTR ON vs TSTR OFF + resume
    s5_base = []
    s5_base += key(900, TRACK_KEYS[0])
    s5_base += key(1000, REC_AB)
    s5_base += key(2100, REC_CD)              # T1 recorded at 120.00 BPM (2880), ~1100 ms
    # Open TEMPO popup (0x23), turn LEVEL encoder (decimal 6) +24 clicks (120 -> 144 BPM = 3456), close TEMPO
    s5_base += key(2400, TEMPO_KEY)
    t_enc = 2550
    for _ in range(4):
        s5_base.append(f"{t_enc} enc {LEVEL_ENC} 6")
        t_enc += 60
    s5_base += key(t_enc + 60, TEMPO_KEY)     # close TEMPO popup (~2850 ms)

    # 5a: TSTR ON (default ATTR TIMESTRETCH=2) -- sample playhead at 3300 and 3700 ms, then stop+resume
    s5_ts_on_a = list(s5_base)                # quit @ 3300 ms
    s5_ts_on_b = list(s5_base)                # quit @ 3700 ms
    s5_ts_on_res = list(s5_base) + key(3900, REC_CD) + key(4150, REC_CD)  # stop & resume @ 144 BPM

    # 5b: TSTR OFF (AED > ATTR TIMESTRETCH = 0 on slot R1, then stop/restart T1 so voice reloads ATTR)
    r1_ts_addr = SAMPLE_ARENA + 128 * SLOT_STRIDE + SLOT_TS_OFF
    s5_ts_off_base = list(s5_base) + [
        f"3100 poke {r1_ts_addr:#x}=0;{r1_ts_addr + 1:#x}=0;{r1_ts_addr + 2:#x}=0;{r1_ts_addr + 3:#x}=0",
    ] + key(3200, REC_CD) + key(3450, REC_CD)
    s5_ts_off_a = list(s5_ts_off_base)        # quit @ 3900 ms
    s5_ts_off_b = list(s5_ts_off_base)        # quit @ 4300 ms

    # -------------------------------------------------------------------------
    # Run 1 --scenario batch (10 scenarios) + 2 top-level --audio-out runs in parallel
    # -------------------------------------------------------------------------
    batch_tones = [
        ("stock_control",   s1,             3000, False),
        ("eight_mid",       s2_base,        s2_mid_ms, False),
        ("toggle_off_pre",  s4_off_on_pre,  4400, False),
        ("toggle_off_post", s4_off_on_post, 6700, False),
        ("toggle_on_off",   s4_on_off,      6600, False),
        ("tempo_tson_a",    s5_ts_on_a,     3300, False),
        ("tempo_tson_b",    s5_ts_on_b,     3700, False),
        ("tempo_tson_res",  s5_ts_on_res,   4700, False),
        ("tempo_tsoff_a",   s5_ts_off_a,    3900, False),
        ("tempo_tsoff_b",   s5_ts_off_b,    4300, False),
    ]

    results = {}
    with ThreadPoolExecutor(max_workers=3) as ex:
        futs = [
            ex.submit(run_batch, "tones", "tones", False, batch_tones, 3),
            ex.submit(run_single, "eight_end", s2_base, s2_end_ms, eight_wav, True, True),
            ex.submit(run_single, "overdub_audio", s3, s3_end_ms, overdub_wav, True, True),
        ]
        for fut in futs:
            results.update(fut.result())

    fails = 0

    # =========================================================================
    # CHECK 1: Stock Control (OFF)
    # =========================================================================
    st1, _, _ = results["stock_control"]
    print(f"  [ctrl] stock (OFF): tempo={st1['tempo']} ({st1['tempo']/24:.2f} BPM), "
          f"master_trk={st1['master_trk']}, master_len={st1['master_len']}, R1_len={st1['tracks'][0]['rlen']}")
    if st1["tracks"][0]["rlen"] < 30000:
        print(f"  [FAIL] stock_control: R1 did not record (len={st1['tracks'][0]['rlen']})")
        fails += 1
    if st1["tempo"] == 2880 or st1["master_trk"] != 0:
        print(f"  [FAIL] stock_control: expected stock tempo hijack + T1 master (tempo={st1['tempo']}, mtrk={st1['master_trk']})")
        fails += 1

    # =========================================================================
    # CHECK 2: 8 Independent Pickups -- playhead advancement/wrapping + 8-tone WAV
    # =========================================================================
    st2_mid, _, _ = results["eight_mid"]
    st2_end, log2, wav2 = results["eight_end"]
    print(f"  [8pku] masterless (ON): tempo={st2_end['tempo']} ({st2_end['tempo']/24:.2f} BPM), "
          f"shadow={st2_end['shadow']}, master_trk={st2_end['master_trk']}, master_len={st2_end['master_len']}")
    if st2_end["tempo"] != 2880 or st2_end["shadow"] != 2880:
        print(f"  [FAIL] eight_pickups: Master Tempo moved (tempo={st2_end['tempo']}, shadow={st2_end['shadow']})")
        fails += 1
    if st2_end["master_trk"] != -1 or st2_end["master_len"] != 0:
        print(f"  [FAIL] eight_pickups: Master Pickup crowned (trk={st2_end['master_trk']}, len={st2_end['master_len']})")
        fails += 1
    bad_writes = [l.strip() for l in log2.splitlines() if "[0x80001814] <-" in l and "0xb40" not in l]
    if bad_writes:
        print("  [FAIL] eight_pickups: non-2880 writes to 0x80001814:\n    " + "\n    ".join(bad_writes[:5]))
        fails += 1

    # Analyze final silent-input playback window in MAIN L/R WAV
    play_samples, wav_sr = read_main_lr_window(wav2, s2_end_ms, s2_play_start_ms + 150, s2_end_ms - 50)
    noise_floor = max(goertzel_mag(play_samples, f, wav_sr) for f in (235.0, 515.0, 825.0, 1265.0, 1555.0))
    dt_smp = int(round((s2_end_ms - s2_mid_ms) * SR / 1000.0))  # ~22,050 samples
    lengths = []
    wrapped_count = 0
    for t in range(8):
        tr_m = st2_mid["tracks"][t]
        tr_e = st2_end["tracks"][t]
        rlen = tr_e["rlen"]
        exp = int(DURATIONS_MS[t] * 44.1)
        err_pct = abs(rlen - exp) / exp * 100.0
        adv = (tr_e["ph"] - tr_m["ph"]) % max(1, rlen)
        wrapped = tr_e["ph"] < tr_m["ph"]
        if wrapped:
            wrapped_count += 1
        tone_mag = goertzel_mag(play_samples, TRACK_FREQS[t], wav_sr)
        snr = tone_mag / max(noise_floor, 1e-6)
        lengths.append(rlen)
        print(f"    T{t+1} ({TRACK_FREQS[t]:6.1f}Hz): len={rlen:6d} ({err_pct:4.1f}%) | "
              f"slot_tempo={tr_e['slot_tempo']} | ph {tr_m['ph']:6d}->{tr_e['ph']:6d} "
              f"(adv={adv:5d}{' WRAP' if wrapped else '     '}) | tone={tone_mag:.4f} ({snr:5.1f}x floor)")
        if err_pct > 15.0:
            print(f"  [FAIL] T{t+1}: length {rlen} too far from {exp}")
            fails += 1
        if tr_e["slot_tempo"] != 2880:
            print(f"  [FAIL] T{t+1}: slot_tempo={tr_e['slot_tempo']} != 2880")
            fails += 1
        if tr_m["play"] != 0xFF or tr_e["play"] != 0xFF:
            print(f"  [FAIL] T{t+1}: not playing across snapshots ({tr_m['play']:#x}, {tr_e['play']:#x})")
            fails += 1
        if not (0.85 * dt_smp <= adv <= 1.15 * dt_smp):
            print(f"  [FAIL] T{t+1}: playhead advance {adv} outside 1.0x range around {dt_smp}")
            fails += 1
        if tone_mag < 0.002 or snr < 4.0:
            print(f"  [FAIL] T{t+1}: {TRACK_FREQS[t]}Hz tone missing in MAIN L/R playback (mag={tone_mag:.5f}, floor={noise_floor:.5f})")
            fails += 1
    if len(set(lengths)) < 8:
        print(f"  [FAIL] eight_pickups: expected 8 distinct loop lengths, got {lengths}")
        fails += 1
    if wrapped_count == 0:
        print("  [FAIL] eight_pickups: expected at least one loop playhead wrap between snapshots")
        fails += 1

    # =========================================================================
    # CHECK 3: Overdub Audio Proof on BOTH T1 and T2 (440 Hz + 1760 Hz)
    # =========================================================================
    st3, _, wav3 = results["overdub_audio"]
    if st3["dub_tok"] != 0xFF:
        print(f"  [FAIL] overdub_audio: 'P{st3['dub_tok']+1} DUB ABORTED' fired!")
        fails += 1
    if st3["tempo"] != 2880:
        print(f"  [FAIL] overdub_audio: tempo moved to {st3['tempo']}")
        fails += 1
    for name, w0, w1 in [("T1", 3250, 4450), ("T2", 7450, 8850)]:
        seg, sr3 = read_main_lr_window(wav3, s3_end_ms, w0, w1)
        m440 = goertzel_mag(seg, 440.0, sr3)
        m1760 = goertzel_mag(seg, 1760.0, sr3)
        m_ctrl = max(goertzel_mag(seg, f, sr3) for f in (660.0, 1100.0, 1500.0))
        print(f"  [odub] {name} playback ({w0}..{w1}ms, silent input): "
              f"440Hz={m440:.4f} ({m440/max(m_ctrl,1e-6):.1f}x), "
              f"1760Hz={m1760:.4f} ({m1760/max(m_ctrl,1e-6):.1f}x), ctrl={m_ctrl:.5f}")
        if m440 < 0.004 or m440 / max(m_ctrl, 1e-6) < 5.0:
            print(f"  [FAIL] overdub_audio: {name} missing original 440 Hz layer")
            fails += 1
        if m1760 < 0.004 or m1760 / max(m_ctrl, 1e-6) < 5.0:
            print(f"  [FAIL] overdub_audio: {name} missing overdubbed 1760 Hz layer")
            fails += 1

    # =========================================================================
    # CHECK 4: Live BRAIN Toggle in BOTH Directions (OFF -> ON and ON -> OFF)
    # =========================================================================
    st4_pre, _, _ = results["toggle_off_pre"]
    st4_post, _, _ = results["toggle_off_post"]
    st4_off, _, _ = results["toggle_on_off"]
    print(f"  [togl] OFF->ON before next event: tempo={st4_pre['tempo']}, master_trk={st4_pre['master_trk']}, master_len={st4_pre['master_len']}")
    print(f"  [togl] OFF->ON after  next event: tempo={st4_post['tempo']}, master_trk={st4_post['master_trk']}, master_len={st4_post['master_len']}, T3_len={st4_post['tracks'][2]['rlen']}")
    print(f"  [togl] ON->OFF after  next take : tempo={st4_off['tempo']}, master_trk={st4_off['master_trk']}, master_len={st4_off['master_len']}, T3_len={st4_off['tracks'][2]['rlen']}")
    if st4_pre["master_trk"] != 0 or st4_pre["tempo"] == 2880:
        print("  [FAIL] toggle_off_pre: expected stock Master T1 & hijacked tempo before next event")
        fails += 1
    if st4_post["master_trk"] != -1 or st4_post["master_len"] != 0:
        print(f"  [FAIL] toggle_off_post: expected master_trk=-1, len=0 after next event (got {st4_post['master_trk']}, {st4_post['master_len']})")
        fails += 1
    if st4_post["tempo"] != st4_pre["tempo"]:
        print(f"  [FAIL] toggle_off_post: tempo changed after flipping ON ({st4_pre['tempo']} -> {st4_post['tempo']})")
        fails += 1
    t3_exp = int(950 * 44.1)
    if abs(st4_post["tracks"][2]["rlen"] - t3_exp) / t3_exp > 0.15:
        print(f"  [FAIL] toggle_off_post: T3 length {st4_post['tracks'][2]['rlen']} not independent (~{t3_exp})")
        fails += 1
    if st4_off["master_trk"] != 2 or st4_off["master_len"] < 30000 or st4_off["tempo"] == 2880:
        print(f"  [FAIL] toggle_on_off: expected stock Master T3 crowning + tempo hijack restored when flipped OFF")
        fails += 1

    # =========================================================================
    # CHECK 5: Tempo Change (120 -> 144 BPM = 1.20x) + TSTR ON/OFF + Resume
    # =========================================================================
    st5_on_a, _, _ = results["tempo_tson_a"]
    st5_on_b, _, _ = results["tempo_tson_b"]
    st5_on_r, _, _ = results["tempo_tson_res"]
    st5_off_a, _, _ = results["tempo_tsoff_a"]
    st5_off_b, _, _ = results["tempo_tsoff_b"]
    rlen5 = st5_on_a["tracks"][0]["rlen"]
    dt5_1x = int(round(400 * SR / 1000.0))  # 17,640 samples at 1.00x
    adv_on = (st5_on_b["tracks"][0]["ph"] - st5_on_a["tracks"][0]["ph"]) % max(1, rlen5)
    adv_off = (st5_off_b["tracks"][0]["ph"] - st5_off_a["tracks"][0]["ph"]) % max(1, rlen5)
    ratio_on = adv_on / dt5_1x
    ratio_off = adv_off / dt5_1x
    ts_on_byp = st5_on_b["tracks"][0]["ts_bypass"]
    ts_on_grn = st5_on_b["tracks"][0]["ts_grain"]
    ts_off_byp = st5_off_b["tracks"][0]["ts_bypass"]
    ts_off_grn = st5_off_b["tracks"][0]["ts_grain"]
    print(f"  [bpm ] 120->144 BPM (TSTR ON) : tempo={st5_on_a['tempo']} ({st5_on_a['tempo']/24:.2f} BPM), "
          f"slot_ts={st5_on_a['tracks'][0]['slot_ts']}, voice_ts_bypass={ts_on_byp}, grain={ts_on_grn:#x}, "
          f"rate={ratio_on:.3f}x ({adv_on} smp/400ms), resume_tempo={st5_on_r['tempo']} ({st5_on_r['tempo']/24:.2f} BPM)")
    print(f"  [bpm ] 120->144 BPM (TSTR OFF): tempo={st5_off_b['tempo']} ({st5_off_b['tempo']/24:.2f} BPM), "
          f"slot_ts={st5_off_b['tracks'][0]['slot_ts']}, voice_ts_bypass={ts_off_byp}, grain={ts_off_grn:#x}, "
          f"rate={ratio_off:.3f}x ({adv_off} smp/400ms)")
    if st5_on_a["tempo"] != 3456:
        print(f"  [FAIL] tempo_change: expected Master Tempo 3456 (144.00 BPM), got {st5_on_a['tempo']}")
        fails += 1
    if not (1.12 <= ratio_on <= 1.28) or ts_on_byp != 0 or ts_on_grn == 0:
        print(f"  [FAIL] tempo_change: TSTR ON did not timestretch at 1.20x (rate={ratio_on:.3f}x, bypass={ts_on_byp}, grain={ts_on_grn:#x})")
        fails += 1
    if st5_on_r["tempo"] != 3456:
        print(f"  [FAIL] tempo_change: Pickup resume reverted tempo from 3456 to {st5_on_r['tempo']}")
        fails += 1
    if not (1.12 <= ratio_off <= 1.28) or ts_off_byp != 1 or ts_off_grn != 0:
        print(f"  [FAIL] tempo_change: TSTR OFF did not switch to repitch bypass (rate={ratio_off:.3f}x, bypass={ts_off_byp}, grain={ts_off_grn:#x})")
        fails += 1
    if st5_off_b["tempo"] != 3456:
        print(f"  [FAIL] tempo_change: TSTR OFF resume reverted tempo from 3456 to {st5_off_b['tempo']}")
        fails += 1

    if fails:
        sys.exit(f"  [FAIL] verify_masterless_pickup: {fails} failure(s)")
    print("  [PASS] verify_masterless_pickup: 8-track audio+wrap, T1/T2 overdub audio, live toggle both ways, BPM+TSTR ON/OFF+resume")
    return 0


if __name__ == "__main__":
    sys.exit(main())
