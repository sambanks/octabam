"""Linked-CF regression: one linked hit crossing a recording step boundary."""

from pathlib import Path

exec(
    (Path(__file__).resolve().parents[2] / "tools/verify/locks_harness.py").read_text()
)

# Explicit names supplied by the executed linked-image fixture.
UC_HOOK_CODE = globals()["UC_HOOK_CODE"]
UC_M68K_REG_A7 = globals()["UC_M68K_REG_A7"]
UC_M68K_REG_D0 = globals()["UC_M68K_REG_D0"]
UC_M68K_REG_PC = globals()["UC_M68K_REG_PC"]
call = globals()["call"]
get = globals()["get"]
put = globals()["put"]
sy = globals()["sy"]
u = globals()["u"]
calls = []
live = []
owner_step = 7


def native(uc, a, z, d):
    if a not in (0x40042D1C, 0x40042158, 0x4009DA20, 0x40005030):
        return
    sp = uc.reg_read(UC_M68K_REG_A7)
    if a == 0x40042D1C:
        track, stamp = get(sp + 4), get(sp + 8)
        live.append((track, stamp))
        put(
            0x46C7E956, stamp + 100
        )  # force time to advance before the next physical track.
        uc.reg_write(UC_M68K_REG_D0, owner_step)
    elif a == 0x40042158:
        calls.append(tuple(get(sp + 4 + 4 * i) for i in range(5)))
    elif a == 0x40005030:
        uc.reg_write(UC_M68K_REG_D0, 1)
    uc.reg_write(UC_M68K_REG_PC, get(sp))
    uc.reg_write(UC_M68K_REG_A7, sp + 4)


u.hook_add(UC_HOOK_CODE, native)
base = 0x400E21E0
put(0x46C82456, base)
u.mem_write(0x80000003, b"\0")
u.mem_write(0x100B14CF, b"\0")
u.mem_write(0x80000004, b"\0")
put(0x80000012, 0)
put(0x460D1736, 0)
u.mem_write(base + 0x8EDA2, b"\x01\x03")
u.mem_write(base + 0x8EF6C + 30, b"\x01")
put(0x460D16F0, 6)
put(0x460D172A, 1)
for selected in (0, 1):
    for owner_step in (0, 7, 15, 16, 31, 63):
        calls.clear()
        live.clear()
        put(sy["PAD_HELD"], 0)
        put(sy["PREVIEW_ACTIVE"], 0)
        put(sy["EDIT_HELD"], 0)
        put(sy["lk_target_override"], 255)
        put(sy["lk_background"], 0)
        for t in (0, 1):
            put(sy["VOICE_PAD"] + 4 * t, 0xFFFFFFFF)
        u.mem_write(0x100B14CC, bytes([selected]))
        u.mem_write(sy["lk_bank"], b"\xff" * 4096)
        u.mem_write(sy["lk_bank"] + 256 + 1, b"\x17")  # source STRT 23
        u.mem_write(
            sy["lk_bank"] + 256 + 32 + 24, b"\x58"
        )  # independent neighbour FX lock 88
        stamp = 0x123450
        put(0x46C7E956, stamp)
        assert call("bl_pad", 1, 1) == 1
        assert live == [(0, stamp)], (selected, owner_step, live)
        assert len(calls) == 60
        assert all(step == owner_step and ctx == stamp for t, f, v, step, ctx in calls)
        values = {(t, f): v for t, f, v, step, ctx in calls}
        assert values[0, 1] == 23 and values[1, 1] == 255 and values[1, 24] == 88
        assert get(sy["lk_record_active"]) == 0
print(
    "PASS 12 linked-record cases: source/neighbor selected, frozen owner step/timestamp, independent STRT/FX locks, no child recorder drift"
)
