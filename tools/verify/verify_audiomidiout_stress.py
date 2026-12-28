#!/usr/bin/env python3
"""AUDIOMIDIOUT's MIDI DEST under load, under the ColdFire port: the sequencer playing four tracks at 300 BPM
while MIDI DEST cycles DIN, USB and BOTH, tracks mute, unmute and solo and program changes move the pattern,
with a host reading USB MIDI (USB in the remix) through the bench.

    python3 tools/verify/verify_audiomidiout_stress.py REMIX [--project DIR] [--seconds S] [--seed N]

Not one of the module's gates (a run takes minutes): run it by hand after a change to amo.s's note path, after
`make bus REMIX=...` (audiomidiout-usb covers USB MIDI and USB MIDI TRACKS; audiomidiout DIN alone).

The project (--project, OT_PROJECT or ~/.octabam_project; tools/hw/ot_fresh.py makes one) is staged with bank A
patterns 1-4 on Parts 1-4, trigs on T1-T4 (T1 on every step, so a START often closes the note before it; T2 every
second step; T3 and T4 every fourth), 300 BPM, and an audiomidi.work that sets T1-T4 to channels 12-15 in those
four patterns. One boot on the MKII panel; with USB, the bench enumerates and a reader takes every EP2 IN transfer
for the whole run, so USB MIDI's encoder and its completions run as with a computer attached.

  play     PLAY: the sequencer runs and this module's notes arrive on DIN (and on USB MIDI)
  churn    S seconds (default 20) in 10 ms runs: every 20 ms one track's MIDI DEST in the playing pattern steps
           BOTH -> DIN -> USB -> BOTH, every ~150 ms a track's mute toggles, now and then a solo, every
           ~700 ms a program change on DIN MIDI IN (channel 1) queues another of the four patterns
  phase    every track DIN, then USB, then BOTH, each for 2 s of playing between STOP and PLAY: with DIN no
           note-on of this module on USB MIDI, with USB none on DIN (without USB in the remix: none anywhere,
           counted in amo_dbg+44), with BOTH the same note-ons on both outputs
  pairs    over the whole run, on each output and per channel and note: note-on and note-off alternate (no
           second note-on before the note-off, no note-off with no note-on), and nothing is on at the end: no
           stuck note, no note-off sent where its note-on did not go
  intact   nothing dropped (amo_dbg+24, usbmidi_tx_drops), the port answers, the sequencer played every phase

SKIPs without the port, the module or a project.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import pathlib
import random
import re
import shutil
import struct
import sys
import threading
import zlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools")); import toolpath  # noqa: E402,F401
from remix import registry  # noqa: E402
import ot_project as otp  # noqa: E402
import usb_host  # noqa: E402
import midi_fixture  # noqa: E402


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


amo = _load("verify_audiomidiout", ROOT / "tools/verify/verify_audiomidiout.py")
vs = _load("verify_set", ROOT / "tools/verify/verify_set.py")

OUT = ROOT / "out/audiomidiout_stress"
NPAT = 4                                    # bank A patterns 1-4
TRACKS = 4                                  # T1-T4
CH0 = 11                                    # T1-T4 on channels 12-15 (0-based 11-14): clear of the trig channels
NOTE = 60                                   # PTCH 0
STEPS = {0: range(1, 17), 1: range(1, 17, 2), 2: range(1, 17, 4), 3: range(3, 17, 4)}
PLAY_KEY = (0x25, 0)                        # PLAY and STOP as the panel scanner reports them (panel_server.py)
STOP_KEY = (0x24, 7)


def fixture(src, dest):
    """The staged project: patterns, trigs, tempo and audiomidi.work as the docstring says."""
    shutil.copytree(src, dest)
    for f in list(dest.iterdir()):
        if f.name.lower().startswith("audiomidi."):
            f.unlink()

    def mut(d):
        ptrns = [m.start() for m in re.finditer(rb"PTRN", d)]
        for i in range(NPAT):
            d[ptrns[i + 1] - 5] = i % 4         # pattern i plays Part i
            for t, steps in STEPS.items():
                for step in steps:
                    d[otp.trac_off(i, t) + 7 - (step - 1) // 8] |= 1 << ((step - 1) % 8)
    otp._bank_write(dest, 1, mut, guard=False)
    otp.set_tempo(dest, 300)
    table = bytearray(2048)
    for i in range(NPAT):
        for t in range(TRACKS):
            table[i * 8 + t] = CH0 + t + 1
    (dest / "audiomidi.work").write_bytes(struct.pack(">4sIII", b"AMOW", 1, 2048, zlib.crc32(table)) + table)
    return table


def usb_notes(packets):
    """(kind, channel 1-16, note) of the note packets among USB-MIDI event packets (cable, CIN; 3 bytes)."""
    out = []
    for pk in packets:
        if len(pk) == 4 and pk[0] & 15 in (8, 9):
            st, n, v = pk[1], pk[2], pk[3]
            out.append(("on" if st & 0xf0 == 0x90 and v else "off", (st & 15) + 1, n))
    return out


def pairs(events, channels):
    """On one output: (problems, still on at the end). Per (channel, note) of this module's channels a note-on
    must find the note off, and a note-off must find it on."""
    on, bad = {}, []
    for i, (kind, ch, n) in enumerate(events):
        if ch not in channels:
            continue
        k = (ch, n)
        if kind == "on":
            if on.get(k):
                bad.append((i, "second note-on before the note-off", ch, n))
            on[k] = True
        else:
            if not on.get(k):
                bad.append((i, "note-off with no note-on", ch, n))
            on[k] = False
    return bad, sorted(k for k, v in on.items() if v)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("remix", nargs="?", default=os.environ.get("REMIX"))
    ap.add_argument("--project", default=os.environ.get("OT_PROJECT", ""))
    ap.add_argument("--seconds", type=float, default=20.0)
    ap.add_argument("--seed", type=int, default=20261221)
    a = ap.parse_args()
    if not a.remix:
        sys.exit("verify_audiomidiout_stress: a REMIX")
    mods = registry.remix(a.remix).modules
    if "AUDIOMIDIOUT" not in mods:
        print(f"  [ -- ] verify_audiomidiout_stress: {a.remix} carries no AUDIOMIDIOUT")
        return 0
    if not amo.EMU.is_file():
        print("  [SKIP] verify_audiomidiout_stress: no port binary (make emu-cf)")
        return 0
    if not a.project:
        pf = pathlib.Path.home() / ".octabam_project"
        a.project = pf.read_text().strip() if pf.is_file() else ""
    if not a.project:
        print("  [SKIP] verify_audiomidiout_stress: needs a project (--project, OT_PROJECT or ~/.octabam_project)")
        return 0
    sym = amo.symbols()
    has_usb = "USB" in mods
    if "amo_tab" not in sym or ("usbmidi_up" in sym) != has_usb:
        print(f"  [FAIL] verify_audiomidiout_stress: out/mainos_bus.bin is not {a.remix}'s (make bus REMIX={a.remix})")
        return 1
    TAB, DBG = sym["amo_tab"], sym["amo_dbg"]
    rng = random.Random(a.seed)
    fails = []

    def check(what, ok, detail=""):
        print(f"  [{'PASS' if ok else 'FAIL'}] {what}{'  ' + detail if detail else ''}", flush=True)
        if not ok:
            fails.append(what)

    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    proj = OUT / "src/project"
    table = fixture(pathlib.Path(a.project).expanduser(), proj)
    card = OUT / "card.img"
    vs.stage(proj, vs.part_of(proj, 1, 1), "OCTABAM", "STRESS", OUT / "tree", 64, 1, card)
    shutil.copy2(amo.IMAGE, OUT / "image.bin")
    sock = f"/tmp/ot-amo-stress-{os.getpid()}.sock"
    argv = ["--image", OUT / "image.bin", "--card", card, "--mount", "--set", "OCTABAM", "--project", "STRESS",
            "--internal-clock", "--load-ms", "90000", "--interactive", "--frame", "--mkii", "--main-level", "off"]
    if has_usb:
        argv += ["--usb-host", sock]
    p = amo.Port(argv, OUT / "port.txt")
    clock = {"ms": 0.0, "phase": "boot"}
    usb_pk = []                                 # (port ms, phase, packet) of every EP2 IN packet
    din_ev = []                                 # (port ms, phase, (kind, channel, note)) as decoded
    bench, reader = None, None
    stop = threading.Event()
    channels = set(range(CH0 + 1, CH0 + 1 + TRACKS))
    n_din = 0

    def run(ms):
        clock["ms"] = p.ms
        p.run(ms)

    def drain():
        nonlocal n_din
        p.drain()
        got = midi_fixture.notes(bytes(b for _, b in p.midi))
        for kind, ch, n, _v in got[n_din:]:
            din_ev.append((p.ms, clock["phase"], (kind, ch, n)))
        n_din = len(got)

    def key(row_bit, down):
        row, bit = row_bit
        p.cmd(f"key {row:#x} {(1 << bit) if down else 0:#x}")

    def tap(row_bit):
        key(row_bit, True); run(50); key(row_bit, False); run(50)

    def slot(t):
        return TAB + (p.peek(amo.PLAY_BANK, 1)[0] * 16 + p.peek(amo.PLAY_PTN, 1)[0]) * 8 + t

    def set_all(dest):
        for i in range(NPAT):
            p.poke(TAB + i * 8, [dest << 6 | (CH0 + t + 1) for t in range(TRACKS)])

    def din_in(phase):
        return [e for _, ph, e in din_ev if ph == phase]

    def usb_in(phase):
        return usb_notes([pk for _, ph, pk in usb_pk if ph == phase])

    try:
        run(3000)
        p.press("no", 300)
        if has_usb:
            res = {}

            def enum():
                res["b"] = usb_host.Bench(sock, timeout=120.0)
                usb_host.enumerate_device(res["b"], hs=True)
            th = threading.Thread(target=enum)
            th.start()
            while th.is_alive():
                run(50); th.join(0.01)
            bench = res.get("b")
            check(f"play: the bench enumerated the device and USB MIDI is up (usbmidi_up "
                  f"{p.peek(sym['usbmidi_up'], 1)[0]})", bench is not None and p.peek(sym["usbmidi_up"], 1)[0] == 1)

            def read():
                while not stop.is_set():
                    try:
                        data = bench.ep_in(2, 512, timeout=3600)
                    except Exception:  # noqa: BLE001 -- the socket closed at the end, or the port quit
                        return
                    for i in range(0, len(data) - 3, 4):
                        usb_pk.append((clock["ms"], clock["phase"], data[i:i + 4]))
            reader = threading.Thread(target=read, daemon=True)
            reader.start()
        got = p.peek(TAB, NPAT * 8)
        check("play: amo_tab holds the staged channels after the load", got == bytes(table[:NPAT * 8]))
        mw0 = p.long(amo.MUTE_WORD)

        # ---- play -----------------------------------------------------------------------------------------
        clock["phase"] = "play"
        tap(PLAY_KEY)
        starts0 = p.long(DBG + 4)
        for _ in range(150):
            run(10); drain()
        d, u = din_in("play"), usb_in("play")
        check(f"play: the sequencer runs ({p.long(DBG + 4) - starts0} STARTs) and this module's notes arrive: DIN "
              f"{sum(e[0] == 'on' and e[1] in channels for e in d)} note-ons"
              + (f", USB MIDI {sum(e[0] == 'on' and e[1] in channels for e in u)}" if has_usb else ""),
              p.long(DBG + 4) - starts0 > 20 and any(e[1] in channels for e in d)
              and (not has_usb or any(e[1] in channels for e in u)))

        # ---- churn ----------------------------------------------------------------------------------------
        clock["phase"] = "churn"
        n_dest = n_mute = n_solo = n_pc = 0
        ptns = set()
        mw = mw0
        t_end = p.ms + a.seconds * 1000
        tick = 0
        while p.ms < t_end:
            run(10)
            tick += 1
            if tick % 2 == 0:                   # every 20 ms: one track's MIDI DEST steps on
                t = rng.randrange(TRACKS)
                at = slot(t)
                b = p.peek(at, 1)[0]
                p.poke(at, [((b >> 6) + 1) % 3 << 6 | (b & 0x3f)])
                n_dest += 1
            if rng.random() < 10 / 150:         # ~every 150 ms: a mute toggles
                mw ^= 1 << (8 + rng.randrange(TRACKS))
                p.poke(amo.MUTE_WORD, struct.pack(">I", mw))
                n_mute += 1
            if rng.random() < 10 / 2000:        # ~every 2 s: a solo on or off
                mw ^= 1 << rng.randrange(TRACKS)
                p.poke(amo.MUTE_WORD, struct.pack(">I", mw))
                n_solo += 1
            if rng.random() < 10 / 700:         # ~every 700 ms: a program change queues another pattern
                p.cmd(f"midi c0 {rng.randrange(NPAT):02x}")
                n_pc += 1
            ptns.add(p.peek(amo.PLAY_PTN, 1)[0])
            drain()
        p.poke(amo.MUTE_WORD, struct.pack(">I", mw0))
        d, u = din_in("churn"), usb_in("churn")
        check(f"churn: {a.seconds:.0f} s, {n_dest} MIDI DEST steps, {n_mute} mute and {n_solo} solo toggles, {n_pc} "
              f"program changes, patterns played {sorted(x + 1 for x in ptns)}; DIN {len(d)} note events"
              + (f", USB MIDI {sum(e[1] in channels for e in u)}" if has_usb else ""),
              len(ptns) > 1 and len(d) > 0 and (not has_usb or len(u) > 0))

        # ---- phase ----------------------------------------------------------------------------------------
        for dest, name in ((1, "DIN"), (2, "USB"), (0, "BOTH")):
            clock["phase"] = "gap"
            tap(STOP_KEY)
            for _ in range(40):
                run(10); drain()                # every gate runs out, USB MIDI's last transfers arrive
            set_all(dest)
            lost0 = p.long(DBG + 44)
            starts0 = p.long(DBG + 4)
            clock["phase"] = name
            tap(PLAY_KEY)
            for _ in range(200):
                run(10); drain()
            starts = p.long(DBG + 4) - starts0
            clock["phase"] = "gap"
            tap(STOP_KEY)
            for _ in range(40):
                run(10); drain()
            on_d = [e for e in din_in(name) if e[0] == "on" and e[1] in channels]
            on_u = [e for e in usb_in(name) if e[0] == "on" and e[1] in channels]
            lost = p.long(DBG + 44) - lost0
            if dest == 1:
                ok = len(on_d) > 0 and on_u == []
            elif dest == 2:
                ok = on_d == [] and (len(on_u) > 0 if has_usb else lost > 0)
            else:
                ok = len(on_d) > 0 and (sorted(on_u) == sorted(on_d) if has_usb else True)
            check(f"phase: every track {name}, {starts} STARTs: note-ons on DIN {len(on_d)}"
                  + (f", on USB MIDI {len(on_u)}" if has_usb else f", USB only and not sent {lost}"), ok and starts > 20)

        # ---- pairs ----------------------------------------------------------------------------------------
        clock["phase"] = "end"
        for _ in range(50):
            run(10); drain()
        bad, stuck = pairs([e for _, _, e in din_ev], channels)
        n_on = sum(e[0] == "on" and e[1] in channels for _, _, e in din_ev)
        check(f"pairs: DIN, {n_on} note-ons: every note-off follows its note-on, none left on ({bad[:3]}, stuck "
              f"{stuck})", not bad and not stuck and n_on > 0)
        if has_usb:
            stop.set()
            for _ in range(20):
                run(10)
            ev = usb_notes([pk for _, _, pk in usb_pk])
            bad, stuck = pairs(ev, channels)
            n_on = sum(e[0] == "on" and e[1] in channels for e in ev)
            check(f"pairs: USB MIDI, {n_on} note-ons: every note-off follows its note-on, none left on ({bad[:3]}, "
                  f"stuck {stuck})", not bad and not stuck and n_on > 0)

        # ---- intact ---------------------------------------------------------------------------------------
        dbg = [p.long(DBG + 4 * i) for i in range(12)]
        drops = p.long(sym["usbmidi_tx_drops"]) if has_usb else 0
        check(f"intact: nothing dropped (ring {dbg[6]}, USB MIDI {drops}); amo_dbg {dbg}; the port answers "
              f"(t = {p.ms / 1000:.1f} s)", dbg[6] == 0 and drops == 0 and dbg[1] > 0)
    finally:
        stop.set()
        if bench is not None:
            try:
                bench.sock.close()
            except OSError:
                pass
        p.quit()
    print(f"verify_audiomidiout_stress: {len(fails)} failure(s)" + (": " + "; ".join(fails) if fails else ""))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
