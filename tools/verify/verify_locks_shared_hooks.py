"""Selection ledger + instruction-level tests of the shared LED bridge."""

from pathlib import Path
import dataclasses, runpy, subprocess, tempfile, sys, json

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from remix import registry, ledger
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
from unicorn.m68k_const import *

base = registry.remix("locks-neighbor-link")
known = registry.modules()
peers = [
    "MIDI SCENES",
    "SCALES",
    "MIDI LOOPBACK",
    "MIDI FOLLOW",
    "MUTE_MODES",
    "PLAY MODES",
    "TRIG MUTE",
    "CHORDS FACTORY",
    "BLACKPYRAMIDS_303",
    "VARISPEED",
]
results = []
for peer in peers:
    if peer not in known:
        results.append((peer, ["not registered"]))
        continue
    keys = set(base.modules) | {peer}
    while True:
        more = {dep for k in keys for dep in known[k].requires} - keys
        if not more:
            break
        keys |= more
    r = dataclasses.replace(base, modules=tuple(sorted(keys)))
    bound = registry.bound(r)
    issues = ledger.check([bound[k] for k in r.modules])
    own = [x for x in issues if "locks" in x.lower() or "neighbour-link" in x.lower()]
    assert not own, (peer, own)
    results.append((peer, issues))
tool = "m68k-elf-"
with tempfile.TemporaryDirectory(prefix="locks-hook-") as tmp:
    p = Path(tmp)
    for bp in range(2):
        for ch in range(2):
            (p / "remix.inc").write_text(f".set LKS_BP,{bp}\n.set LKS_CHORDS,{ch}\n")
            subprocess.run(
                [
                    tool + "as",
                    "-mcpu=5475",
                    "-I",
                    str(p),
                    "-o",
                    str(p / "unit.o"),
                    str(ROOT / "modules/locks/shared-leds.s"),
                ],
                check=True,
            )
            subprocess.run(
                [
                    tool + "ld",
                    "-Ttext=0x47000000",
                    "--defsym=lk_leds=0x47001000",
                    "--defsym=ch_kbd_pass=0x47001010",
                    "--defsym=ot_led_hook=0x47001020",
                    "--defsym=ch_lbl_list=0x47001030",
                    "--defsym=ch_lbl_bar=0x47001040",
                    "--defsym=lks_mode_names=0x47001050",
                    "-o",
                    str(p / "unit.elf"),
                    str(p / "unit.o"),
                ],
                check=True,
                stderr=subprocess.DEVNULL,
            )
            subprocess.run(
                [
                    tool + "objcopy",
                    "-O",
                    "binary",
                    str(p / "unit.elf"),
                    str(p / "unit.bin"),
                ],
                check=True,
            )
            for midi in (0, 1):
                for mode in range(8):
                    u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
                    u.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
                    for a, n in [
                        (0x47000000, 0x10000),
                        (0x46000000, 0x1000000),
                        (0x80000000, 0x10000),
                    ]:
                        u.mem_map(a, n)
                    u.mem_write(0x47000000, (p / "unit.bin").read_bytes())
                    u.mem_write(0x80000012, midi.to_bytes(4, "big"))
                    u.mem_write(0x460D16F0, mode.to_bytes(4, "big"))
                    u.reg_write(UC_M68K_REG_D0, 0x12345678)
                    u.reg_write(UC_M68K_REG_A7, 0x47008000)
                    target = (
                        0x47001010
                        if midi and ch
                        else 0x47001020
                        if not midi and mode != 6 and bp
                        else 0x47001000
                    )
                    u.emu_start(0x47000000, target, count=1000)
                    assert u.reg_read(UC_M68K_REG_PC) == target
                    assert (
                        u.reg_read(UC_M68K_REG_D0) == 0x12345678
                        and u.reg_read(UC_M68K_REG_A7) == 0x47008000
                    )
    # CHORDS label lookups: audio uses the extended LOCKS table; MIDI keeps
    # the original CHORDS routine. Test both entrypoints and preserved stack.
    for name, stub, resume, reg in [
        ("lks_shared_list", 0x47001030, 0x40035A00, UC_M68K_REG_D6),
        ("lks_shared_bar", 0x47001040, 0x4003604C, UC_M68K_REG_A0),
    ]:
        nm = subprocess.check_output([tool + "nm", str(p / "unit.elf")], text=True)
        sy = {
            x.split()[2]: int(x.split()[0], 16)
            for x in nm.splitlines()
            if len(x.split()) == 3
        }
        for midi in (0, 1):
            u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
            u.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
            for a, n in [
                (0x47000000, 0x10000),
                (0x40000000, 0x100000),
                (0x80000000, 0x10000),
            ]:
                u.mem_map(a, n)
            u.mem_write(0x47000000, (p / "unit.bin").read_bytes())
            u.mem_write(0x80000012, midi.to_bytes(4, "big"))
            u.reg_write(reg, 0x12345678)
            u.reg_write(UC_M68K_REG_A7, 0x47008000)
            target = stub if midi else resume
            u.emu_start(sy[name], target, count=1000)
            assert (
                u.reg_read(UC_M68K_REG_PC) == target
                and u.reg_read(UC_M68K_REG_A7) == 0x47008000
            )
            assert u.reg_read(reg) == (0x12345678 if midi else 0x47001050)
    # NEIGHBOR voice bridge: original entry stack/arguments reach either the
    # stock prologue or BLACKPYRAMIDS' existing handler, with scratch restored.
    for bp in (0, 1):
        (p / "remix.inc").write_text(f".set NL_BP,{bp}\n")
        subprocess.run(
            [
                tool + "as",
                "-mcpu=5475",
                "-I",
                str(p),
                "-o",
                str(p / "voice.o"),
                str(ROOT / "modules/neighbour-link/entry.s"),
            ],
            check=True,
        )
        subprocess.run(
            [
                tool + "ld",
                "-Ttext=0x47000000",
                "--defsym=nl_trigger=0x47001060",
                "--defsym=nl_tick=0x47001070",
                "--defsym=ot_live_req_hook=0x47001080",
                "-o",
                str(p / "voice.elf"),
                str(p / "voice.o"),
            ],
            check=True,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            [
                tool + "objcopy",
                "-O",
                "binary",
                str(p / "voice.elf"),
                str(p / "voice.bin"),
            ],
            check=True,
        )
        u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
        u.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
        for a, n in [(0x47000000, 0x10000), (0x40000000, 0x100000)]:
            u.mem_map(a, n)
        u.mem_write(0x47000000, (p / "voice.bin").read_bytes())
        sp = 0x47008000
        words = [0x4700FFF0, 3, 29, 1, 0xFFFFFFFF]
        u.mem_write(sp, b"".join(v.to_bytes(4, "big") for v in words))
        saved = {
            UC_M68K_REG_D0: 0x11112222,
            UC_M68K_REG_D1: 0x33334444,
            UC_M68K_REG_A0: 0x55556666,
            UC_M68K_REG_A1: 0x77778888,
        }
        for r, v in saved.items():
            u.reg_write(r, v)
        u.reg_write(UC_M68K_REG_A7, sp)
        seen = []

        def trig(uc, a, z, d):
            if a != 0x47001060:
                return
            ss = uc.reg_read(UC_M68K_REG_A7)
            seen.append(bytes(uc.mem_read(ss + 4, 16)))
            for r in saved:
                uc.reg_write(r, 0x98765432)
            uc.reg_write(UC_M68K_REG_D0, 3)
            uc.reg_write(UC_M68K_REG_PC, int.from_bytes(uc.mem_read(ss, 4), "big"))
            uc.reg_write(UC_M68K_REG_A7, ss + 4)

        u.hook_add(UC_HOOK_CODE, trig)
        target = 0x47001080 if bp else 0x40005038
        u.emu_start(0x47000000, target, count=1000)
        assert u.reg_read(UC_M68K_REG_PC) == target
        assert seen == [b"".join(v.to_bytes(4, "big") for v in words[1:])]
        assert bytes(u.mem_read(sp + 4, 16)) == seen[0]
        assert all(u.reg_read(r) == v for r, v in saved.items())
        assert u.reg_read(UC_M68K_REG_A7) == (sp if bp else sp - 24)
print(
    "PASS 64 LED, 4 CHORDS name lookup and 2 native/BP voice-entry cases; stack, arguments and scratch preserved"
)
print(json.dumps(results, indent=2))
