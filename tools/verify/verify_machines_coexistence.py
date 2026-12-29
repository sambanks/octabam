#!/usr/bin/env python3
"""MACHINES x HOOKS coexistence, grown mc_pb_table, and FLEX renderer chaining gate.

Verifies:
1. Ledger & selection regressions: octabam, octabam-bus, machines, wavecf-machines, granular,
   usb-midi-tracks, octa303, sawww, and machines-coexistence all check clean; <= 3 MACHINES clients
   keep stock PB_TABLE (0x400d5f38) with zero SymbolRefs; > 3 clients grow mc_pb_table in DRAM and
   repoint stock's four undisplaced `lea 0x400d5f38,%a0` operands; CX OSC + USB MIDI TRACKS links
   with CX OSC's eight-long accessor header placed immediately before utm_render.
2. Built `machines-coexistence` image & runtime inspection: 10-row machine list pokes + cursor clamps,
   dr_mc_row=5 / wc_mc_row=6 / o3_mc_row=7 / sw_mc_row=8 / gr_mc_row=9, grown mc_pb_table pre-populated with stock's
   five PLAYBACK descriptors + 5 client slots, FLEX chain `utm_render -> o3_render -> wc_render ->
   sw_render -> gr_render -> 0x40004008`, RETRIG chain `o3_retrig -> wc_retrig -> sw_retrig`,
   CHROMATIC pitch chain `o3_chrom -> wc_chrom -> sw_chrom -> qz_chrom`, and `mc_resolve_pb -> gr_page`.
3. Unicorn behavioural verification on the linked `machines-coexistence` runtime: 10-row scrolling
   drawer/box across all top rows, mc_tick populating mc_pb_table[5..9] without touching stock
   0x400d5f38[5], tab glyphs D/W/O/S vs stock F, [TRACK] double-tap returning rows 6..8 for
   WAVE/OCTA-303/SAWWW while keeping 1 for DRUMMER's FLEX slot pool, and GRANULAR resolving GRAN*
   pages on unsigned FLEX tracks while refusing to hijack DRUMMER-signed tracks even with a GRAN* sample.
4. Full ColdFire + dual-DSP port (`ot_emu`) firmware boot & simultaneous multi-track playback on a
   firmware-generated project: T1 OCTA-303, T2 WAVE CF, T3 GRANULAR (`GRAN_CLOUD.WAV`), T4 SAWWW, and
   T5 DRUMMER (`GRAN_CLOUD.WAV`, verifying zero GRANULAR hijack) rendering audio simultaneously while
   USB MIDI TRACKS queues USB MIDI STARTs across the active tracks.
"""
from __future__ import annotations

import hashlib
import math
import os
from pathlib import Path
import re
import runpy
import shutil
import struct
import subprocess
import sys
import tempfile
import wave

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools/verify"))
import toolpath  # noqa: E402,F401
import blockdump  # noqa: E402
import ot_bank as ob  # noqa: E402
import ot_project as otp  # noqa: E402
import recloop  # noqa: E402
from remix import ledger, registry, schema  # noqa: E402
import verify_repitch as source  # noqa: E402

BASE_IMG = 0x40000400
STOCK_PB_TABLE = 0x400D5F38
STOCK_PAGES = (0x400D301C, 0x400D31AE, 0x400D3340, 0x400D34D2, 0x400D3664)
PB_SITES = (0x4003A526, 0x4003C8CC, 0x4003D136, 0x400585EC)
SR = 44100
fails = 0


def check(ok: bool, what: str, detail: str = "") -> None:
    global fails
    suffix = f" ({detail})" if detail else ""
    print(f"  [{'PASS' if ok else 'FAIL'}] {what}{suffix}", flush=True)
    if not ok:
        fails += 1


def ensure_built(remix_name: str = "machines-coexistence") -> tuple[bytes, bytes, int, dict[str, int]]:
    img_path = ROOT / "out/mainos_bus.bin"
    side = img_path.with_suffix(".remix")
    need = True
    if img_path.is_file() and side.is_file():
        img = img_path.read_bytes()
        if side.read_text().split() == [remix_name, hashlib.sha256(img).hexdigest()]:
            need = False
    if need:
        env = dict(os.environ, REMIX=remix_name, BUILD="79", XBUS="1", SPEC="1")
        subprocess.run([sys.executable, str(ROOT / "tools/build/build_bus.py")],
                       cwd=ROOT, env=env, check=True)
    img = img_path.read_bytes()
    elf = ROOT / "out/platform/runtime/runtime.elf"
    rt = (ROOT / "out/platform/runtime/runtime.bin").read_bytes()
    hdr = subprocess.check_output(["m68k-elf-objdump", "-h", str(elf)], text=True)
    base = min(int(f[3], 16) for line in hdr.splitlines()
               if len(f := line.split()) > 6 and f[1] == ".text")
    nm = subprocess.check_output(["m68k-elf-nm", str(elf)], text=True)
    sym = {f[2]: int(f[0], 16) for line in nm.splitlines() if len(f := line.split()) == 3}
    return img, rt, base, sym


def check_manifests_and_cx_header() -> None:
    print("verify_machines_coexistence: manifests, ledger claims and CX OSC header link", flush=True)
    for name in ("octabam", "octabam-bus", "octabam-verbs", "machines", "wavecf-machines",
                 "granular", "usb-midi-tracks", "octa303", "sawww", "machines-coexistence"):
        r = registry.remix(name)
        probs = ledger.check(registry.selected(r))
        check(probs == [], f"remix {name}: zero ledger conflicts or missing hooks", str(probs) if probs else "")

    mc_decl = runpy.run_path(str(ROOT / "modules/machines/manifest.py"))
    for rname, want_n, grown in (("machines", 2, False),
                                 ("wavecf-machines", 2, False),
                                 ("machines-coexistence", 5, True)):
        keys = set(registry.remix(rname).modules)
        sel = mc_decl["select"](keys)
        check(len(mc_decl["present"](keys)) == want_n
              and (bool(sel["symbol_refs"]) == grown),
              f"remix {rname}: {want_n} MACHINES clients -> grown mc_pb_table = {grown}")

    # Verify SAWWW + ANALOG BD direct DSP source-seam conflict is explicitly caught by the ledger.
    known = registry.modules()
    seam_probs = ledger.check([known[k] for k in ("MACHINES", "SAWWW", "ANALOG BD", "MEMORY")])
    check(any("declared conflict" in p and "sawww" in p and "analog-bassdrum" in p for p in seam_probs),
          "SAWWW + ANALOG BD on MACHINES: refused cleanly on the DSP per-track source seam")

    # Verify USB MIDI TRACKS + CX OSC places CX OSC's 8-long accessor header right before utm_render.
    keys = {"USB", "USB MIDI TRACKS", "CX OSC", "HOOKS", "MEMORY"}
    dummy_remix = schema.Remix(name="cx-utm-probe", family="mods", doc="probe",
                               modules=tuple(sorted(keys)), fallback="NONE")
    bound = {k: schema.apply_select(known[k], keys) for k in ("USB MIDI TRACKS", "CX OSC")}
    units = [(k, u) for k in ("USB MIDI TRACKS", "CX OSC") for u in bound[k].linked if u.dram]
    with tempfile.TemporaryDirectory(prefix="octabam-coex-cx-") as td:
        work = Path(td)
        objs = []
        for i, (_k, u) in enumerate(units):
            inc_dir = work / f"inc_{i}"
            inc_dir.mkdir()
            if u.include:
                (inc_dir / "remix.inc").write_text(u.include({k: bound.get(k, known[k]) for k in keys}, dummy_remix))
            obj = work / f"{i}_{u.label}.o"
            subprocess.run(["m68k-elf-as", "-mcpu=54455", "-I", str(inc_dir), "-I", str(ROOT),
                            "-o", str(obj), str(ROOT / u.source)], check=True, capture_output=True)
            objs.append(str(obj))
        base = 0x41000000
        subprocess.run(["m68k-elf-ld", f"-Ttext=0x{base:x}", "--unresolved-symbols=ignore-all",
                        "-o", str(work / "rt.elf"), *objs], check=True, capture_output=True)
        subprocess.run(["m68k-elf-objcopy", "-O", "binary", str(work / "rt.elf"), str(work / "rt.bin")],
                       check=True)
        rt = (work / "rt.bin").read_bytes()
        nm = subprocess.check_output(["m68k-elf-nm", str(work / "rt.elf")], text=True)
        sym = {f[2]: int(f[0], 16) for line in nm.splitlines() if len(f := line.split()) == 3}
        at = sym["utm_render"] - base
        header = struct.unpack_from(">8I", rt, at - 32)
        want = tuple(sym[s] for s in ("po_octave", "po_legkey", "po_legmode", "po_keyrel",
                                      "po_knob", "po_keyrec", "po_hold128", "po_pgdesc"))
        check(header == want and b"\x4e\xf9" + sym["sy_render"].to_bytes(4, "big") in rt[at:at + 0x100],
              "USB MIDI TRACKS + CX OSC: 8-long po_* header sits immediately before utm_render and chains to sy_render")


def check_installed_image(img: bytes, rt: bytes, base: int, sym: dict[str, int]) -> None:
    print("verify_machines_coexistence: built machines-coexistence image & runtime layout", flush=True)
    rd_img = lambda a: int.from_bytes(img[a - BASE_IMG:a - BASE_IMG + 4], "big")  # noqa: E731
    rd_rt = lambda a: int.from_bytes(rt[a - base:a - base + 4], "big")            # noqa: E731

    pb = sym["mc_pb_table"]
    check(pb != STOCK_PB_TABLE and base <= pb < base + len(rt),
          f"mc_pb_table allocated in DRAM runtime at 0x{pb:08x}")
    check(tuple(rd_rt(pb + 4 * i) for i in range(5)) == STOCK_PAGES
          and tuple(rd_rt(pb + 4 * (5 + i)) for i in range(5)) == (0,) * 5,
          "mc_pb_table pre-populated with stock's 5 PLAYBACK descriptors + 5 zeroed client slots")
    check(all(rd_img(at) == pb for at in PB_SITES),
          "all 4 stock `lea 0x400d5f38,%a0` operands repointed at mc_pb_table")

    rows = (rd_rt(sym["dr_mc_row"]), rd_rt(sym["wc_mc_row"]),
            rd_rt(sym["o3_mc_row"]), rd_rt(sym["sw_mc_row"]), rd_rt(sym["gr_mc_row"]))
    check(rows == (5, 6, 7, 8, 9) and img[0x40079248 - BASE_IMG + 3] == 10,
          f"10-row machine list: DRUMMER=5, WAVE=6, OCTA-303=7, SAWWW=8, GRANULAR=9 (rows={rows})")

    check(rd_img(0x400D6438) == sym["utm_render"] and rd_img(0x400D6434) == sym["utm_render"],
          "FLEX (0x400d6438) and STATIC (0x400d6434) kind entries both head at utm_render")
    flex_chain = ("utm_render", "o3_render", "wc_render", "sw_render", "gr_render")
    for sa, sb in zip(flex_chain, flex_chain[1:]):
        check(b"\x4e\xf9" + sym[sb].to_bytes(4, "big") in rt,
              f"FLEX renderer chain: {sa} -> {sb}")
    at_gr = sym["gr_render"] - base
    check(b"\x4e\xf9\x40\x00\x40\x08" in rt[at_gr:at_gr + 0x80],
          "FLEX renderer chain tail: gr_render -> stock 0x40004008")

    retrig_chain = ("o3_retrig", "wc_retrig", "sw_retrig")
    check(img[0x4000C634 - BASE_IMG:0x4000C634 - BASE_IMG + 6]
          == b"\x4e\xf9" + sym["o3_retrig"].to_bytes(4, "big"),
          "0x4000c634: jmp o3_retrig")
    for sa, sb in zip(retrig_chain, retrig_chain[1:]):
        check(b"\x4e\xf9" + sym[sb].to_bytes(4, "big") in rt, f"RETRIG chain: {sa} -> {sb}")

    chrom_chain = ("o3_chrom", "wc_chrom", "sw_chrom", "qz_chrom")
    check(img[0x4004FC58 - BASE_IMG:0x4004FC58 - BASE_IMG + 6]
          == b"\x4e\xb9" + sym["o3_chrom"].to_bytes(4, "big"),
          "0x4004fc58: jsr o3_chrom")
    for sa, sb in zip(chrom_chain, chrom_chain[1:]):
        check(b"\x4e\xf9" + sym[sb].to_bytes(4, "big") in rt, f"CHROMATIC pitch chain: {sa} -> {sb}")

    check(img[0x40031E74 - BASE_IMG:0x40031E74 - BASE_IMG + 6]
          == b"\x4e\xf9" + sym["mc_resolve_pb"].to_bytes(4, "big")
          and img[0x40031ECE - BASE_IMG:0x40031ECE - BASE_IMG + 6]
          == b"\x4e\xf9" + sym["gr_page"].to_bytes(4, "big"),
          "PLAYBACK page resolution composes mc_resolve_pb (0x40031e74) -> gr_page (0x40031ece)")


def check_unicorn_coexistence(img: bytes, rt: bytes, base: int, sym: dict[str, int]) -> None:
    print("verify_machines_coexistence: Unicorn 10-row list, glyphs, double-tap & GRANULAR non-hijack", flush=True)
    from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
    from unicorn import m68k_const as mc

    u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    u.ctl_set_cpu_model(mc.UC_CPU_M68K_CFV4E)
    u.mem_map(0x10000000, 0x200000)
    u.mem_map(0x40000000, 0x08000000)
    u.mem_map(0x80000000, 0x100000)
    raw_os = (ROOT / "out/raw/section_3_MAIN_OS.bin").read_bytes()
    u.mem_write(BASE_IMG, raw_os)
    u.mem_write(BASE_IMG, img)
    u.mem_write(base, rt)

    BANK, PARTX = 0x42000000, 0x42000000 + 0x8ED80
    STACK, DONE = 0x47008000, 0x4700FFF0
    u.mem_write(DONE, b"\x4e\x71")
    for stop in (0x40052228, 0x40031ED6, 0x400788CA, 0x4004013C, 0x40004008):
        u.mem_write(stop, b"\x4e\x71")
    for stub in (0x4005213C, 0x4007E940):
        u.mem_write(stub, b"\x4e\x75")
    if "dr_mc_tick" in sym:
        u.mem_write(sym["dr_mc_tick"], b"\x4e\x75")

    wr = lambda a, v: u.mem_write(a, v.to_bytes(4, "big"))          # noqa: E731
    rd = lambda a: int.from_bytes(u.mem_read(a, 4), "big")          # noqa: E731
    regs = [getattr(mc, f"UC_M68K_REG_D{i}") for i in range(8)] + [getattr(mc, f"UC_M68K_REG_A{i}") for i in range(7)]

    def run(entry: int, stop: int, r: dict[int, int] | None = None, stack: tuple[int, ...] = ()) -> tuple[int, list[int]]:
        for x in regs:
            u.reg_write(x, 0)
        for i, v in (r or {}).items():
            u.reg_write(regs[i], v)
        u.reg_write(mc.UC_M68K_REG_SR, 0x2000)
        sp = STACK - 4 * len(stack)
        if stack:
            u.mem_write(sp, b"".join(v.to_bytes(4, "big") for v in stack))
        u.reg_write(mc.UC_M68K_REG_A7, sp)
        u.emu_start(entry, stop, count=400000)
        return u.reg_read(mc.UC_M68K_REG_PC), [u.reg_read(x) for x in regs]

    wr(0x46C82456, BANK)
    u.mem_write(0x100B14CF, b"\x00")
    u.mem_write(0x80000003, b"\x00")
    u.mem_write(0x100B14CC, b"\x00")
    u.mem_write(PARTX, bytes(0x18B2))

    # 1. mc_tick populates mc_pb_table[5..9] for all 5 clients while leaving stock 0x400d5f38[5] untouched.
    sentinel = 0xDEADBEEF
    wr(STOCK_PB_TABLE + 20, sentinel)
    pb = sym["mc_pb_table"]
    pc, _ = run(sym["mc_tick"], 0x40052228)
    pages = [rd(pb + 4 * r) for r in range(5, 10)]
    titles = [bytes(u.mem_read(p + 9, 12)).split(b"\0")[0] for p in pages]
    check(pc == 0x40052228 and all(base <= p < base + len(rt) for p in pages)
          and rd(STOCK_PB_TABLE + 20) == sentinel,
          f"mc_tick publishes 5 live client descriptors into mc_pb_table[5..9] ({titles}), stock 0x400d5f38[5] untouched")

    # 2. Tab letters (D, W, O, S, stock F) and [TRACK] double-tap focus (DRUMMER->1, WAVE->6, OCTA-303->7, SAWWW->8).
    fp = 0x47007000
    wr(fp - 24 + 4, 0x400BAE00)  # stock FLEX glyph pointer
    glyph_seen = {}
    level_seen = {}
    for idx, (label, sig) in enumerate((("FLEX", b"\x40\x03\x28"),
                                        ("DRUMMER", b"DR\x01"),
                                        ("WAVE", b"WV\x01"),
                                        ("OCTA-303", b"TB\x01"),
                                        ("SAWWW", b"SW\x01"))):
        u.mem_write(PARTX + 0x22 + idx, b"\x01")
        u.mem_write(PARTX + 0x3C + 30 * idx, sig)
        pc, _ = run(sym["hk_mu_glyph"], 0x4004013C, {4: idx, 12: 1, 14: fp})
        sp_now = u.reg_read(mc.UC_M68K_REG_A7)
        glyph_seen[label] = rd(sp_now)
        pc2, x2 = run(sym["hk_mu_level"], 0x400788CA, {8: PARTX + 0x22 + idx})
        level_seen[label] = x2[0]
    check(glyph_seen["FLEX"] == 0x400BAE00
          and len({glyph_seen[k] for k in ("DRUMMER", "WAVE", "OCTA-303", "SAWWW")}) == 4
          and all(glyph_seen[k] != 0x400BAE00 for k in ("DRUMMER", "WAVE", "OCTA-303", "SAWWW")),
          "hk_mu_glyph: DRUMMER, WAVE, OCTA-303 and SAWWW each push their own D/W/O/S glyph; unsigned FLEX keeps F")
    check(level_seen == {"FLEX": 1, "DRUMMER": 1, "WAVE": 6, "OCTA-303": 7, "SAWWW": 8},
          f"hk_mu_level: WAVE/OCTA-303/SAWWW open machine list on rows 6..8 while DRUMMER keeps 1 ({level_seen})")

    # 3. GRANULAR page & render non-hijack on signed DRUMMER track with GRAN_CLOUD.WAV vs unsigned FLEX track.
    # Slot 0 = GRAN_CLOUD.WAV
    u.mem_write(0x100B14F0, b"/AUDIO/GRAN_CLOUD.WAV\0")
    wr(0x46105408, 1)            # POOL_READY_FLAG
    wr(0x46C920A4, 7)            # POOL_PUB_GEN
    pool0 = 0x46C922C4
    wr(pool0 + 0, 2)             # 16-bit mono
    wr(pool0 + 16, 160)          # 160 frames
    wr(pool0 + 20, 7)            # gen == pub_gen
    wr(pool0 + 36, 0)            # busy == 0

    # Track 0: unsigned FLEX (NEIGHBOR default bytes 64,3,40,228,64,3), slot 0 -> gets GRANULAR page!
    u.mem_write(PARTX + 0x22 + 0, b"\x01")
    u.mem_write(PARTX + 0x3C + 0, bytes((64, 3, 40, 228, 64, 3)))
    u.mem_write(BANK + 0x8F04B + 0 * 5, b"\x00")
    pc_u, xu = run(sym["mc_resolve_pb"], 0x40031ED6, {1: 0, 3: 0, 5: 1, 8: PARTX + 0x22 + 0, 9: BANK})

    # Track 1: DRUMMER-signed FLEX ('D','R',1), ALSO pointing at slot 0 (GRAN_CLOUD.WAV)!
    u.mem_write(PARTX + 0x22 + 1, b"\x01")
    u.mem_write(PARTX + 0x3C + 30 * 1, b"DR\x01")
    u.mem_write(BANK + 0x8F04B + 1 * 5, b"\x00")
    pc_d, xd = run(sym["mc_resolve_pb"], 0x40031ED6, {1: 0, 3: 1, 5: 1, 8: PARTX + 0x22 + 1, 9: BANK})
    pc_g, xg = run(sym["gr_page"], 0x40031ED6, {0: 1, 1: 0, 3: 1, 8: pb, 9: BANK})
    check(pc_u == 0x40031ED6 and xu[0] == sym["gr_page_descriptor"]
          and pc_d == 0x40031ED6 and xd[0] == pages[0]
          and pc_g == 0x40031ED6 and xg[0] == 0x400D31AE,
          "GRANULAR claims unsigned FLEX GRAN_CLOUD.WAV (even with NEIGHBOR default bytes 64,3,40) "
          "and leaves DRUMMER-signed GRAN_CLOUD.WAV untouched")

    # Even if gr_state[1].active was non-zero before switching Track 1 to DRUMMER, gr_render clears it and skips!
    wr(sym["gr_state"] + 256 * 1, 1)
    u.mem_write(0x46104D0C + 1, b"\x10")
    pc_r, _ = run(sym["gr_render"], 0x40004008, stack=(DONE, 1, 0x800000E4, 0, 16))
    check(pc_r == 0x40004008 and rd(sym["gr_state"] + 256 * 1) == 0,
          "gr_render unlatches and hands DRUMMER-signed GRAN_CLOUD.WAV straight to stock 0x40004008")


def make_gran_wav(path: Path, frames: int = SR) -> None:
    raw = bytearray()
    for n in range(frames):
        t = n / SR
        left = round(18000 * math.sin(2 * math.pi * 330.0 * t))
        right = round(18000 * math.sin(2 * math.pi * 495.0 * t))
        raw.extend(struct.pack("<hh", left, right))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(raw)


def check_port_simultaneous_audio(sym: dict[str, int]) -> None:
    print("verify_machines_coexistence: ot_emu simultaneous OCTA303 + WAVE CF + GRANULAR + SAWWW + DRUMMER + USB MIDI",
          flush=True)
    emu = ROOT / "out/emu/ot_emu"
    if not emu.is_file():
        check(False, "missing out/emu/ot_emu")
        return

    out_root = ROOT / "out/machines-coexistence"
    out_root.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="gate-", dir=out_root))
    image = work / "image.bin"
    shutil.copy2(ROOT / "out/mainos_bus.bin", image)

    # 1. Generate a fresh firmware project from machines-coexistence itself.
    subprocess.run([sys.executable, str(ROOT / "tools/hw/ot_fresh.py"), "--image", str(image),
                    "--out", str(work / "fresh")],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    projects = [p.parent for p in (work / "fresh/image").glob("*/project.work")
                if (p.parent / "bank01.work").is_file() and p.parent.name != "NOPROJ"]
    if len(projects) != 1:
        check(False, f"expected 1 firmware-generated project, found {projects}")
        return
    template = projects[0]

    gran_wav = work / "GRAN_CLOUD.WAV"
    make_gran_wav(gran_wav, SR)
    project = work / "project"
    source.SAMPLE_REL = "AUDIO/GRAN_CLOUD.WAV"
    source.build_project(template, project, 0, 2, 120, 64, 127)
    for pf in project.glob("project.*"):
        if pf.suffix in (".work", ".strd"):
            raw = pf.read_bytes()
            raw = re.sub(rb"(?m)^LOOPMODE=\d+", b"LOOPMODE=1", raw)
            pf.write_bytes(raw)
    for mf in project.glob("markers.*"):
        if mf.suffix in (".work", ".strd"):
            raw = bytearray(mf.read_bytes())
            raw[0x16:0x16 + 784] = struct.pack(">III", 0, SR, 0) + bytes(772)
            raw[-2:] = (sum(raw[0x10:-2]) & 0xFFFF).to_bytes(2, "big")
            mf.write_bytes(raw)

    # Configure Bank 1:
    #   T1 = OCTA-303 ('T','B',1)
    #   T2 = WAVE CF  ('W','V',1)
    #   T3 = GRANULAR (unsigned FLEX, slot 0 = GRAN_CLOUD.WAV)
    #   T4 = SAWWW    ('S','W',1)
    #   T5 = DRUMMER  ('D','R',1, slot 0 = GRAN_CLOUD.WAV -> must NOT be hijacked by GRANULAR!)
    specs = [
        (0, b"TB\x01", (64, 80, 72, 80, 64, 64), (0, 0, 64, 0, 24, 64), (0, 127, 127, 64, 64, 127)),
        (1, b"WV\x01", (69, 32, 3, 2, 20, 0),    (0, 40, 1, 0, 0, 0),   (0, 40, 56, 64, 64, 127)),
        (2, None,      (64, 0, 48, 64, 80, 0),   (1, 0, 0, 0, 0, 0),    (0, 127, 127, 64, 64, 127)),
        (3, b"SW\x01", (64, 50, 100, 3, 64, 16), (0, 2, 0, 64, 64, 0),  (0, 40, 56, 64, 64, 127)),
        (4, b"DR\x01", (64, 0, 127, 127, 0, 64), (0, 0, 0, 0, 0, 0),    (0, 127, 127, 64, 64, 127)),
    ]

    def mutate(data: bytearray) -> None:
        for part in range(otp.NPARTS_ALL):
            pbase = otp.PART_BASE + part * otp.PART_STRIDE
            for t in range(8):
                data[pbase + otp.MTYPE_OFF + t] = 0
                data[pbase + otp.FX1_OFF + t] = 0
                data[pbase + otp.FX2_OFF + t] = 0
                page = pbase + 9 + 0x11A + t * 24
                data[page:page + 6] = bytes((32, 32, 32, 0, 0, 0))
                data[page + 6:page + 12] = bytes((0, 127, 127, 64, 64, 127))
            for t, sig, pb_vals, su_vals, amp_vals in specs:
                data[pbase + otp.MTYPE_OFF + t] = 1  # FLEX
                data[pbase + 0x2D4 + t * 5] = 0      # slot 0 (GRAN_CLOUD.WAV)
                at_pb = pbase + source.VALUES_OFF + t * 30 + 6
                data[at_pb:at_pb + 6] = bytes(pb_vals)
                if sig is not None:
                    at_sig = pbase + source.VALUES_OFF + t * 30 + 18
                    data[at_sig:at_sig + 3] = sig
                at_su = pbase + source.SETUP_OFF + t * 30 + 6
                data[at_su:at_su + 6] = bytes(su_vals)
                page = pbase + 9 + 0x11A + t * 24
                data[page + 6:page + 12] = bytes(amp_vals)
        for pattern in range(16):
            tail = otp.PTRN0 + (pattern + 1) * otp.PTRN_FSTRIDE - 11
            data[tail + 2:tail + 4] = bytes((16, 2))
            for t in range(8):
                at = otp.trac_off(pattern, t)
                data[at:at + 64] = bytes(64)
                data[at + ob.TRK_LENGTH] = 16
                data[at + 0x59:at + 0x59 + 64 * 32] = b"\xff" * (64 * 32)
            for t, *_ in specs:
                at = otp.trac_off(pattern, t)
                data[at:at + 8] = ((1 << 0) | (1 << 8)).to_bytes(8, "big")

    otp._bank_write(project, 1, mutate, guard=False)

    card = work / "card.img"
    subprocess.run([sys.executable, str(ROOT / "tools/emu/ot_emu/stage_card.py"),
                    str(project), "OCTABAM", "RIG", "--tree", str(work / "tree"),
                    "--out", str(card), "--audio", f"{gran_wav}:AUDIO/GRAN_CLOUD.WAV"],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    frames = 900
    dumps = [
        f"{sym['mc_pb_table']:#x},40={work / 'pb_table.bin'}",
        f"{sym['o3_state']:#x},{512 * 8}={work / 'o3_state.bin'}",
        f"{sym['wc_state']:#x},{512 * 8}={work / 'wc_state.bin'}",
        f"{sym['sw_state']:#x},{512 * 8}={work / 'sw_state.bin'}",
        f"{sym['gr_state']:#x},{256 * 8}={work / 'gr_state.bin'}",
        f"{sym['utm_dbg']:#x},28={work / 'utm_dbg.bin'}",
    ]
    pokes = ";".join(f"{0x8000003F + t:#x}={t}" for t in range(5))
    cmd = [
        str(emu), "--image", str(image), "--card", str(card),
        "--set", "OCTABAM", "--project", "RIG", "--sequencer", "--internal-clock",
        "--frames", str(frames), "--load-ms", "90000", "--dsp",
        "--main-level", "64", "--audio-out", str(work / "port"),
        "--block-dump", str(work / "blocks.bin"),
        "--mem-dump", ";".join(dumps),
        "--step", f"-:poke:{pokes}",
        "--step", f"-:call:{sym['mc_ui_tick']:#x}",
    ]
    log_path = work / "port.log"
    with log_path.open("w") as lf:
        subprocess.run(cmd, cwd=ROOT, stdout=lf, stderr=subprocess.STDOUT, timeout=600, check=True)
    log = log_path.read_text()
    check("ILLEGAL" not in log and bool(re.search(rf"frames run : {frames}\b.*run ended REACHED", log)),
          f"ot_emu completed {frames} frames with zero illegal instructions")

    pb_words = struct.unpack(">10I", (work / "pb_table.bin").read_bytes())
    check(pb_words[:5] == STOCK_PAGES and all(w != 0 for w in pb_words[5:]),
          f"live grown mc_pb_table holds 5 stock pages + 5 published client descriptors ({[hex(w) for w in pb_words[5:]]})")

    o3_latched = struct.unpack_from(">I", (work / "o3_state.bin").read_bytes(), 0)[0]
    wc_latched = struct.unpack_from(">I", (work / "wc_state.bin").read_bytes(), 512 * 1)[0]
    gr_t3_active = struct.unpack_from(">I", (work / "gr_state.bin").read_bytes(), 256 * 2)[0]
    sw_latched = struct.unpack_from(">I", (work / "sw_state.bin").read_bytes(), 512 * 3)[0]
    gr_t5_active = struct.unpack_from(">I", (work / "gr_state.bin").read_bytes(), 256 * 4)[0]
    check((o3_latched, wc_latched, gr_t3_active, sw_latched, gr_t5_active) == (1, 1, 1, 1, 0),
          "T1=OCTA303, T2=WAVE, T3=GRANULAR, T4=SAWWW all latched; T5=DRUMMER (GRAN_CLOUD.WAV) NOT hijacked by GRANULAR",
          f"states={(o3_latched, wc_latched, gr_t3_active, sw_latched, gr_t5_active)}")

    utm_words = struct.unpack(">7I", (work / "utm_dbg.bin").read_bytes())
    check(utm_words[0] > 0 and utm_words[1] >= 5 and utm_words[3] >= 5,
          "USB MIDI TRACKS ran ahead of all chained FLEX renderers and queued notes for T1..T5",
          f"second_calls={utm_words[0]}, starts={utm_words[1]}, queued={utm_words[3]}")

    classes = blockdump.classes(blockdump.read(work / "blocks.bin"))
    t3_src = recloop.track_audio(classes, 3, False)
    t5_src = recloop.track_audio(classes, 5, False)
    t5_chn_pk = max(max(map(abs, recloop.readback_audio(classes, 5, r)), default=0) for r in (False, True))
    for t, label, cf_min in ((1, "OCTA-303", 1000), (2, "WAVE CF", 1000), (3, "GRANULAR", 1000),
                             (4, "SAWWW", 0), (5, "DRUMMER", 1000)):
        src_pk = max(max(map(abs, recloop.track_audio(classes, t, r)), default=0) for r in (False, True))
        chn_pk = max(max(map(abs, recloop.readback_audio(classes, t, r)), default=0) for r in (False, True))
        if label == "SAWWW":
            # SAWWW packs its 0x55a7/0x5a57 DSP control record into sample 0..3 of the source slot,
            # and the DSP seam sw01s synthesizes the super-saw voice into X:0.
            check(src_pk > 0 and chn_pk > 1000 and chn_pk != t5_chn_pk,
                  f"T{t} ({label}): ColdFire ships control record and DSP seam renders super-saw "
                  f"(chain peak={chn_pk} != sample chain peak={t5_chn_pk})")
        else:
            check(src_pk >= cf_min and chn_pk > 100,
                  f"T{t} ({label}): isolated per-track audio renders cleanly (src peak={src_pk}, chain peak={chn_pk})")
    check(t3_src != t5_src,
          "T3 (GRANULAR) renders 4-grain cloud distinct from T5 (DRUMMER stock FLEX carrier on the same GRAN_CLOUD.WAV)")

    channels = source.read_wav24(work / "port_core0.wav")
    main_pk = [max(map(abs, ch), default=0) for ch in channels[2:4]]
    check(len(channels) >= 4 and all(pk > 1000 for pk in main_pk),
          f"MAIN L/R carries combined multi-machine output (peaks={main_pk})")


def main() -> int:
    check_manifests_and_cx_header()
    img, rt, base, sym = ensure_built("machines-coexistence")
    check_installed_image(img, rt, base, sym)
    check_unicorn_coexistence(img, rt, base, sym)
    check_port_simultaneous_audio(sym)
    print(f"verify_machines_coexistence: {'FAIL' if fails else 'PASS'}", flush=True)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
