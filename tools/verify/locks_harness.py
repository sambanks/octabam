from pathlib import Path
import subprocess, struct
from unicorn import *
from unicorn.m68k_const import *

p = Path(__file__).resolve().parents[2]
nm = subprocess.check_output(
    ["m68k-elf-nm", "-n", str(p / "out/platform/runtime/runtime.elf")], text=True
)
sy = {
    x.split()[2]: int(x.split()[0], 16) for x in nm.splitlines() if len(x.split()) == 3
}
u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
u.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
for a, n in [
    (0x40000000, 0x2000000),
    (0x46000000, 0x1000000),
    (0x47000000, 0x10000),
    (0x80000000, 0x10000),
    (0x10000000, 0x1000000),
]:
    u.mem_map(a, n)
u.mem_write(0x40000400, (p / "out/mainos_bus.bin").read_bytes())
u.mem_write(0x40A955E0, (p / "out/platform/runtime/runtime.bin").read_bytes())


def put(a, v):
    u.mem_write(a, struct.pack(">I", v & 0xFFFFFFFF))


def get(a):
    return int.from_bytes(u.mem_read(a, 4), "big")


done = 0x4700FFF0
stops = {done}
pal = []


def hook(uc, a, z, d):
    if a in stops:
        uc.emu_stop()
        return
    sp = uc.reg_read(UC_M68K_REG_A7)
    if a == 0x40013368:
        pal.append(tuple(get(sp + 4 + 4 * i) for i in range(5)))
    elif a == 0x40007960:
        dst = get(sp + 4)
        n = get(sp + 16)
        for i in range(2 * n):
            put(dst + 4 * i, 0x10000000)
    elif a not in [
        0x40097460,
        0x4004581C,
        0x400133CC,
        0x40006820,
        0x4003125C,
        0x4004D948,
        0x400418E0,
        0x4007E998,
        sy["lk_ensure"] if globals().get("fixture_stub_ensure", True) else -1,
    ]:
        return
    uc.reg_write(UC_M68K_REG_PC, get(sp))
    uc.reg_write(UC_M68K_REG_A7, sp + 4)


u.hook_add(UC_HOOK_CODE, hook)


def call(n, *args):
    stops.clear()
    stops.add(done)
    sp = 0x47008000
    put(sp, done)
    for i, v in enumerate(args):
        put(sp + 4 + 4 * i, v)
    u.reg_write(UC_M68K_REG_A7, sp)
    u.emu_start(sy[n], 0, count=10000000)
    assert u.reg_read(UC_M68K_REG_PC) == done, n
    assert u.reg_read(UC_M68K_REG_A7) == sp + 4, n
    return u.reg_read(UC_M68K_REG_D0)
