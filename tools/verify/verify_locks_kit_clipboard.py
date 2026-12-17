"""Run clipboard semantics in the real C engine (no model substitute)."""

from pathlib import Path
import ctypes, subprocess, tempfile

root = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix="locks-clip-") as tmp:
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
            str(p / "clip.so"),
        ],
        check=True,
    )
    lib = ctypes.CDLL(str(p / "clip.so"))
    b = (ctypes.c_ubyte * 4096).in_dll(lib, "lk_bank")

    def select(k):
        lib.lks_scope_stage(k, 0, 0)
        lib.lks_select(0, 0)

    def seed(k, v):
        select(k)
        b[3] = v
        lib.lks_edit()
        lib.lks_scope_save(k, 0, 0)

    lib.lks_reset()
    seed(1, 11)
    seed(2, 22)
    seed(3, 33)
    select(1)
    b[3] = 44
    lib.lks_edit()
    lib.lks_scope_clip(1)
    b[3] = 55
    lib.lks_edit()  # clipboard remains the 44 snapshot.
    select(2)
    lib.lks_scope_edit(2, 1)
    assert b[3] == 44
    lib.lks_scope_undo(2)
    assert b[3] == 22
    lib.lks_scope_undo(2)
    assert b[3] == 44
    lib.lks_scope_edit(2, 2)
    assert b[3] == 255
    lib.lks_scope_undo(2)
    assert b[3] == 44
    select(3)
    assert b[3] == 33  # other Kits stay independent.
    select(1)
    assert b[3] == 55
    lib.lks_scope_reload(2, 0, 0)
    assert b[3] == 44
    # Copy an empty Kit clears a populated destination; undo restores it.
    select(4)
    lib.lks_scope_clip(4)
    select(3)
    lib.lks_scope_edit(3, 1)
    assert b[3] == 255
    lib.lks_scope_undo(3)
    assert b[3] == 33
    print(
        "PASS real C: live snapshot copy, immutable clipboard, paste, undo/redo, clear/undo, empty-source paste, other Kit isolation"
    )
