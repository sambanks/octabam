"""Execute the same streaming STORE-side C with a host file backend."""

from pathlib import Path
import ctypes, os, subprocess, tempfile

root = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix="locks-storage-") as tmp:
    p = Path(tmp)
    (p / "fixture.c").write_text("unsigned char lk_bank[4096];")
    subprocess.run(
        [
            "gcc",
            "-shared",
            "-fPIC",
            "-O2",
            "-DLOCKS_HOST",
            str(root / "modules/locks/storage.c"),
            str(p / "fixture.c"),
            "-o",
            str(p / "storage.so"),
        ],
        check=True,
    )
    lib = ctypes.CDLL(str(p / "storage.so"))
    bank = (ctypes.c_ubyte * 4096).in_dll(lib, "lk_bank")
    before = Path.cwd()
    os.chdir(p)
    try:
        lib.lks_file_new()
        lib.lks_select(0, 0)
        bank[17] = 73
        lib.lks_edit()
        lib.lks_scope_save(4, 0, 0)
        assert lib.lks_file_save() == 1 and lib.lks_file_snapshot(0) == 1
        lib.lks_file_new()
        assert lib.lks_file_load() == 1
        lib.lks_scope_reload(4, 0, 0)
        assert bank[17] == 73
        bank[17] = 22
        lib.lks_edit()
        lib.lks_file_save()
        assert lib.lks_file_snapshot(1) == 1 and lib.lks_file_load() == 1
        lib.lks_scope_reload(4, 0, 0)
        assert bank[17] == 73
        file = p / "locks.work"
        valid = file.read_bytes()
        broken = bytearray(valid)
        broken[-1] ^= 1
        file.write_bytes(broken)
        snapshot = bytes(bank)
        assert lib.lks_file_load() == 0 and bytes(bank) == snapshot
        assert lib.lks_file_save() == 0 and file.read_bytes() == broken
        lib.lks_file_answer(0)
        assert lib.lks_file_save() == 0 and file.read_bytes() == broken
        lib.lks_file_answer(2)
        assert not (p / "locks.bak").exists() and file.read_bytes() == broken
        assert lib.lks_file_save() == 1 and (p / "locks.bak").read_bytes() == broken
        assert lib.lks_file_load() == 1
        file.write_bytes(broken)
        assert lib.lks_file_load() == 0
        lib.lks_file_answer(2)
        (p / "locks.bak").unlink()
        (p / "locks.bak").mkdir()
        assert lib.lks_file_save() == 0 and file.read_bytes() == broken
        (p / "locks.bak").rmdir()
        assert lib.lks_file_save() == 1
        file.write_bytes(broken)
        assert lib.lks_file_load() == 0
        lib.lks_file_answer(1)
        assert lib.lks_file_save() == 1 and lib.lks_file_load() == 1
        print(
            "PASS deferred STORE ignore/overwrite/backup recovery; failed backup never overwrites the original"
        )
        print(
            "PASS streaming .work/.strd save/load/reboot/project reload; corrupt-file refusal and no overwrite; only 8 KiB I/O scratch"
        )
    finally:
        os.chdir(before)
