"""Linked ColdFire execution: public upstream KITS lookup and companion ABI."""

from pathlib import Path

exec(
    (Path(__file__).resolve().parents[2] / "tools/verify/locks_harness.py").read_text()
)

# Explicit names supplied by the executed linked-image fixture.
UC_M68K_REG_D0 = globals()["UC_M68K_REG_D0"]
UC_M68K_REG_D1 = globals()["UC_M68K_REG_D1"]
UC_M68K_REG_D2 = globals()["UC_M68K_REG_D2"]
call = globals()["call"]
put = globals()["put"]
sy = globals()["sy"]
u = globals()["u"]
code = bytes(u.mem_read(sy["kits_companion_key"], 120))
i = code.index(bytes.fromhex("4aba"))
ready = (
    sy["kits_companion_key"]
    + i
    + 2
    + int.from_bytes(code[i + 2 : i + 4], "big", signed=True)
)
put(ready, 1)
j = code.index(bytes.fromhex("41f9"))
resid = int.from_bytes(code[j + 2 : j + 6], "big")
# O_RESID = header(32) + ASSIGN(256) + VALID(32).
for bank in range(16):
    for part in range(4):
        kit = (4 * bank + part) * 3 % 255
        u.mem_write(resid + 4 * bank + part, bytes([kit]))
        assert call("kits_companion_key", bank, part) == kit
assert call("kits_companion_key", 16, 0) == 0xFFFFFFFF
# Linked wrappers must translate register args to C without stack/register drift.
u.mem_write(0x80000002, b"\0")
u.mem_write(0x80000003, b"\0")
call("lks_reset")
u.mem_write(resid, b"\x04")
call("lks_select", 0, 0)
u.mem_write(sy["lk_bank"] + 9, b"\x49")
call("lks_edit")
u.reg_write(UC_M68K_REG_D0, 4)
u.reg_write(UC_M68K_REG_D1, 0)
u.reg_write(UC_M68K_REG_D2, 0)
call("lks_kit_save")
u.mem_write(resid, b"\x08")
u.reg_write(UC_M68K_REG_D0, 8)
u.reg_write(UC_M68K_REG_D1, 0)
u.reg_write(UC_M68K_REG_D2, 0)
call("lks_kit_stage")
call("lks_select", 0, 0)
assert bytes(u.mem_read(sy["lk_bank"] + 9, 1)) == b"\xff"
u.reg_write(UC_M68K_REG_D0, 4)
u.reg_write(UC_M68K_REG_D1, 8)
call("lks_kit_clone")
u.reg_write(UC_M68K_REG_D0, 8)
u.reg_write(UC_M68K_REG_D1, 0)
u.reg_write(UC_M68K_REG_D2, 0)
call("lks_kit_reload")
assert bytes(u.mem_read(sy["lk_bank"] + 9, 1)) == b"\x49"
print(
    "PASS linked ColdFire: all 64 upstream slot lookups, invalid index, register/C ABI, independent Kit stage, clone and reload"
)

u.mem_write(resid, b"\x04")
call("lks_select", 0, 0)
u.mem_write(sy["lk_bank"] + 9, b"\x4d")
call("lks_edit")
u.reg_write(UC_M68K_REG_D0, 4)
call("lks_kit_clip")
u.mem_write(sy["lk_bank"] + 9, b"\x58")
call("lks_edit")
u.mem_write(resid, b"\x08")
call("lks_select", 0, 0)
u.reg_write(UC_M68K_REG_D0, 8)
u.reg_write(UC_M68K_REG_D1, 1)
call("lks_kit_edit")
assert bytes(u.mem_read(sy["lk_bank"] + 9, 1)) == b"\x4d"
u.reg_write(UC_M68K_REG_D0, 8)
call("lks_kit_undo")
assert bytes(u.mem_read(sy["lk_bank"] + 9, 1)) == b"\x49"
print(
    "PASS linked ColdFire clipboard/edit/undo register ABI and immutable live snapshot"
)
