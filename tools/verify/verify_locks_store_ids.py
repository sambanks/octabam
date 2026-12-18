"""STORE table compatibility with FILLER's reserved ID 13 and LOCKS ID 14."""

from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
ns = runpy.run_path(str(ROOT / "modules/store/manifest.py"))
assert ns["CLIENT_IDS"]["FILLER"] == 13
assert ns["CLIENT_IDS"]["LOCKS"] == 14
assert len(set(ns["CLIENT_IDS"].values())) == len(ns["CLIENT_IDS"])
for keys in (
    set(),
    {"AUDIOMIDIOUT"},
    {"FILLER"},
    {"LOCKS"},
    {"FILLER", "LOCKS"},
    {"AUDIOMIDIOUT", "FILLER", "LOCKS"},
):
    inc = ns["store_inc"](keys, None)
    names = (
        inc.split("name_tab:\n", 1)[1]
        .splitlines()[0]
        .split(".long", 1)[1]
        .replace(" ", "")
        .split(",")
    )
    answers = inc.split("ans_tab:\n", 1)[1].split("ev_", 1)[0].splitlines()
    answers = [line.split(".long", 1)[1].strip() for line in answers if ".long" in line]
    assert len(names) == len(answers)
    for key, index, name, answer in (
        ("FILLER", 13, "nm_fil", "flr_st_answer"),
        ("LOCKS", 14, "nm_lks", "lks_st_answer"),
    ):
        if key in keys:
            assert names[index] == name and answers[index] == answer
        elif len(names) > index:
            assert names[index] == "0" and answers[index] == "0"
print("PASS STORE IDs/tables: absent clients, FILLER only, LOCKS only and both enabled")

if "--image" in sys.argv:
    fixture = runpy.run_path(str(ROOT / "tools/verify/locks_harness.py"))
    u, sy, call = (fixture[k] for k in ("u", "sy", "call"))
    put, get = (fixture[k] for k in ("put", "get"))
    assert "flr_st_answer" in sy, "combined FILLER image required"
    put(sy["store_npend"], 0)
    u.mem_write(sy["store_pend"], bytes(32))
    for client in (13, 14):
        u.reg_write(fixture["UC_M68K_REG_D0"], client)
        u.reg_write(fixture["UC_M68K_REG_D1"], 0)
        call("store_refuse")
    assert get(sy["store_npend"]) == 2
    assert bytes(u.mem_read(sy["store_pend"], 4)) == bytes((13, 0, 14, 0))
    for client, prefix in ((13, "flr"), (14, "lks")):
        assert get(sy["ans_tab"] + 4 * client) == sy[prefix + "_st_answer"]
    assert get(sy["store_info_text"] + 52) == sy["store_info_fil"]
    assert get(sy["store_info_text"] + 56) == sy["store_info_lks"]
    print(
        "PASS combined native STORE: distinct FILLER/LOCKS refusals and matching recovery/info dispatch"
    )
