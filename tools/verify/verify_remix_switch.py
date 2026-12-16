#!/usr/bin/env python3
"""REMIX SWITCH under the ColdFire port: the switcher stages an image, the
chainloader boots it, and every refusal boots the flashed image instead.

    python3 tools/verify/verify_remix_switch.py remix-switch
    make check REMIX=remix-switch                      # the same, as the module's gate

Builds the remix (the HOME image: what NOR would hold), then:

  layout   the platform runtime, its stage and .bss end below the mailbox,
           no module's DRAM region overlaps the image stage, and the
           reserve reaches past it (a region may sit above the stage:
           STEM REC's 8 MiB ring has no room below it)
  ui       an MKII (`--mkii`; the reset sends the panel `60 02` first, on either model) with a
           card holding ABCDEFGHIJKLMNO.RMX (19 characters, the longest name `make image`
           writes: 15 + .RMX; the user's own stock MAIN OS, copied
           at run time); PROJ opens MAIN MENU > BRAIN (the list in /BRAIN/REMIXES/, scanned),
           YES on the row, YES in the dialog. The row's action, the dialog's
           answer, the deferred load and the reset sequence each run; the
           stage reads back equal to the file and the mailbox carries its
           length, hash, check word and name; the port does not reset, so
           the switcher reaches its fallback and records RCR
  chain    the home image booted with the memory the ui run left (its
           mailbox and stage, as a reset that keeps SDRAM would leave them):
           the chainloader runs, the stub runs from the stage, stock's entry
           runs a second time, the home loader never does, the OS entry
           site holds stock's instruction again, and the boot reaches the
           RTOS handoff
  self     the home image staged as its own target: the second boot's
           chainloader (the target carries REMIX SWITCH) turns BOOT into RUN,
           the mailbox is spent, the home loader runs once
  none     no mailbox: status NONE, the normal boot
  hash     one byte of the stage changed after the mailbox was written:
           status HASH, the normal boot, the mailbox spent
  bver     NOR's bootstrap version not the image's (the port's NOR reads 0
           unless preloaded): status BVER, the normal boot -- a staged image
           that would reprogram the bootstrap never runs
  size     a length past the stage: status SIZE, the normal boot
  boot     a power-on (--boot-load, the firmware's own LOAD PROJECT) with a
           set, an empty project and three images in /BRAIN/REMIXES/: the
           load is posted and handled, and no dialog, scan or image load
           runs before it
  dsp      the DSP across a switch, without the reset the port cannot do:
           with the cores running their payloads, osw_park sends each host
           command $12 (both must take it), then the stock upload's own
           steps (0x40001d4c, 0x40001b18: bootstrap and payload, core 0 then
           core 1, from copies of the blobs -- the running OS has reused the
           image's copy) go through the parked loaders, which take the
           bootstrap's words and then serve its records themselves (the unit
           never read a record in stock bootstrap A after a park, builds
           8-10). Each core enters its payload's start a SECOND time (core 0
           P:$30000, core 1 P:$38000)

What this cannot see (docs/firmware/BOOT.md): the reset
itself (the port does not reset; the ui case stops at the reset sequence),
whether SDRAM keeps the stage across it, caches (the port has none), and
the DSP after a chainload (the port boots from reset state either way).
SKIPs without the port (make emu-cf) or when the remix does not carry OS
SWITCH.
"""
import concurrent.futures
import json
import os
import pathlib
import re
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "build"))
from remix import brainfile, registry  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
EMU = ROOT / "out/emu/ot_emu"
STOCK = ROOT / "out/raw/section_3_MAIN_OS.bin"
INC = ROOT / "modules/remix-switch/osw.inc"
OUT = ROOT / "out/osswitch"
KEY_YES, KEY_NO, KEY_DOWN, KEY_PROJ, KEY_RIGHT = 0x31, 0x32, 0x20, 0x1c, 0x21


def consts():
    c = {}
    for m in re.finditer(r"^\s*\.set\s+(\w+),\s*(0x[0-9a-fA-F]+|\d+)", INC.read_text(), re.M):
        c[m.group(1)] = int(m.group(2), 0)
    return c


def roll(b):
    h = 0
    for x in b:
        h = (h * 33 + x) & 0xFFFFFFFF
    return h


def nm(elf):
    out = subprocess.run(["m68k-elf-nm", str(elf)], capture_output=True, text=True).stdout
    return {f[2]: int(f[0], 16) for f in (l.split() for l in out.splitlines()) if len(f) == 3}


def main():
    remix = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REMIX")
    # DSP RESET PROBE wedges the DSP by design: its control pass sends the
    # boot ROM's protocol into a running payload, whose frame protocol never
    # gets back in step, and the boot does not finish (measured on an MKII,
    # 29 Sep 2026, docs/contributing/FAILURE_MODES.md). A gate that asserts a
    # normal boot, an upload and a park cannot be run on that image.
    if "DSP RESET PROBE" in registry.remix(remix).modules:
        print(f"  [SKIP] verify_remix_switch: {remix} carries DSP RESET PROBE, which stops "
              f"the boot on purpose")
        return 0
    if "REMIX SWITCH" not in registry.remix(remix).modules:
        print(f"  [SKIP] verify_remix_switch: {remix} does not carry REMIX SWITCH")
        return 0
    if not EMU.exists():
        print("  [SKIP] verify_remix_switch: the ColdFire port is not built (make emu-cf)")
        return 0
    C = consts()
    cached = lambda a: a - 0x08000000                  # the port folds the alias; dumps read either
    MBOX, IMG = cached(C["OSW_MBOX"]), cached(C["OSW_IMG"])

    env = dict(os.environ, REMIX=remix, XBUS="1", SPEC="1")
    env.setdefault("BUILD", "0")
    r = subprocess.run([sys.executable, str(ROOT / "tools/build/build_bus.py")], env=env,
                       capture_output=True, text=True, cwd=ROOT)
    if r.returncode:
        sys.exit(f"verify_remix_switch: building {remix} failed:\n{(r.stdout + r.stderr)[-1500:]}")
    work = pathlib.Path(tempfile.mkdtemp(prefix="osswitch."))
    home = work / "home.bin"
    home.write_bytes((ROOT / "out/mainos_bus.bin").read_bytes())
    chain = nm(ROOT / "out/platform/loader.elf")      # the gate is a loader unit
    rt = nm(ROOT / "out/platform/runtime/runtime.elf")
    # the chainloader's body, as osw_load places it: the runtime's own bytes
    lay0 = json.loads((ROOT / "out/platform/layout.json").read_text())
    raw = (ROOT / "out/platform/runtime.raw").read_bytes()
    body = raw[rt["osw_body"] - lay0["base"]:rt["osw_body_end"] - lay0["base"]]
    BODY = cached(C["OSW_BODY"])
    body_f = work / "body.bin"
    body_f.write_bytes(body)
    body_sum = sum(struct.unpack(f">{len(body) // 4}I", body)) & 0xFFFFFFFF
    loader = nm(ROOT / "out/platform/loader.elf")["octabam_bootstrap"]
    stub = C["OSW_STUB"]
    norver = work / "norver.bin"
    stock = STOCK.read_bytes()
    norver.write_bytes(stock[C["OS_VEROFF"]:C["OS_VEROFF"] + 2])  # what NOR holds after a 1.40C flash
    OUT.mkdir(parents=True, exist_ok=True)

    fails = 0

    def check(label, ok, detail=""):
        nonlocal fails
        fails += 0 if ok else 1
        print(f"  [{'PASS' if ok else 'FAIL'}] verify_remix_switch: {label}{'  (' + detail + ')' if detail else ''}")

    def boot(tag, preload, watch, dumps, extra=(), max_instr=150_000_000):
        # A mailbox in memory is what a soft reset leaves: the gate reads
        # RSR SOFT then. A run without one boots from power-on (POR).
        if any(a == MBOX for a, _ in preload) and "--rsr" not in extra:
            extra = [*extra, "--rsr", "0x20"]
        args = [str(EMU), "--image", str(home), "--max", str(max_instr),
                "--watch-pc", ",".join(f"0x{a:x}" for a in watch)]
        if preload:
            args += ["--preload", ";".join(f"0x{a:x}={p}" for a, p in preload)]
        paths = {}
        if dumps:
            spec = []
            for name, (a, n) in dumps.items():
                paths[name] = work / f"{tag}_{name}.bin"
                spec.append(f"0x{a:x},{n}={paths[name]}")
            args += ["--mem-dump", ";".join(spec)]
        args += list(extra)
        out = subprocess.run(args, capture_output=True, text=True, cwd=ROOT).stdout
        (work / f"{tag}.log").write_text(out)
        hits = {}
        for m in re.finditer(r"^\s*\[\s*\d+\] at 0x([0-9a-f]+)", out, re.M):
            a = int(m.group(1), 16)
            hits[a] = hits.get(a, 0) + 1
        return out, hits, {k: p.read_bytes() for k, p in paths.items() if p.exists()}

    # Every boot after `ui` is its own port process on its own inputs and
    # dump files (the card is read, and written only to --card-out): they run
    # side by side, and each scenario's checks run afterwards in order. Cores
    # beyond the first are free in a unit that runs this gate alone
    # (27 Oct 2026: 154 s locally, 83 s of it boots one after another).
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=int(os.environ.get("OSW_WORKERS", min(4, os.cpu_count() or 1))))
    after = []

    def go(*a, **k):
        return pool.submit(boot, *a, **k)

    def mailbox(image, status=0, name=b"TEST.RMX", length=None, check_ok=True):
        n = len(image) if length is None else length
        h = roll(image)
        chk = C["OSW_MAGIC"] ^ n ^ h
        if not check_ok:
            chk ^= 1
        p = work / f"mbox_{len(list(work.glob('mbox_*')))}.bin"
        p.write_bytes(struct.pack(">IIIII", C["OSW_MAGIC"], n, h, chk, status)
                      + b"\0" * 4 + name.ljust(32, b"\0")
                      + struct.pack(">III", 0, len(body) // 4, body_sum))
        return p

    status = lambda mb: mb[C["MB_STATUS"]:C["MB_STATUS"] + 4].decode("latin1")
    magic = lambda mb: struct.unpack(">I", mb[:4])[0]
    ST = {k: struct.pack(">I", C[k]).decode() for k in ("ST_BOOT", "ST_RUN", "ST_NONE", "ST_SIZE",
                                                         "ST_BVER", "ST_HASH", "ST_HUNG")}

    # ---- layout: nothing the platform places lands on the switch's pages --
    lay = json.loads((ROOT / "out/platform/layout.json").read_text())
    END = cached(C["OSW_END"])
    # the runtime, its stage and the units' .bss (never loaded: KITS's
    # library, PLOCKS P2's table) go up from the reserve's base
    top = max(lay.get("stage_end", 0), lay.get("bss_end", 0))
    check("layout: the platform runtime, its stage and .bss end below the mailbox",
          top <= MBOX, f"..0x{top:08x}, mailbox 0x{MBOX:08x}")
    # the modules' DRAM regions come down from the ceiling and step over
    # the stage (platform_build.place_regions); STEM REC's 8 MiB ring has
    # room only above it, and MEMORY then grows the reserve past it
    on = [f"{s} 0x{a:08x}..0x{a + n:08x}" for s, (a, n) in lay.get("regions", {}).items()
          if a < END and MBOX < a + n]
    check("layout: no DRAM region overlaps the stage, and the reserve reaches past it",
          not on and lay.get("ceiling", 0) >= END,
          f"stage 0x{MBOX:08x}..0x{END:08x}, ceiling 0x{lay.get('ceiling', 0):08x}"
          + (f", over it: {', '.join(on)}" if on else ""))

    # ---- ui: the row, the dialog, the load, the reset sequence ------------
    tree = work / "card"
    (tree / "BRAIN" / "REMIXES").mkdir(parents=True)
    (tree / "BRAIN" / "REMIXES" / "ABCDEFGHIJKLMNO.RMX").write_bytes(stock)
    unknown_value = brainfile.Value(99, brainfile.BLOB, b"keep future key")
    unknown_record = brainfile.Record(brainfile.SETTINGS, "absent.module", payload=b"future payload")
    initial = brainfile.File(brainfile.CARD_WORK, [unknown_record,
        brainfile.Record(brainfile.SETTINGS, "octabam.remix-switch", payload=unknown_value.encode())])
    (tree / "BRAIN" / "card.work").write_bytes(initial.encode())
    import emu_card
    card = work / "card.img"
    card.write_bytes(emu_card.build_image(str(tree), size_mb=64))
    lines, t = [], [1500.0]

    def send(line, pause=50.0):
        lines.append(f"{t[0]:.0f} {line}")
        t[0] += pause

    def key(code, pause=150.0):
        send(f"key {code:#x} down", 20.0)
        send(f"key {code:#x} up", pause)

    key(KEY_NO, 250)                                   # the boot's date prompt
    key(KEY_PROJ, 400)                                 # the reset sends the panel `60 02` (both models)
    for _ in range(4):
        key(KEY_DOWN)                                  # root: PROJECT SYSTEM CONTROL MIDI [BRAIN]
    key(KEY_YES, 300)                                  # into BRAIN's pane: the cursor on TEMPLATES
    key(KEY_DOWN)                                      # TEMPLATES, REMIXES
    key(KEY_YES, 400)                                  # its screen: the cursor on the image
    menu_lines = list(lines)
    key(KEY_YES, 600)                                  # STOCK140 picked: the dialog
    key(KEY_YES, 20)                                   # the dialog: boot it
    send(f"wait {MBOX + C['MB_RESET']:#x} 52435220 eq 20000", 20000)
    send("quit")
    script = work / "panel.txt"
    script.write_text("\n".join(lines) + "\n")
    ui_watch = [rt["osw_scan"], rt["osw_pick"], rt["osw_answer"], rt["osw_load"], rt["osw_reset"],
                rt["putpanel"], 0x40022CD4]
    out, hits, d = boot("ui", [(0x3FFC, norver)], ui_watch,
                        {"mbox": (MBOX, 72), "stage": (IMG, len(stock)), "body": (BODY, len(body)),
                         "scanext": (0x460F77B0, 4), "rmxn": (rt["brain_rmx_n"], 4)},
                        extra=["--card", str(card), "--live-script", str(script), "--mkii",
                               "--card-out", str(work / "ui_card.img")],
                        max_instr=4_000_000_000)
    ran = [s for s, a in zip(("osw_scan", "osw_pick", "osw_answer", "osw_load", "osw_reset"), ui_watch)
           if hits.get(a)]
    check("ui: MAIN MENU's scan, the image's row, the dialog's YES, the deferred load and the reset ran",
          len(ran) == 5, "ran: " + ", ".join(ran))
    check("ui: BRAIN's REMIXES screen has one image and the FLASHED heading and selectable name",
          struct.unpack(">I", d.get("rmxn", b"\0\0\0\0"))[0] == 3, d.get("rmxn", b"").hex())
    check("ui: the pane's switch syncs the project first (SYNC TO CARD posted), as OS UPGRADE does",
          hits.get(0x40022CD4, 0) >= 1, f"{hits.get(0x40022CD4, 0)}x")
    check("ui: the reset sends the panel its two start-up bytes (`60 02`) first",
          hits.get(rt["putpanel"]) == 2, f"{hits.get(rt['putpanel'], 0)} byte(s)")
    mb, stage = d.get("mbox", b""), d.get("stage", b"")
    check("ui: the stage reads back equal to ABCDEFGHIJKLMNO.RMX", stage == stock,
          f"{len(stage):,} B")
    # MAIN MENU's rescan borrows the stock dir scan's global name pool and
    # cache and puts them back: the cache's extension is not ours after it
    # (build 15 on the unit left the browsers' listing state rewritten)
    check("ui: the rescan left the stock dir scan's cache as it found it (not \"RMX\")",
          d.get("scanext", b"")[:4] != b"RMX\0", (d.get("scanext") or b"").hex())
    check("ui: the chainloader's body sits in the stage page, its length and sum in the mailbox",
          d.get("body") == body and len(mb) == 72
          and struct.unpack(">II", mb[C["MB_BODYLEN"]:C["MB_BODYLEN"] + 8]) == (len(body) // 4, body_sum),
          f"{len(body)} B, sum 0x{body_sum:08x}")
    ok = (len(mb) == 72 and magic(mb) == C["OSW_MAGIC"]
          and struct.unpack(">III", mb[4:16]) == (len(stock), roll(stock),
                                                   C["OSW_MAGIC"] ^ len(stock) ^ roll(stock))
          and mb[C["MB_NAME"]:].split(b"\0")[0] == b"ABCDEFGHIJKLMNO.RMX")
    check("ui: the mailbox holds its length, hash, check word and name", ok, mb[:40].hex())
    check("ui: the port does not reset, so the switcher reached its RCR fallback and said so",
          mb[C["MB_RESET"]:C["MB_RESET"] + 4] == struct.pack(">I", C["RS_RCR"]),
          mb[C["MB_RESET"]:C["MB_RESET"] + 4].decode("latin1"))
    (work / "ui_mbox.bin").write_bytes(mb)
    (work / "ui_stage.bin").write_bytes(stage)
    files = emu_card.extract_image((work / "ui_card.img").read_bytes())
    saved = next((v for k, v in files.items() if k.lower().lstrip("/") == "brain/card.work"), b"")
    saved_file = brainfile.parse(saved)
    selected = saved_file.find(brainfile.SETTINGS, "octabam.remix-switch")
    check("ui: the selected filename is saved in BRAIN/card.work for the next boot",
          selected is not None and selected.values()[0].data.rstrip(b"\0") == b"ABCDEFGHIJKLMNO.RMX")
    check("ui: saving the choice keeps an absent module's record and an unknown setting byte for byte",
          saved_file.find(brainfile.SETTINGS, "absent.module").encode() == unknown_record.encode()
          and next(v for v in selected.values() if v.key == 99).encode() == unknown_value.encode())
    # Return to FLASHED from the actual pane, including after a bypass.
    clear_lines = menu_lines
    lines.clear(); lines.extend(clear_lines)
    t[0] = float(clear_lines[-1].split()[0]) + 400
    key(KEY_DOWN); key(KEY_DOWN)       # file, FLASHED separator, flashed name
    # Frames stop once the reset is requested: a line timed after it waits 115 s for a frame that never
    # comes (27 Oct 2026). The wait starts 5 ms after the key, before the reset, and the script ends on it.
    key(KEY_YES, 400); key(KEY_YES, 5)
    send(f"wait {MBOX + C['MB_RESET']:#x} 52435220 eq 20000", 20000)
    clear_script = work / "clear.script"
    clear_script.write_text("\n".join(lines) + "\n")
    escape = work / "escape.bin"
    escape.write_bytes(b"\x10")
    f_clear = go("clear", [(0x3ffc, norver), (0x80000200, escape)],
                 [rt["osw_pickhome"], rt["osw_reset"]], {"mbox": (MBOX, 88)},
                 extra=["--card", str(work / "ui_card.img"), "--live-script", str(clear_script), "--mkii",
                        "--card-out", str(work / "cleared.img")], max_instr=4_000_000_000)

    def check_clear():
        out, hits, d = f_clear.result()
        cleared_files = emu_card.extract_image((work / "cleared.img").read_bytes())
        cleared = brainfile.parse(next(v for k, v in cleared_files.items() if k.lower() == "brain/card.work"))
        choice = cleared.find(brainfile.SETTINGS, "octabam.remix-switch")
        check("clear: choosing FLASHED in the pane clears the saved selection and resets without a staged image",
              hits.get(rt["osw_pickhome"], 0) == 1 and hits.get(rt["osw_reset"], 0) == 1
              and not magic(d["mbox"]) and choice is not None and not choice.values()[0].data.strip(b"\0"))
    after.append(check_clear)

    # ---- chain: the memory the ui run left, booted ------------------------
    watch = [0x40000400, chain["osw_chain"], stub, loader]
    f_chain = go("chain", [(0x3FFC, norver), (MBOX, work / "ui_mbox.bin"), (BODY, body_f),
                           (IMG, work / "ui_stage.bin")],
                 watch, {"site": (0x40000412, 6), "mbox": (MBOX, 72)})

    def check_chain():
        out, hits, d = f_chain.result()
        check("chain: the chainloader ran, the stub ran from the stage, stock's entry ran again",
              hits.get(chain["osw_chain"]) == 1 and hits.get(stub) == 1 and hits.get(0x40000400) == 2,
              f"chain {hits.get(chain['osw_chain'], 0)}, stub {hits.get(stub, 0)}, entry {hits.get(0x40000400, 0)}")
        check("chain: the home image's loader never ran", not hits.get(loader),
              f"{hits.get(loader, 0)}x")
        check("chain: 0x40000412 holds stock's `movea.l #0x48000000,%sp` again",
              d.get("site") == bytes.fromhex("2e7c48000000"), (d.get("site") or b"").hex())
        check("chain: the staged OS reached the RTOS handoff", "HANDOFF" in out)
    after.append(check_chain)

    # ---- self: the home image as its own target ---------------------------
    homeb = home.read_bytes()
    stage_self = work / "stage_self.bin"
    stage_self.write_bytes(homeb)
    f_self = go("self", [(0x3FFC, norver), (MBOX, mailbox(homeb, name=b"HOME.RMX")), (BODY, body_f),
                         (IMG, stage_self)], watch, {"mbox": (MBOX, 72)})

    def check_self():
        out, hits, d = f_self.result()
        mb = d.get("mbox", b"\0" * 72)
        check("self: status RUN after the handover, the mailbox spent, the loader ran once",
              status(mb) == ST["ST_RUN"] and magic(mb) == 0 and hits.get(loader) == 1
              and hits.get(chain["osw_chain"]) == 2 and "HANDOFF" in out,
              f"status {status(mb)!r}, magic {magic(mb):#x}, loader {hits.get(loader, 0)}, "
              f"chain {hits.get(chain['osw_chain'], 0)}")
        # The hang watchdog: armed by the body for a target that carries the
        # mark, then disarmed by that target's boot post (osw.inc).
        cw = [int(v, 16) for v in re.findall(r"^cwcr\s+: 0xfc040016 <- (0x[0-9a-f]+|0)\b", out, re.M)]
        check("self: the body arms the hang watchdog for a target that carries the mark",
              cw == [C["CWCR_ARM"]], " ".join(hex(v) for v in cw))
    after.append(check_self)

    # ---- the refusals: each boots the home image -------------------------
    def refused(tag, preload, want, then=None):
        f = go(tag, preload, watch, {"mbox": (MBOX, 72)})

        def run():
            out, hits, d = f.result()
            mb = d.get("mbox", b"\0" * 72)
            check(f"{tag}: status {want.strip()}, the normal boot, no stub",
                  status(mb) == ST[want] and not hits.get(stub) and hits.get(loader) == 1
                  and "HANDOFF" in out,
                  f"status {status(mb)!r}, stub {hits.get(stub, 0)}, loader {hits.get(loader, 0)}")
            if then:
                then(mb)
        after.append(run)

    stage_stock = work / "stage_stock.bin"
    stage_stock.write_bytes(stock)
    refused("none", [(0x3FFC, norver)], "ST_NONE")
    bad = bytearray(stock)
    bad[len(bad) // 2] ^= 0x01
    stage_bad = work / "stage_bad.bin"
    stage_bad.write_bytes(bytes(bad))
    refused("hash", [(0x3FFC, norver), (MBOX, mailbox(stock)), (BODY, body_f), (IMG, stage_bad)], "ST_HASH",
            lambda mb: check("hash: the mailbox is spent (one-shot)", magic(mb) == 0, f"{magic(mb):#x}"))
    refused("bver", [(MBOX, mailbox(stock)), (BODY, body_f), (IMG, stage_stock)], "ST_BVER")
    refused("size", [(0x3FFC, norver), (MBOX, mailbox(stock, length=C["OSW_MAXLEN"] + 4)), (BODY, body_f),
                     (IMG, stage_stock)], "ST_SIZE")
    # the ROM gate runs the body only whole: one flipped byte and it boots on
    body_bad = work / "body_bad.bin"
    bb = bytearray(body)
    bb[len(bb) // 2] ^= 0x01
    body_bad.write_bytes(bytes(bb))
    refused("body", [(0x3FFC, norver), (MBOX, mailbox(stock)), (BODY, body_bad), (IMG, stage_stock)], "ST_HASH",
            lambda mb: check("body: the mailbox is spent before the body is checked", magic(mb) == 0, f"{magic(mb):#x}"))
    # ---- boot: a power-on with images on the card loads as stock does -----
    # A power-on as the unit has it (--boot-load): the names in battery
    # SRAM before the mount, the harness posts nothing, so the one LOAD
    # PROJECT is the firmware's own. The card: a set with its AUDIO folder
    # and an empty project, and three images in /BRAIN/REMIXES/. Nothing of
    # REMIX SWITCH runs before the project loads (PR #542's power-on picker
    # was not taken, 8 Oct 2026).
    from remix import brain as _brain
    self_name = _brain.image_name(remix, env["BUILD"])
    btree = work / "bootcard"
    (btree / "OSW" / "AUDIO").mkdir(parents=True)
    (btree / "OSW" / "P").mkdir()
    (btree / "BRAIN" / "REMIXES").mkdir(parents=True)
    (btree / "BRAIN" / "REMIXES" / f"{self_name}.RMX").write_bytes(homeb)
    (btree / "BRAIN" / "REMIXES" / "OTHER.RMX").write_bytes(homeb)
    (btree / "BRAIN" / "REMIXES" / "ABCDEFGHIJKLMNO.RMX").write_bytes(stock)
    bcard = work / "bootcard.img"
    bcard.write_bytes(emu_card.build_image(str(btree), size_mb=64))
    POST, HANDLER = 0x40023c7c, 0x40085336
    bw = {"dialog": 0x4006D57C, "post": POST, "handler": HANDLER,
          "osw_scan": rt["osw_scan"], "osw_load": rt["osw_load"]}
    name_of = {a: k for k, a in bw.items()}
    f_boot = go("boot", [(0x3FFC, norver)], list(bw.values()), {},
                extra=["--card", str(bcard), "--mount", "--boot-load", "--set", "/OSW", "--project", "P",
                       "--mkii", "--load-ms", "20000"], max_instr=3_000_000_000)

    def check_boot():
        out, hits, _ = f_boot.result()
        seq = [name_of.get(int(m.group(1), 16)) for m in re.finditer(r"^\s*\[\s*\d+\] at 0x([0-9a-f]+)", out, re.M)]
        seq = [x for x in seq if x]
        # stock's own dialogs (the empty project's) come after the load
        check("boot: a power-on with images in /BRAIN/REMIXES/ posts LOAD PROJECT and loads it",
              "post" in seq and "handler" in seq and seq.index("post") < seq.index("handler"), " ".join(seq))
        check("boot: nothing of REMIX SWITCH runs before it: no dialog before the post, no scan, no image load",
              ("dialog" not in seq or seq.index("dialog") > seq.index("post")) and "osw_scan" not in seq
              and "osw_load" not in seq, " ".join(seq))
    after.append(check_boot)

    # A real power-on starts in HOME again with fresh DRAM, and must read
    # the filename the manual switch saved. No mailbox is carried over.
    (btree / "BRAIN" / "card.work").write_bytes(saved)
    (work / "autocard.img").write_bytes(emu_card.build_image(str(btree), size_mb=64))
    autoscript = work / "auto.script"
    autoscript.write_text(f"0 wait {MBOX + C['MB_RESET']:#x} 52435220 eq 4000\n4000 quit\n")
    aw = [rt["osw_load"], rt["osw_reset"], rt["osw_bootproject"], rt["osw_bootfiles"], HANDLER, 0x40022cd4]

    def auto(tag, preload=(), cardname="autocard.img", after_boot=None, extra=()):
        def run():
            if after_boot:
                after_boot.result()     # remembered reads the battery RAM `escape` dumped
            return boot(tag, [(0x3ffc, norver), *preload], aw,
                        {"mbox": (MBOX, 88), "stage": (IMG, len(stock)), "cs1": (0x10000000, 0x100000)},
                        extra=["--card", str(work / cardname), "--boot-load", "--set", "/OSW", "--project", "P",
                               "--mkii", "--load-ms", "2000", "--live-script", str(autoscript), *extra],
                        max_instr=4_000_000_000)
        return pool.submit(run)

    f_auto = auto("automatic")
    f_escape = auto("escape", [(0x80000200, escape)])
    f_remembered = auto("remembered", [(0x10000000, work / "escape_cs1.bin")], after_boot=f_escape)
    already = work / "already.bin"
    already.write_bytes(b"\0" * C["MB_STATUS"] + struct.pack(">I", C["ST_BOOT"]))
    f_already = auto("already", [(MBOX, already)])
    # The hang watchdog reset the unit (RSR WDRCORE) while the staged image
    # booted: the gate records HUNG and the saved choice is not tried again.
    f_hung = auto("hung", [(MBOX, already)], extra=["--rsr", "0x02"])
    # Switched off while the staged image booted: the next power-on finds
    # the chainloader's BOOT and records HUNG, not a handover.
    f_cold = auto("cold", [(MBOX, already)], extra=["--rsr", "0x08"])
    # Missing target: hold no engine job forever and do not erase the choice.
    (btree / "BRAIN" / "REMIXES" / "ABCDEFGHIJKLMNO.RMX").unlink()
    (work / "missing.img").write_bytes(emu_card.build_image(str(btree), size_mb=64))
    f_missing = auto("missing", cardname="missing.img")
    malformed = brainfile.File(brainfile.CARD_WORK, [brainfile.Record(
        brainfile.SETTINGS, "octabam.remix-switch",
        payload=brainfile.Value(1, brainfile.BLOB, b"../ABCDEFGHIJKLMNO.RMX".ljust(24, b"\0")).encode())])
    (btree / "BRAIN" / "card.work").write_bytes(malformed.encode())
    (work / "malformed.img").write_bytes(emu_card.build_image(str(btree), size_mb=64))
    f_malformed = auto("malformed", cardname="malformed.img")

    def check_auto():
        out, hits, d = f_auto.result()
        check("automatic: a fresh boot restores the selected image from the card before the project load, without a sync",
              hits.get(rt["osw_load"], 0) == 1 and hits.get(rt["osw_reset"], 0) == 1
              and not hits.get(HANDLER) and not hits.get(0x40022cd4) and d.get("stage") == stock
              and magic(d["mbox"]) == C["OSW_MAGIC"])
        out, hits, d = f_escape.result()
        check("escape: STARTUP MENU > EXIT skips the saved remix and loads the project in FLASHED",
              not hits.get(rt["osw_load"]) and hits.get(HANDLER, 0) >= 1
              and d["mbox"][C["MB_ESCAPE"] + 3] == 0x10)
        out, hits, d = f_remembered.result()
        check("remembered: the card remembered in battery RAM restores the selection through LOADING FILES",
              hits.get(rt["osw_bootfiles"], 0) >= 1 and hits.get(rt["osw_reset"], 0) == 1
              and not hits.get(HANDLER) and d.get("stage") == stock)
        out, hits, d = f_already.result()
        check("already: the selected image's boot never recursively switches again",
              not hits.get(rt["osw_load"]) and hits.get(HANDLER, 0) >= 1 and status(d["mbox"]) == ST["ST_RUN"])
        cw = [int(v, 16) for v in re.findall(r"^cwcr\s+: 0xfc040016 <- (0x[0-9a-f]+|0)\b", out, re.M)]
        check("already: the staged image's boot post disarms the hang watchdog before the project loads",
              bool(cw) and set(cw) == {0}, " ".join(hex(v) for v in cw))
        out, hits, d = f_hung.result()
        check("hung: after a watchdog reset the gate records HUNG, keeps the flashed image and loads its project",
              not hits.get(rt["osw_load"]) and hits.get(HANDLER, 0) >= 1 and status(d["mbox"]) == ST["ST_HUNG"],
              f"status {status(d['mbox'])!r}")
        out, hits, d = f_cold.result()
        check("cold: a power-on that finds BOOT records HUNG, keeps the flashed image and loads its project",
              not hits.get(rt["osw_load"]) and hits.get(HANDLER, 0) >= 1 and status(d["mbox"]) == ST["ST_HUNG"],
              f"status {status(d['mbox'])!r}")
        out, hits, d = f_missing.result()
        check("missing: an unavailable target falls back to FLASHED and releases the project load",
              hits.get(rt["osw_load"], 0) == 1 and not hits.get(rt["osw_reset"]) and hits.get(HANDLER, 0) >= 1)
        out, hits, d = f_malformed.result()
        check("malformed: an invalid stored filename is ignored and the flashed project loads",
              not hits.get(rt["osw_load"]) and hits.get(HANDLER, 0) >= 1)
    after.append(check_auto)

    # ---- dsp: park the running cores, boot them through the loaders --------
    B = 0x40000400
    # the payloads' addresses and lengths are read from the image: the 64-id layout adds a record to each and moves B
    # (tools/build/idspace.py); the boot blobs and their start addresses are the same in both layouts
    import idspace  # noqa: E402
    (a_va, a_len), (b_va, b_len) = idspace.payloads(homeb)
    blobs = {"bootA": (0x400E21E0, 0x96), "payA": (a_va, a_len),
             "bootB": (0x400E2276, 0xAE), "payB": (b_va, b_len)}   # dsp_modmap, 32-id: 0x136CB and 0x12D05 long
    at, where, cmds = 0x41300000, {}, ["frame on", "run 300", "frame off", "run 20"]
    for k, (a, n) in blobs.items():
        where[k] = at
        for o in range(0, n, 4096):
            m = min(4096, n - o)
            cmds.append(f"poke {at + o:#x} " + homeb[a - B + o:a - B + o + m].hex())
        at = (at + n + 0xFF) & ~0xFF
    cmds += [f"call {rt['osw_park']:#x}",
             "poke 0xfc0a400c 00", "poke 0x20000000 0081",
             f"call 0x40001d4c {where['bootA']:#x} 0x96 0x31000", f"call 0x40001b18 {where['payA']:#x}",
             "poke 0xfc0a400c 01", "poke 0x20000000 0081",
             f"call 0x40001d4c {where['bootB']:#x} 0xae 0x32000", f"call 0x40001b18 {where['payB']:#x}",
             "run 5", "dsp pcwatch", "quit"]

    def interactive(pcwatch):
        r = subprocess.run([str(EMU), "--image", str(home), "--preload", f"0x3ffc={norver}", "--dsp",
                            "--dsp-pcwatch", pcwatch, "--interactive"],
                           input="\n".join(cmds) + "\n", capture_output=True, text=True, cwd=ROOT)
        (work / ("dsp_" + pcwatch.replace(":", "_") + ".log")).write_text(r.stdout + r.stderr)
        oks = [l for l in r.stdout.splitlines() if l.startswith(("ok d0=", "err"))]
        w = [l for l in r.stdout.splitlines() if l.startswith("dsp n=")]
        arrivals = len(w[-1].split()) - 2 if w else 0
        return oks, arrivals

    f_dsp = {pc: pool.submit(interactive, pc) for pc in ("0:0x30000", "1:0x38000")}

    # ---- quiesce: no reset while the DSP's frames have stopped -------------
    # osw_quiesce masks the interrupts only once a frame has arrived; with the
    # frames stopped (a stalled DSP, which takes no park and hangs the next
    # image's upload) it returns Z set and osw_reset refuses the switch.
    def quiesce():
        q = f"call {rt['osw_quiesce']:#x}"
        r = subprocess.run([str(EMU), "--image", str(home), "--preload", f"0x3ffc={norver}", "--interactive"],
                           input="\n".join(["frame on", "run 300", q, "frame off", "run 20", q, "quit"]) + "\n",
                           capture_output=True, text=True, cwd=ROOT)
        (work / "quiesce.log").write_text(r.stdout + r.stderr)
        return [l for l in r.stdout.splitlines() if l.startswith(("ok d0=", "err"))]
    f_quiesce = pool.submit(quiesce)
    for run in after:
        run()
    qs = f_quiesce.result()
    check("quiesce: with frames arriving osw_quiesce masks and returns ready; with them stopped it refuses",
          qs == ["ok d0=0x1", "ok d0=0"], "; ".join(qs))
    res = {pc: f.result() for pc, f in f_dsp.items()}
    oks = res["0:0x30000"][0]
    # osw_park's d0: bits 1..0 the cores that took the command, 3..2 / 5..4
    # the words drained from each one's host-side receive register. The
    # record sender (0x40001b18) returns 1 when its final echo was 3 and 0
    # when it abandoned the upload -- which its caller never checks.
    park = int(oks[0].split("=")[1], 16) if oks and oks[0].startswith("ok d0=") else 0
    check("dsp: both cores took the park command, every upload step returned, both record walks completed",
          len(oks) == 5 and park & 3 == 3 and all(o.startswith("ok") for o in oks)
          and oks[2] == "ok d0=0x1" and oks[4] == "ok d0=0x1", "; ".join(oks))
    check("dsp: through the parked loaders and the stock bootstraps each core entered its payload's start again (P:$30000, P:$38000)",
          all(res[pc][1] >= 2 for pc in res),
          ", ".join(f"{pc} x{res[pc][1]}" for pc in res))

    if fails:
        print(f"  verify_remix_switch: logs in {work}")
    else:
        import shutil
        shutil.rmtree(work, ignore_errors=True)       # a 64 MB card and three stages per run
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
