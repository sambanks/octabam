"""Host regressions for independent LINK masks, clipboard freshness and MIDI ownership."""

import ctypes
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = """
unsigned PAD_HELD, EDIT_HELD, LAST_PAD[8], lk_target_override, lk_background;
unsigned lk_record_step = ~0u, events, releases;
unsigned char lk_bank[4096];
unsigned nl_voice_native(unsigned a,unsigned b,unsigned c,unsigned d){return a;}
void lk_midi_pad(unsigned pad,unsigned on){events++;if(!on)releases++;}
void lk_release_one(unsigned t){}
void lk_record_begin(unsigned t){}
void lk_record_end(void){}
"""
with tempfile.TemporaryDirectory(prefix="locks-review-") as temp:
    p = Path(temp)
    (p / "fixture.c").write_text(FIXTURE)
    subprocess.run(
        [
            "gcc",
            "-shared",
            "-fPIC",
            "-O2",
            "-w",
            str(p / "fixture.c"),
            *[
                str(ROOT / f)
                for f in (
                    "modules/neighbour-link/runtime.c",
                    "modules/locks/link.c",
                    "modules/locks/midi-map.c",
                )
            ],
            "-o",
            str(p / "test.so"),
        ],
        check=True,
    )
    libc = ctypes.CDLL(None)
    libc.mmap.restype = ctypes.c_void_p
    for address, size in (
        (0x40000000, 0x2000000),
        (0x46000000, 0x1000000),
        (0x80000000, 0x10000),
        (0x10000000, 0x1000000),
    ):
        assert libc.mmap(ctypes.c_void_p(address), size, 3, 0x32, -1, 0) == address
    lib = ctypes.CDLL(str(p / "test.so"))

    def byte(a, v=None):
        x = ctypes.c_ubyte.from_address(a)
        if v is not None:
            x.value = v
        return x.value

    def word(a, v):
        ctypes.c_uint.from_address(a).value = v

    base = 0x400E21E0
    word(0x46C82456, base)
    word(0x80000012, 0)

    def setup(part):
        byte(0x80000003, part)
        byte(base + 6322 * part + 0x8EDA3, 3)
        byte(base + 6322 * part + 0x8EF6C + 30, 1)

    for pattern, part in ((0, 0), (1, 0), (1, 1)):
        setup(part)
        byte(0x80000004, pattern)
        src = base + 36568 * pattern
        dst = src + 2330
        byte(src, 13 + part)
        byte(src + 0x50, 64)
        byte(src + 0x51, 1)
        byte(dst + 0x50, 7)
        byte(dst + 0x51, 4)
        lib.nl_tick()
        assert byte(dst) == byte(src)
        assert (byte(dst + 0x50), byte(dst + 0x51)) == (7, 4)
        byte(0x100B14CC, 1)
        byte(dst, 21)
        lib.nl_tick()
        assert byte(src) == 21 and byte(src + 0x50) == 64 and byte(src + 0x51) == 1
        lib.nl_record_sync(0)
        assert (byte(dst + 0x50), byte(dst + 0x51)) == (7, 4)
        word(0x80000012, 1)
        byte(src, 31)
        lib.nl_tick()
        assert byte(dst) == 21
        word(0x80000012, 0)
        byte(0x100B14CC, 0)
        lib.nl_tick()
        assert byte(dst) == 31
        byte(base + 6322 * part + 0x8EF6C + 30, 0)
        lib.nl_tick()
        byte(src, 44)
        lib.nl_tick()
        assert (
            byte(dst) == 31
        )  # Documented destructive link: unlink retains the copied trigs.
    setup(0)
    byte(0x80000004, 0)
    bank = (ctypes.c_ubyte * 4096).in_dll(lib, "lk_bank")
    bank[0], bank[32] = 10, 11
    lib.bl_clip(0x29, 0, 0)
    bank[64] = 22
    lib.bl_clip(0x29, 0, 2)
    bank[256], bank[288] = 99, 88
    lib.bl_clip(0x27, 1, 0)
    assert (bank[256], bank[288]) == (22, 88)
    byte(0x8000004B, 3)
    byte(0x80000063, 6)
    msg = (ctypes.c_ubyte * 3)(48, 100, 0)
    lib.lkm_on(1, 0, msg)
    lib.lkm_on(1, 1, msg)
    releases = ctypes.c_uint.in_dll(lib, "releases")
    before = releases.value
    lib.lkm_off((ctypes.c_ubyte * 3)(0x80, 48, 0))
    assert releases.value == before
    lib.lkm_off((ctypes.c_ubyte * 3)(0x81, 48, 0))
    assert releases.value == before + 2
print(
    "PASS LINK settings/pattern/Part/MIDI/unlink, fresh clipboard and cross-channel note ownership"
)
