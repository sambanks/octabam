#!/usr/bin/env python3
"""LFO PHASE SMOOTH in a built image, under the ColdFire port.

    python3 tools/verify/verify_lfo_phase_smooth.py REMIX

Builds the remix, makes the image's own empty project (ot_fresh) and boots
it. Every value is track 1's, bank A Part 1 (context 0).

1. The engines (the sequencer on the internal clock, 120 BPM): lps_tab is
   poked as the page would write it; the display tick must copy it into
   the engines' tables (lps_phs, lps_m, lps_sh: SMT's glide table and, on
   the MIDI tracks, SMT less 8 x log2 of the two engines' rates, 31 at
   120 BPM). Audio LFO 1 at PHS 32, LFO 2 at 0 and LFO 3 at 96, MIDI LFO 1
   at PHS 64, all on TRI, at DEP 127 in the project: at six reads over a cycle (the phase poked a
   sixth on each time) each LFO's handler output (+4) is stock TRI at its
   record's phase (+0) plus PHS x 0x10000, the engine's phase untouched.
   Then SMT 64 on audio LFO 1 and SMT 72 on MIDI LFO 1: over 330 frames from 100 after the poke
   every value the engines glide (lps_y) is the model's step from the one
   before toward the waveform's value that pass (+8 audio, +4 MIDI), and a
   MIDI pass comes every 14 to 15 frames (96 a quarter note).
2. The page (timed panel scripts): LFO, LFO again on track 1 opens the
   window (lps_win), in audio and in MIDI mode; A +32, D +64, F +10 (audio)
   and B +5, E +3 (MIDI) land in the Part's bytes and the engines' tables;
   LFO a third time closes it, and stock's LFO page is back.
3. lfophs.work (STORE client 16): A +32, then SAVE PROJECT: lfophs.work and
   lfophs.strd hold 'LFPS' version 2, 12288 bytes (the Parts, then their
   saved copies), their CRC-32 and the value; the saved card booted again
   has it back. The same turn with no save writes no file; with LFO pressed
   again after it (the page closed) lfophs.work is written, and the card
   booted again has the value back. A version 1 file (the Parts alone)
   loads with each saved copy the same as its Part.
4. The saved Part, through stock's own entries (called on the loaded
   project): Part Save of Part 1 copies context 0's values into lps_sav;
   values changed, Part Reload puts the saved ones back. Part 1 copied, an
   undo snapshot of Part 2 and a paste into it: Part 2 has Part 1's values;
   the undo buffer stored back into Part 2 gives it its own again. Part
   Clear sets Part 1 and its saved copy to 0. Part 2 (context 1) is left
   alone by all but the paste.
5. SAVE CUR BANK and RELOAD CUR BANK (the PROJECT menu, bank 1): Part 1
   of banks 1 and 2 poked, bank 1 saved, both poked again, bank 1
   reloaded: bank 1's Part 1 is back as stored,
   bank 2's keeps its new values, and lfophs.work and lfophs.strd on the
   card say the same.

What it cannot see: the LFO as heard, the MIDI bytes the glide sends, and the
page as drawn (tools/site/capture_manual.py lfo-phase-smooth draws it).
"""
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools/verify"))
sys.path.insert(0, str(ROOT / "tools/emu"))
from remix import registry  # noqa: E402
import emu_card  # noqa: E402
import page_port as vt  # noqa: E402
sys.path.insert(0, str(ROOT / "tools/hw"))
import ot_project as otp  # noqa: E402
from verify_lfo_phase_smooth_unit import glide, glide_table, s32  # noqa: E402

EMU = ROOT / "out/emu/ot_emu"
OUT = ROOT / "out/lfo-phase-smooth"
PROJECT = "LPS"
LFO = 0x24
AUDIO_REC, MIDI_REC = 0x800010E8, 0x46C770E0      # 28-byte records, index 3 x track + LFO
TEMPO24 = 2880
FAILS = 0


def check(name, ok, detail=""):
    global FAILS
    FAILS += not ok
    print(f"  [{'PASS' if ok else 'FAIL'}] lfo-phase-smooth: {name}" + (f": {detail}" if detail else ""))


def tri(p):
    """Stock TRI (0x4000385c)."""
    if p <= 0x1FFFFF:
        return s32(p << 2)
    if p > 0x5FFFFF:
        return s32((p << 2) + 0xFE000000)
    return s32((0x400000 - p) << 2)


def midi_off(t24):
    """page.c midi_off: 8 x log2(2756.25 x 15 / tempo24), as page.c's lg8 rounds it."""
    def lg8(x):
        n, f = 16, 0
        while x >= 0x20000:
            x >>= 1
            n += 1
        while x < 0x10000:
            x <<= 1
            n -= 1
        for t in (68438, 74632, 81386, 88752, 96785, 105545, 115098, 125515):
            f += x >= t
        return 8 * n + f
    return lg8(41344) - lg8(t24)


def pokes(at, values):
    return ";".join(f"{at + i:#x}={b}" for i, b in enumerate(values))


def emu(image, card, *args, log):
    cmd = [str(EMU), "--image", str(image), "--card", str(card), "--set", "OCTABAM", "--project", PROJECT,
           "--load-ms", "90000", "--mkii", *map(str, args)]
    with open(log, "w") as f:
        return subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, timeout=1800).returncode


def engines(image, card, sym):
    d = OUT / "engine"
    d.mkdir()
    tab = sym["lps_tab"]
    phs = {0: 32, 1: 0, 2: 96}
    seed = {tab + 2 * lfo: v for lfo, v in phs.items()}
    seed[tab + 48] = 64                                  # MIDI T1 LFO 1
    steps = ["--step", "-:poke:" + ";".join(f"{a:#x}={v}" for a, v in seed.items())]
    reads = []
    g_end = 1440
    for i in range(6):
        at = 200 + 120 * i
        phase = (0x800000 * i) // 6 + 0x1234
        poke = [pokes(AUDIO_REC + 28 * lfo, phase.to_bytes(4, "big")) for lfo in range(3)]
        poke += [pokes(MIDI_REC, phase.to_bytes(4, "big"))]
        steps += ["--step", f"{at}:poke:" + ";".join(poke)]
        steps += ["--step", f"{at + 40}:dump:{AUDIO_REC:#x},{3 * 28}={d}/a{i}",
                  "--step", f"{at + 40}:dump:{MIDI_REC:#x},28={d}/m{i}"]
        reads.append(i)
    # SMT: audio LFO 1 at 64, MIDI LFO 1 at 72; every frame for 330, from 100 on (the display tick has
    # copied the tables by then)
    g = 1000
    steps += ["--step", f"{g}:poke:{tab + 1:#x}=64;{tab + 49:#x}=72"]
    steps += ["--step", f"{g + 420}:dump:{sym['lps_m']:#x},96={d}/m",
              "--step", f"{g + 420}:dump:{sym['lps_sh']:#x},48={d}/sh",
              "--step", f"{g + 420}:dump:{sym['lps_phs']:#x},48={d}/phs"]
    for f in range(g + 100, g + 430):
        steps += ["--step", f"{f}:dump:{AUDIO_REC + 8:#x},4={d}/av{f}",
                  "--step", f"{f}:dump:{sym['lps_y']:#x},4={d}/ay{f}",
                  "--step", f"{f}:dump:{MIDI_REC + 4:#x},4={d}/mv{f}",
                  "--step", f"{f}:dump:{sym['lps_y'] + 96:#x},4={d}/my{f}"]
    rc = emu(image, card, "--sequencer", "--internal-clock", "--frames", g_end, *steps, log=d / "log")
    check("the engine run", rc == 0, f"exited {rc}")

    # the tables the tick copied
    table = glide_table()
    m = struct.unpack(">48H", (d / "m").read_bytes())
    sh = (d / "sh").read_bytes()
    ph = (d / "phs").read_bytes()
    off = midi_off(TEMPO24)
    want_a, want_m = table[64 - 1], table[72 - off - 1]
    check("the tick: PHS of each LFO in the engines' table", list(ph[:3]) == [32, 0, 96] and ph[24] == 64,
          f"{list(ph[:3])}, MIDI {ph[24]}")
    check(f"the tick: SMT 64 audio, SMT 72 MIDI (less {off} at 120 BPM) as GLIDE's entries",
          (m[0], sh[0]) == want_a and (m[24], sh[24]) == want_m and m[1] == m[2] == m[25] == 0,
          f"audio {(m[0], sh[0])}/{want_a}, MIDI {(m[24], sh[24])}/{want_m}")
    check("MIDI SMT offset at 120 BPM is 31", off == 31, str(off))

    # PHS: the handler's output at the record's phase plus PHS
    bad = []
    for i in reads:
        a = d / f"a{i}"
        mm = d / f"m{i}"
        if not a.is_file() or not mm.is_file():
            bad.append(f"read {i}: no dump")
            continue
        recs = [struct.unpack(">Ii", a.read_bytes()[28 * lfo:28 * lfo + 8]) for lfo in range(3)]
        for lfo, (p, v) in enumerate(recs):
            if v != tri((p + (phs[lfo] << 16)) & 0x7FFFFF):
                bad.append(f"read {i} audio LFO {lfo + 1}: phase {p:#x} value {v:#x}")
        p, v = struct.unpack(">Ii", mm.read_bytes()[:8])
        if v != tri((p + (64 << 16)) & 0x7FFFFF):
            bad.append(f"read {i} MIDI LFO 1: phase {p:#x} value {v:#x}")
    check("PHS: each waveform read PHS/128 of a cycle on, audio (32, 0, 96) and MIDI (64), six reads", not bad,
          "; ".join(bad[:4]))

    # SMT: each pass the model's step
    def series(prefix):
        out = []
        for f in range(g + 100, g + 430):
            v, y = d / f"{prefix}v{f}", d / f"{prefix}y{f}"
            if v.is_file() and y.is_file():
                out.append((struct.unpack(">i", v.read_bytes())[0], struct.unpack(">i", y.read_bytes())[0]))
        return out
    a = series("a")
    bad = sum(y != glide(y0, v, *want_a) for (_v0, y0), (v, y) in zip(a, a[1:]))
    moved = sum(y0 != y for (_v0, y0), (_v, y) in zip(a, a[1:]))
    check("SMT 64, audio: every frame one pass of the model's glide toward the waveform", len(a) == 330 and
          bad == 0 and moved > 250 and any(abs((y >> 6) - v) > 0x10000 for v, y in a),
          f"{len(a)} frames, {bad} off the model, {moved} moved")
    mi = series("m")
    passes = [k for k in range(1, len(mi)) if mi[k][1] != mi[k - 1][1]]
    bad = sum(mi[k][1] != glide(mi[k - 1][1], mi[k][0], *want_m) for k in passes)
    gaps = [b - a for a, b in zip(passes, passes[1:])]
    check("SMT 72, MIDI: each pass the model's glide; a pass every 14 to 15 frames", len(mi) == 330 and
          bad == 0 and len(passes) > 20 and gaps and min(gaps) >= 14 and max(gaps) <= 15,
          f"{len(passes)} passes, {bad} off the model, gaps {sorted(set(gaps))}")


def page_runs(image, card, sym):
    d = OUT / "page"
    d.mkdir()
    lfo2 = vt.tap(2200, LFO) + vt.tap(2700, LFO)
    runs = {
        "audio": (False, lfo2 + [(3200, "enc 0 32"), (3500, "enc 3 64"), (3800, "enc 5 10"), (4600, "key 0x32 up")]),
        "midi": (True, lfo2 + [(3200, "enc 1 5"), (3500, "enc 4 3"), (4300, "key 0x32 up")]),
        "close": (False, lfo2 + vt.tap(3300, LFO) + [(4100, "key 0x32 up")]),
    }

    def run(name):
        midi, lines = runs[name]
        script = d / f"{name}.script"
        vt.page_script(script, lines, midi=midi)
        dumps = [f"{sym['lps_tab']:#x},96={d}/{name}.tab", f"{sym['lps_win']:#x},4={d}/{name}.win",
                 f"{sym['lps_phs']:#x},48={d}/{name}.phs", f"{sym['lps_m']:#x},96={d}/{name}.m",
                 f"0x460d1684,4={d}/{name}.page"]
        return emu(image, card, "--live-script", script, "--mem-dump", ";".join(dumps),
                   log=d / f"{name}.log")

    with ThreadPoolExecutor(3) as pool:
        rcs = dict(zip(runs, pool.map(run, runs)))
    for name, rc in rcs.items():
        check(f"page run {name}", rc == 0 and "ended on quit" in (d / f"{name}.log").read_text(), f"exited {rc}")
    rd = {name: {k: (d / f"{name}.{k}").read_bytes() if (d / f"{name}.{k}").is_file() else b""
                 for k in ("tab", "win", "phs", "m", "page")} for name in runs}
    table = glide_table()
    a = rd["audio"]
    check("audio: LFO, LFO again opens the window", a["win"] not in (b"", bytes(4)) and a["page"] == bytes([0, 0, 0, 1]))
    check("audio: A +32, D +64, F +10 are PHS1 32, SMT1 64, SMT3 10 of the Part", list(a["tab"][:6]) == [32, 64, 0, 0, 0, 10],
          str(list(a["tab"][:6])))
    m = struct.unpack(">48H", a["m"]) if len(a["m"]) == 96 else (0,) * 48
    check("audio: the engines' tables follow (PHS 32, SMT 64 and 10)",
          a["phs"][:1] == bytes([32]) and m[0] == table[63][0] and m[2] == table[9][0] and m[1] == 0)
    mi = rd["midi"]
    off = midi_off(TEMPO24)
    m = struct.unpack(">48H", mi["m"]) if len(mi["m"]) == 96 else (0,) * 48
    check("MIDI: the window opens; B +5, E +3 are the MIDI track's PHS2 5, SMT2 3",
          mi["win"] not in (b"", bytes(4)) and list(mi["tab"][48:54]) == [0, 0, 5, 3, 0, 0] and not any(mi["tab"][:48]),
          str(list(mi["tab"][48:54])))
    check(f"MIDI: PHS2 5 in the engine; SMT2 3 makes no glide at 120 BPM (3 - {off} < 1)",
          len(mi["phs"]) == 48 and mi["phs"][25] == 5 and m[25] == 0)
    c = rd["close"]
    check("LFO a third time: the window closed, the LFO page shown", c["win"] == bytes(4) and c["page"] == bytes([0, 0, 0, 1]))


def persist(image, card, sym):
    d = OUT / "persist"
    d.mkdir()
    edits = vt.tap(2200, LFO) + vt.tap(2700, LFO) + [(3200, "enc 0 32")]
    save, t = [], 4000
    for key, gap in ((0x1c, 1000), (0x21, 700), (0x20, 500), (0x31, 1100), (0x31, 30000)):   # SAVE PROJECT
        save += vt.tap(t, key)
        t += 40 + gap
    save += vt.tap(t, 0x32)

    def boot(tag, img, lines, keep):
        script = d / f"{tag}.script"
        vt.page_script(script, lines, midi=False)
        args = ["--live-script", script, "--mem-dump", f"{sym['lps_tab']:#x},96={d / (tag + '.tab')}"]
        if keep:
            args += ["--card-out", d / f"{tag}.img"]
        return emu(image, img, *args, log=d / f"{tag}.log")

    closed = edits + vt.tap(3700, LFO)
    with ThreadPoolExecutor(3) as pool:
        rc = list(pool.map(lambda x: boot(*x), (("saved", card, edits + save, True),
                                                 ("unsaved", card, edits, True),
                                                 ("closed", card, closed, True))))
    check("the save, the unsaved and the closed run", rc == [0, 0, 0], str(rc))
    files = emu_card.extract_image((d / "saved.img").read_bytes()) if (d / "saved.img").is_file() else {}
    for ext in ("work", "strd"):
        f = next((v for k, v in files.items() if k.lower().endswith(f"/{PROJECT.lower()}/lfophs.{ext}")), b"")
        pay = f[16:]
        ok = (len(f) == 16 + 12288 and f[:12] == b"LFPS\0\0\0\2\0\0\x30\0"
              and struct.unpack(">I", f[12:16])[0] == zlib.crc32(pay) and pay[0] == 32 and not any(pay[1:]))
        check(f"SAVE PROJECT writes lfophs.{ext}: LFPS 2, 12288 bytes, its CRC, PHS1 32", ok,
              f"{len(f)} B {f[:16].hex()}")
    uf = emu_card.extract_image((d / "unsaved.img").read_bytes()) if (d / "unsaved.img").is_file() else {}
    check("no save, no lfophs.work", not any(k.lower().endswith("/lfophs.work") for k in uf))
    cf = emu_card.extract_image((d / "closed.img").read_bytes()) if (d / "closed.img").is_file() else {}
    f = next((v for k, v in cf.items() if k.lower().endswith(f"/{PROJECT.lower()}/lfophs.work")), b"")
    check("no save, the page closed with LFO: lfophs.work written, PHS1 32", len(f) == 16 + 12288 and f[16] == 32,
          f"{len(f)} B")
    for tag in ("saved", "closed"):
        rc = boot(f"reboot-{tag}", d / f"{tag}.img", [(2200, "key 0x32 down"), (2240, "key 0x32 up")], False)
        tab = (d / f"reboot-{tag}.tab").read_bytes() if (d / f"reboot-{tag}.tab").is_file() else b""
        check(f"the {tag} card boots with PHS1 32 again", rc == 0 and tab[:1] == bytes([32]),
              f"exited {rc}, {tab[:6].hex()}")


def parts(image, card, sym):
    d = OUT / "parts"
    d.mkdir()
    tab, sav = sym["lps_tab"], sym["lps_sav"]
    first, second, other = bytes(range(10, 70, 10)), bytes(range(1, 7)), bytes([77, 5])
    steps = []

    def step(kind, arg):
        steps.extend(["--step", f"-:{kind}:{arg}"])

    def dump(tag):
        step("dump", f"{tab:#x},192={d / (tag + '.tab')};{sav:#x},192={d / (tag + '.sav')}")

    step("poke", pokes(tab, first) + ";" + pokes(tab + 96, other))
    step("call", "0x4004a908,0")                      # Part Save, Part 1
    dump("saved")
    step("poke", pokes(tab, second))
    step("call", "0x4004aab4,0")                      # Part Reload, Part 1
    dump("reloaded")
    step("call", "0x4002932c,0")                      # Part Copy, Part 1
    step("call", "0x400292a0,0,1")                    # the undo snapshot of Part 2
    step("call", "0x40029b78,1")                      # Part Paste into Part 2
    dump("pasted")
    step("call", "0x40029a4c,0x460bf218,1")           # the undo buffer back into Part 2
    dump("undone")
    step("call", "0x4004a9d0,0")                      # Part Clear, Part 1
    dump("cleared")
    script = d / "quit.script"
    script.write_text("1500 quit\n")
    rc = emu(image, card, *steps, "--live-script", script, log=d / "log")

    def read(tag, kind):
        f = d / f"{tag}.{kind}"
        return f.read_bytes() if f.is_file() else b""

    check("the Part run", rc == 0, f"exited {rc}")
    t, v = read("saved", "tab"), read("saved", "sav")
    check("Part Save: Part 1's values in its saved copy", v[:6] == first and not any(v[6:96]), v[:6].hex())
    check("Part Save: Part 2's saved copy untouched", not any(v[96:]), v[96:98].hex())
    t = read("reloaded", "tab")
    check("Part Reload: the saved values back in Part 1", t[:6] == first, t[:6].hex())
    check("Part Reload: Part 2 untouched", t[96:98] == other, t[96:98].hex())
    t = read("pasted", "tab")
    check("Part Paste: Part 1's values in Part 2", t[96:102] == first and t[:6] == first, t[96:102].hex())
    t = read("undone", "tab")
    check("the undo of the paste: Part 2's own values back", t[96:98] == other and not any(t[98:192]),
          t[96:102].hex())
    t, v = read("cleared", "tab"), read("cleared", "sav")
    check("Part Clear: Part 1 and its saved copy at 0", len(t) == 192 and not any(t[:96]) and not any(v[:96]),
          f"{t[:6].hex()} {v[:6].hex()}")
    check("Part Clear: Part 2 untouched", t[96:98] == other, t[96:98].hex())


def banks(image, card, sym):
    d = OUT / "bank"
    d.mkdir()
    tab = sym["lps_tab"]
    stored, other, later = bytes([11, 22, 33, 44, 55, 66]), bytes([7, 8]), bytes([1, 2, 3])
    poke = lambda a, b: f"poke {pokes(tab, a)};{pokes(tab + 4 * 96, b)}"     # noqa: E731

    def menu(t, rows):                                  # PROJECT, then the row: YES, YES
        out = []
        for key, gap in [(0x1c, 1000), (0x21, 700)] + [(0x20, 300)] * rows + [(0x31, 1500), (0x31, 15000)]:
            out += vt.tap(t, key)
            t += 40 + gap
        return out, t

    lines = [(2200, poke(stored, other))]
    store, t = menu(2400, 9)                            # SAVE CUR BANK
    lines += store + [(t, poke(later, later))]
    reload, t = menu(t + 200, 10)                       # RELOAD CUR BANK
    lines += reload
    script = d / "bank.script"
    vt.page_script(script, lines, midi=False)
    rc = emu(image, card, "--live-script", script, "--mem-dump", f"{tab:#x},{8 * 96}={d / 'tab'}",
             "--card-out", d / "card.img", log=d / "log")
    t = (d / "tab").read_bytes() if (d / "tab").is_file() else b""
    check("the bank run", rc == 0, f"exited {rc}")
    check("RELOAD CUR BANK: bank 1's Part 1 as stored", t[:6] == stored, t[:6].hex())
    check("RELOAD CUR BANK: bank 2 keeps its new values", t[384:387] == later and t[387:390] == bytes(3),
          t[384:390].hex())
    files = emu_card.extract_image((d / "card.img").read_bytes()) if (d / "card.img").is_file() else {}
    for ext in ("work", "strd"):
        f = next((v for k, v in files.items() if k.lower().endswith(f"/{PROJECT.lower()}/lfophs.{ext}")), b"")
        check(f"lfophs.{ext}: bank 1's Part 1 as stored", len(f) == 16 + 12288 and f[16:22] == stored,
              f"{len(f)} B {f[16:22].hex()}")


def version1(image, sym):
    """A version 1 lfophs.work (the Parts alone): each saved copy is its Part's."""
    d = OUT / "v1"
    d.mkdir()
    project = d / "project"
    shutil.copytree(OUT / "project", project)
    pay = bytearray(6144)
    pay[0], pay[5 * 96 + 3] = 32, 9
    (project / "lfophs.work").write_bytes(struct.pack(">4sIII", b"LFPS", 1, 6144, zlib.crc32(pay)) + pay)
    img, _ = emu_card.stage_project(project, "OCTABAM", PROJECT, tree=d / "tree")
    (d / "card.img").write_bytes(img)
    script = d / "quit.script"
    script.write_text("1500 quit\n")
    rc = emu(image, d / "card.img", "--live-script", script, "--step",
             f"-:dump:{sym['lps_tab']:#x},6144={d / 'tab'};{sym['lps_sav']:#x},6144={d / 'sav'}", log=d / "log")
    tab = (d / "tab").read_bytes() if (d / "tab").is_file() else b""
    sav = (d / "sav").read_bytes() if (d / "sav").is_file() else b""
    check("a version 1 file loads, each saved copy its Part's", rc == 0 and tab == bytes(pay) and sav == tab,
          f"exited {rc}, {tab[:4].hex()} {sav[:4].hex()}")


def with_depth(project):
    """Track 1's three LFOs at DEP 127 in every Part of every bank (TRAPS trap-otemu-part): LFO REST
    rests an LFO without depth, and the page record is the Part's again every frame."""
    for bank in sorted(project.glob("bank*.work")):
        def mut(data):
            for p in range(otp.NPARTS_ALL):
                for lfo in range(3):
                    data[otp.PART_BASE + p * otp.PART_STRIDE + otp.LFO_P1_OFF + 3 + lfo] = 127
        otp._bank_write(project, int(bank.name[4:6]), mut, guard=False)


def main():
    remix = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REMIX", "lfo-phase-smooth")
    if "LFO PHASE SMOOTH" not in registry.remix(remix).modules:
        print(f"  [ -- ] verify_lfo_phase_smooth: {remix} carries no LFO PHASE SMOOTH")
        return 0
    if not EMU.is_file():
        print(f"  [SKIP] verify_lfo_phase_smooth: needs the port ({EMU.relative_to(ROOT)}, make emu-cf)")
        return 0
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    env = dict(os.environ, REMIX=remix, XBUS="1", SPEC="1")
    subprocess.run([sys.executable, "tools/build/build_bus.py"], cwd=ROOT, env=env, stdout=subprocess.DEVNULL,
                   check=True)
    image = OUT / "mainos.bin"
    shutil.copy2(ROOT / "out/mainos_bus.bin", image)
    nm = subprocess.check_output(["m68k-elf-nm", str(ROOT / "out/platform/runtime/runtime.elf")], text=True)
    sym = {n: int(a, 16) for a, n in re.findall(r"^([0-9a-f]+) [A-Za-z] (lps_\w+)$", nm, re.M)}
    project = OUT / "project"
    shutil.copytree(vt.fresh(OUT, image), project)
    with_depth(project)
    card, _ = emu_card.stage_project(project, "OCTABAM", PROJECT, tree=OUT / "tree")
    (OUT / "card.img").write_bytes(card)
    with ThreadPoolExecutor(4) as pool:
        jobs = [pool.submit(f, image, OUT / "card.img", sym) for f in (engines, page_runs, persist, parts, banks)]
        jobs.append(pool.submit(version1, image, sym))
        for j in jobs:
            j.result()
    shutil.rmtree(OUT / "tree", ignore_errors=True)
    print(f"verify_lfo_phase_smooth: {FAILS} failed checks")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
