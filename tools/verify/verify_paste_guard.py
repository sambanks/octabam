#!/usr/bin/env python3
"""HOOKS' paste guard (modules/hooks paste_guard) under the port.

Stock's copy / paste writes a track's machine byte and its signature without
asking a machine. With OCTA303, WAVE CF or SAWWW in the remix, HOOKS guards each
store and asks every machine's admit routine. The emulated unit is booted on
a fixture project (OT_PROJECT); each case pokes part 0 and stock's clipboard,
calls the stock paste routine and reads back its answer, the Part and the
popup (NOTIFY):

1. track: a whole track pasted onto T3 of a Part that holds MC_LIMIT machines
   is refused (the paste answers 0, T3 keeps no signature, the popup shows);
   beside one machine it is pasted signed.
2. mixed (OCTA303 and WAVE CF both; mixed-sw: OCTA303 and SAWWW): one of each in
   the Part, a third refused.
3. cx (CX OSC beside them): CX OSC's own limit through fm_admit, six CX OSC
   tracks and a seventh refused; five and it is pasted.
4. part: a Part whose clipboard holds three signed tracks is refused whole
   (part 0 keeps no signature); two are pasted.
5. page: a FLEX SRC page pasted onto a track whose signature's place names a
   machine, in a Part that holds MC_LIMIT machines, is refused (the track's
   machine byte is kept); beside one machine it is pasted.

Undo takes the same routines with stock's undo buffer and its own exit.
Skips without OT_PROJECT, without the port, or when the image has no paste
guard.
"""
import os
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/harness"))
from ab_fixture import prepare  # noqa: E402  (FLEX tracks, no signatures, no FX)

OUT = pathlib.Path(os.environ.get("PG_OUT", ROOT / "out/hooks/paste-guard")).resolve()
BANK_PTR = 0x46C82456
PART_OFF, PART_SIZE = 0x8ED80, 6322
CLIP = 0x460C8122                 # stock's clipboard
KIND = 0x460D0FFA                 # what the clipboard holds: 4 a whole track, 17 a Part
NOTIFY = 0x4005A2B8
MEMCPY = 0x40020898               # (dst, src, len)
TRACK_PASTE = 0x4002B988          # (pattern, track) -> 1 pasted, 0 not
PART_PASTE = 0x40029B78           # (part) -> 1 pasted, 0 not
PAGE_STORE = 0x40027E4C           # (clip, part, track, page, 0) -> 0 when nothing is stored
LIMIT = 2                         # modules/hooks MC_LIMIT (O3_MAX / WC_MAX alone)
CX_LIMIT = 6                      # modules/cxosc machine_limits.inc ML_FM_MAX
SIGS = {"o3_admit": b"TB\x01", "wc_admit": b"WV\x01", "fm_admit": b"CX\x01", "sw_admit": b"SW\x01"}


def symbols():
    nm = shutil.which("m68k-elf-nm") or "m68k-elf-nm"
    elf = os.environ.get("PG_RUNTIME_ELF", str(ROOT / "out/platform/runtime/runtime.elf"))
    out = subprocess.check_output([nm, elf], text=True)
    return {l.split()[-1]: int(l.split()[0], 16) for l in out.splitlines() if len(l.split()) == 3}


def pk(addr, data):
    return [f"{addr + i:#x}={b:#x}" for i, b in enumerate(data)]


def run(name, card, image, steps):
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    cmd = [os.environ.get("PG_EMU", str(ROOT / "out/emu/ot_emu")), "--image", str(image), "--card", str(card),
           "--set", "OCTABAM", "--project", "RIG", "--load-ms", "20000", "--dsp",
           "--sequencer", "--internal-clock", "--frames", "2", "--main-level", "64",
           "--watch-pc", f"{NOTIFY:#x}"]
    for s in steps:
        cmd += ["--step", s.replace("{d}", str(d))]
    with (d / "port.log").open("w") as log:
        subprocess.run(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=900, check=True)
    log = (d / "port.log").read_text()
    assert "ILLEGAL" not in log, f"{name}: an illegal instruction ({d / 'port.log'})"
    calls = [int(m.group(1), 16) for m in re.finditer(r"call\s*: 0x[0-9a-f]+\(\d+ args?\) returned, d0 = (0x[0-9a-f]+|0)", log)]
    hits = [l for l in log.splitlines() if l.startswith("watch-pc") and "hit(s)" in l]
    n = int(hits[0].split(":")[1].split()[0]) if hits else 0
    rd = lambda f: (d / f).read_bytes() if (d / f).exists() else b""  # noqa: E731
    return calls, n, rd


def signed(part, tracks):
    """Pokes: each (track, signature) FLEX and signed in the Part' at `part`."""
    out = []
    for t, sig in tracks:
        out += pk(part + 0x22 + t, [1]) + pk(part + 0x3C + 30 * t, sig)
    return out


def steps(pokes, call, part):
    return [f"-:poke:{';'.join(pokes)}", f"-:call:{call}", f"-:dump:{part:#x},{PART_SIZE}={{d}}/after.bin"]


def pair(name, card, image, refuse, allow, check):
    """Run a refused case and its control: the refused paste answers 0, stores nothing a check
    sees, and shows the popup; the control pastes."""
    (c_r, n_r, rd_r), (c_a, n_a, rd_a) = run(name, card, image, refuse), run(f"{name}-control", card, image, allow)
    assert c_r and c_r[-1] == 0, (name, "the refused paste did not answer 0", c_r)
    assert c_a and c_a[-1] != 0, (f"{name}-control", "the paste was refused", c_a)
    assert n_r > n_a, (name, "no popup for the refusal", n_r, n_a)
    check(rd_r("after.bin"), rd_a("after.bin"))
    print(f"PASS {name}: refused (0, popup {n_r - n_a}x more than its control); the control pastes ({c_a[-1]:#x})")


def main():
    src = os.environ.get("OT_PROJECT")
    if not src:
        print("[SKIP] paste guard: set OT_PROJECT to a stock project fixture")
        return
    emu = pathlib.Path(os.environ.get("PG_EMU", str(ROOT / "out/emu/ot_emu")))
    if not emu.exists():
        print(f"[SKIP] paste guard: no port at {emu} (make emu)")
        return
    sym = symbols()
    if "hk_pg_page" not in sym:
        print("[SKIP] paste guard: the image has none (no OCTA303 or WAVE CF)")
        return
    machines = [s for s in SIGS if s in sym]
    OUT.mkdir(parents=True, exist_ok=True)
    fixture = prepare(src, OUT / "project")
    card = OUT / "card.img"
    subprocess.run([sys.executable, str(ROOT / "tools/emu/ot_emu/stage_card.py"), str(fixture), "OCTABAM", "RIG",
                    "--tree", str(OUT / "tree"), "--out", str(card)], check=True, cwd=ROOT)
    image = OUT / "image.bin"
    shutil.copy2(os.environ.get("PG_IMAGE", ROOT / "out/mainos_bus.bin"), image)

    # where part 0 is, and pattern 0's Part (the one a track paste writes)
    d = OUT / "bank"
    d.mkdir(parents=True, exist_ok=True)
    _c, _n, rd = run("bank", card, image, [f"-:dump:{BANK_PTR:#x},4={{d}}/bank.bin"])
    bank = int.from_bytes(rd("bank.bin"), "big")
    _c, _n, rd = run("bank", card, image, [f"-:dump:{bank + 36439:#x},1={{d}}/patpart.bin"])
    part_n = int.from_bytes(rd("patpart.bin"), "big", signed=True)
    P = bank + PART_OFF + part_n * PART_SIZE
    print(f"part {part_n}'s Part' {P:#x} (pattern 0's)")
    own = next(s for s in ("o3_admit", "wc_admit", "sw_admit") if s in machines)
    sig = SIGS[own]
    sig3 = lambda b, t: b[0x3C + 30 * t:0x3F + 30 * t]  # noqa: E731

    # 1. a whole track onto T3
    def track(name, held, pasted):
        clip = pk(KIND, (4).to_bytes(4, "big")) + pk(CLIP + 2334, [1]) + pk(CLIP + 2353, pasted)
        call = f"{TRACK_PASTE:#x},0,2"
        refuse = steps(signed(P, held) + clip, call, P)
        allow = steps(signed(P, held[:-1]) + clip, call, P)

        def check(r, a):
            assert sig3(r, 2) == bytes(3), (name, "T3 signed past the limit", sig3(r, 2))
            assert sig3(a, 2) == pasted, (f"{name}-control", "T3 not signed", sig3(a, 2))
        pair(name, card, image, refuse, allow, check)

    track("track", [(0, sig), (1, sig)], sig)
    if "o3_admit" in machines and "wc_admit" in machines:
        track("mixed", [(0, SIGS["o3_admit"]), (1, SIGS["wc_admit"])], SIGS["o3_admit"])
    if "o3_admit" in machines and "sw_admit" in machines:
        track("mixed-sw", [(0, SIGS["o3_admit"]), (1, SIGS["sw_admit"])], SIGS["sw_admit"])
    if "fm_admit" in machines:
        track("cx", [(t, SIGS["fm_admit"]) for t in (0, 1, 3, 4, 5, 6)], SIGS["fm_admit"])

    # 4. a whole Part: the clipboard holds part 0 with signed tracks
    def part(n):
        return ([f"-:call:{MEMCPY:#x},{CLIP:#x},{P:#x},{PART_SIZE}",
                 f"-:poke:{';'.join(signed(CLIP, [(t, sig) for t in range(n)]) + pk(KIND, (17).to_bytes(4, 'big')))}",
                 f"-:call:{PART_PASTE:#x},{part_n}", f"-:dump:{P:#x},{PART_SIZE}={{d}}/after.bin"])

    def part_check(r, a):
        assert all(sig3(r, t) == bytes(3) for t in range(3)), ("part", "a signature was pasted", [sig3(r, t) for t in range(3)])
        assert all(sig3(a, t) == sig for t in range(2)), ("part-control", "not pasted", [sig3(a, t) for t in range(2)])
    pair("part", card, image, part(LIMIT + 1), part(LIMIT), part_check)

    # 5. the SRC page: FLEX onto T3, STATIC with a signature in its place
    page = (pk(KIND, (0).to_bytes(4, "big")) + pk(CLIP + 36568, (26).to_bytes(4, "big")) + pk(CLIP + 18, [0, 1])
            + pk(P + 0x22 + 2, [0]) + pk(P + 0x3C + 60, sig))
    call = f"{PAGE_STORE:#x},{CLIP:#x},{part_n},2,0,0"

    def page_check(r, a):
        assert r[0x22 + 2] == 0, ("page", "T3 became FLEX past the limit", r[0x22 + 2])
        assert a[0x22 + 2] == 1, ("page-control", "T3 is not FLEX", a[0x22 + 2])
    pair("page", card, image, steps(signed(P, [(0, sig), (1, sig)]) + page, call, P),
         steps(signed(P, [(0, sig)]) + page, call, P), page_check)


if __name__ == "__main__":
    main()
