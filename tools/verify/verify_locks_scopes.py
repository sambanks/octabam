"""Host test of the contributed C scope engine, not a Python reimplementation."""

from pathlib import Path
import ctypes, subprocess, tempfile

root = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix="locks-scope-") as tmp:
    p = Path(tmp)
    (p / "fixture.c").write_text("unsigned char lk_bank[4096];")
    subprocess.run(
        [
            "gcc",
            "-shared",
            "-fPIC",
            "-O2",
            str(root / "modules/locks/persistence.c"),
            str(p / "fixture.c"),
            "-o",
            str(p / "scopes.so"),
        ],
        check=True,
    )
    lib = ctypes.CDLL(str(p / "scopes.so"))
    buf = (ctypes.c_ubyte * 4096).in_dll(lib, "lk_bank")
    lib.lks_reset()
    expected = {}
    for bank in range(16):
        for part in range(4):
            assert lib.lks_select(bank, part) == 1
            assert set(buf) == {255}
            val = bank * 4 + part
            buf[val] = val
            lib.lks_edit()
            lib.lks_part_save(bank, part)
            expected[bank, part] = bytes(buf)
    for bank in range(16):
        for part in range(4):
            lib.lks_select(bank, part)
            assert bytes(buf) == expected[bank, part]
            buf[100] = 99
            lib.lks_edit()
            lib.lks_part_reload(bank, part)
            assert bytes(buf) == expected[bank, part]
    # Each kit has independent saved state even when its slot is reused.
    saved = {}
    for kit in range(255):
        lib.lks_select(0, 0)
        for j in range(4096):
            buf[j] = (kit + j) % 128
        lib.lks_edit()
        lib.lks_scope_save(kit, 0, 0)
        saved[kit] = bytes(buf)
    for kit in range(255):
        lib.lks_scope_stage(kit, 0, 0)
        lib.lks_select(0, 0)
        assert bytes(buf) == saved[kit]
    # A background stage cannot replace the visible editor bank.
    before = bytes(buf)
    lib.lks_scope_stage(3, 4, 1)
    assert bytes(buf) == before
    lib.lks_scope_clone(7, 8)
    lib.lks_scope_reload(8, 0, 0)
    assert bytes(buf) == saved[7]
    lib.lks_part_clear(0, 0)
    assert set(buf) == {255}
    lib.lks_part_reload(0, 0)
    assert bytes(buf) == saved[7]
    for kit in (6, 7, 9, 254):
        lib.lks_scope_reload(kit, 0, 0)
        assert bytes(buf) == saved[kit]
    assert lib.lks_select(16, 0) == 0 and lib.lks_select(0, 4) == 0
    # Reboot/file round-trip with corruption rejected before state mutation.
    lib.lks_encode.restype = ctypes.c_uint
    n = lib.lks_encode(None, 0)
    image = (ctypes.c_ubyte * n)()
    assert lib.lks_encode(image, n) == n
    lib.lks_reset()
    assert lib.lks_decode(image, n) == 1
    for kit in (0, 7, 8, 128, 254):
        lib.lks_scope_reload(kit, 0, 0)
        assert bytes(buf) == (saved[7] if kit == 8 else saved[kit])
    before = bytes(buf)
    image[-1] ^= 1
    assert lib.lks_decode(image, n) == 0 and bytes(buf) == before
    print(
        "PASS sparse sidecar round-trip/reboot and CRC refusal without state mutation;",
        n,
        "bytes",
    )
    print(
        "PASS actual C: 64 isolated Parts, 255 isolated Kits, save/reload, background staging, clone, clear, invalid IDs"
    )
