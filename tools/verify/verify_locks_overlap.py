"""Linked-CF overlap: replace A with B before A's physical key releases."""

from pathlib import Path

exec(Path(__file__).with_name("verify_locks_link_record.py").read_text())

# Explicit names supplied by the executed linked-image fixture.
UC_HOOK_CODE = globals()["UC_HOOK_CODE"]
call = globals()["call"]
calls = globals()["calls"]
get = globals()["get"]
live = globals()["live"]
put = globals()["put"]
sy = globals()["sy"]
u = globals()["u"]
trace = []


def ownership(uc, a, z, d):
    if a == 0x40006820:
        trace.append("stop")
    elif a == 0x40005030:
        trace.append("voice")
    elif a == 0x4009DA20:
        trace.append("publish")


u.hook_add(UC_HOOK_CODE, ownership)
for selected in (0, 1):
    u.mem_write(0x100B14CC, bytes([selected]))
    put(sy["PAD_HELD"], 0)
    put(sy["PREVIEW_ACTIVE"], 0)
    put(sy["EDIT_HELD"], 0)
    for t in (0, 1):
        put(sy["VOICE_PAD"] + 4 * t, 0xFFFFFFFF)
    u.mem_write(sy["lk_bank"], b"\xff" * 4096)
    for pad, start, fx in ((1, 20, 10), (2, 70, 80)):
        u.mem_write(sy["lk_bank"] + 256 * pad + 1, bytes([start]))
        u.mem_write(sy["lk_bank"] + 256 * pad + 32 + 24, bytes([fx]))
    owner_step = 5
    put(0x46C7E956, 0x123450)
    call("bl_pad", 1, 1)
    assert get(sy["PAD_HELD"]) == 2
    trace.clear()
    calls.clear()
    live.clear()
    owner_step = 6
    put(0x46C7E956, 0x123550)
    call("bl_pad", 2, 1)
    assert get(sy["PAD_HELD"]) == 4, "old pad remained logically held"
    assert (
        trace[0] == "stop" and trace.count("stop") == 2 and trace.count("voice") == 2
    ), trace
    values = {(t, f): v for t, f, v, step, ctx in calls}
    assert values[0, 1] == 70 and values[1, 1] == 255 and values[1, 24] == 80
    assert len(calls) == 60 and all(step == 6 for t, f, v, step, ctx in calls)
    trace.clear()
    call("bl_pad", 1, 0)
    assert "stop" not in trace and "voice" not in trace
    assert (
        get(sy["PAD_HELD"]) == 4
        and get(sy["VOICE_PAD"]) == 2
        and get(sy["VOICE_PAD"] + 4) == 2
    )
    call("bl_pad", 2, 0)
    assert get(sy["PAD_HELD"]) == 0
print(
    "PASS source and LINK selected: owned A stops before B values publish, B records only its STRT/FX, stale A release cannot cut B, held/transport state clears"
)
