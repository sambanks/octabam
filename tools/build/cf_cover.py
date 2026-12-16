#!/usr/bin/env python3
"""Which of a module's ColdFire code the tests run: merge the port's coverage files for one image, per module and routine.

    OT_COVERAGE_DIR=out/cov out/emu/ot_emu ...                    # any run of the port: one <pid>.cov a process, at exit
    python3 tools/build/cf_cover.py report DIR [--image FILE] [--platform DIR] [--module KEY] [--never] [--json OUT]
    python3 tools/build/cf_cover.py --selftest

Credit: the idea of ColdFire coverage across the tests, and of using it to choose which tests a change needs, is Em's
(emuyia, a suggestion on the project's Discord, 14 Dec 2026).

`ot_emu` with OT_COVERAGE_DIR set keeps one bit per halfword of 0x40000000..0x42000000 and sets the bit where an
instruction starts. Each process writes its file at exit (a `--scenario` child writes its own). A file is
"OTCOV1 <fnv1a64 of the image> <image bytes>\\n" and then the set bits as LEB128 deltas of the halfword index. The cost is
one load and one OR a ColdFire instruction in a process that has the variable set, and nothing in one that has not.

`report` keeps the files whose hash is the image's (default out/mainos_bus.bin, so the build that ran), reads every
instruction start of the build's runtime (`m68k-elf-objdump -d out/platform/runtime/runtime.elf`, `.text`), and counts
how many a run reached: per module (the unit's owner in layout.json), per routine (the ELF's text symbols), and with
--never the routines no run entered. out/platform must be the build of that image.

What it counts: instruction STARTS reached, not branches (a branch taken one way only is fully covered) and not
repeats. What it cannot see: the stock code (it has no instruction list here), a ROM cave or detour stub (the build
log's caves are not in the ELF), data a `.text` section holds (jump tables count as instructions that never run), and the
DSP cores. It says which gates ran what only through the files each gate was given its own directory for.
"""
import argparse
import hashlib  # noqa: F401  (kept for a future sha256 header; the port writes FNV-1a 64)
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/build"))

COV_BASE, COV_SPAN = 0x40000000, 0x2000000
FNV_OFFSET, FNV_PRIME, MASK64 = 0xcbf29ce484222325, 0x100000001b3, (1 << 64) - 1


def fnv64(data):
    h = FNV_OFFSET
    for b in data:
        h = ((h ^ b) * FNV_PRIME) & MASK64
    return h


def decode(blob):
    """(image hash, image size, set of executed instruction addresses) from one .cov file's bytes."""
    nl = blob.index(b"\n")
    magic, h, size = blob[:nl].decode().split()
    if magic != "OTCOV1":
        raise ValueError(f"not an OTCOV1 file: {magic}")
    out, idx, shift, cur = set(), 0, 0, 0
    for b in blob[nl + 1:]:
        cur |= (b & 0x7f) << shift
        if b & 0x80:
            shift += 7
        else:
            idx += cur
            out.add(COV_BASE + idx * 2)
            cur, shift = 0, 0
    return int(h, 16), int(size), out


def encode(image_hash, image_size, addrs):
    """The inverse of decode, for the selftest."""
    out = bytearray(f"OTCOV1 {image_hash:016x} {image_size}\n".encode())
    prev = 0
    for a in sorted(addrs):
        i = (a - COV_BASE) // 2
        d = i - prev
        prev = i
        while True:
            b = d & 0x7f
            d >>= 7
            out.append(b | 0x80 if d else b)
            if not d:
                break
    return bytes(out)


def merge(directory, image_hash):
    """(executed addresses, files used, files of another image) over DIR/*.cov."""
    hit, used, other = set(), 0, 0
    for f in sorted(pathlib.Path(directory).glob("*.cov")):
        h, _size, addrs = decode(f.read_bytes())
        if h == image_hash:
            hit |= addrs
            used += 1
        else:
            other += 1
    return hit, used, other


INSN = re.compile(r"^\s*([0-9a-f]+):\t([0-9a-f ]+?)\s*\t(\S.*)$")


def instructions(elf):
    """Addresses of every instruction in the ELF's .text, from objdump."""
    text = subprocess.run(["m68k-elf-objdump", "-d", "-j", ".text", str(elf)], capture_output=True, text=True,
                          check=True).stdout
    return [int(m.group(1), 16) for m in map(INSN.match, text.splitlines()) if m]


def text_symbols(elf):
    out = subprocess.run(["m68k-elf-nm", "-n", "--defined-only", str(elf)], capture_output=True, text=True, check=True).stdout
    return [(int(f[0], 16), f[2]) for f in (l.split() for l in out.splitlines())
            if len(f) == 3 and f[1] in "Tt" and not f[2].startswith(".L")]


def unit_ranges(platform):
    """[(lo, hi, owner, unit)] of the runtime units, as cf_scan.unit_ranges (no caves: their code is not in the ELF)."""
    import cf_scan
    return cf_scan.unit_ranges(platform)


def cover(insns, hit, ranges, syms):
    """({owner: [built, run]}, {(owner, routine): [built, run]}) over the instruction list."""
    import bisect
    starts = [r[0] for r in ranges]
    sym_addr = [s[0] for s in syms]
    mods, routines = {}, {}
    for a in insns:
        i = bisect.bisect_right(starts, a) - 1
        owner = ranges[i][2] if i >= 0 and ranges[i][0] <= a < ranges[i][1] else "(runtime, no unit)"
        j = bisect.bisect_right(sym_addr, a) - 1
        name = syms[j][1] if j >= 0 else f"{a:#x}"
        ran = a in hit
        for table, key in ((mods, owner), (routines, (owner, name))):
            c = table.setdefault(key, [0, 0])
            c[0] += 1
            c[1] += ran
    return mods, routines


def report(a):
    image = pathlib.Path(a.image)
    platform = pathlib.Path(a.platform)
    hit, used, other = merge(a.dir, fnv64(image.read_bytes()))
    if not used:
        sys.exit(f"cf_cover: no coverage file in {a.dir} is of {image} ({other} of other images)")
    elf = platform / "runtime/runtime.elf"
    mods, routines = cover(instructions(elf), hit, unit_ranges(platform), text_symbols(elf))
    print(f"{used} coverage file(s) of {image.name}" + (f" ({other} of other images left out)" if other else ""))
    print(f"\n{'module':28} {'instructions':>12} {'run':>9} {'covered':>8}   routines run / built")
    rows = []
    for k, (built, ran) in sorted(mods.items(), key=lambda kv: kv[1][1] / kv[1][0] if kv[1][0] else 0):
        rs = [v for (o, _n), v in routines.items() if o == k]
        rows.append({"module": k, "instructions": built, "run": ran, "routines": len(rs),
                     "routines_run": sum(1 for v in rs if v[1])})
        print(f"{k:28} {built:12,} {ran:9,} {100.0 * ran / built:7.1f}%   {rows[-1]['routines_run']} / {len(rs)}")
    tot_b, tot_r = sum(v[0] for v in mods.values()), sum(v[1] for v in mods.values())
    print(f"{'all runtime code':28} {tot_b:12,} {tot_r:9,} {100.0 * tot_r / tot_b:7.1f}%")
    never = sorted((o, n, v[0]) for (o, n), v in routines.items() if not v[1] and (not a.module or o == a.module))
    if a.never or a.module:
        print(f"\nroutines no run entered{' in ' + a.module if a.module else ''} ({len(never)}):")
        for o, n, size in never:
            print(f"  {o:28} {n:36} {size:5} instructions")
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps({"files": used, "modules": rows,
                                                    "never": [{"module": o, "routine": n, "instructions": s} for o, n, s in never]},
                                                   indent=1) + "\n")


def selftest():
    import random
    rng = random.Random(7)
    addrs = {COV_BASE + 2 * rng.randrange(0, COV_SPAN // 2) for _ in range(2000)} | {COV_BASE, COV_BASE + COV_SPAN - 2}
    h, size, back = decode(encode(0x1234abcd, 99, addrs))
    assert (h, size, back) == (0x1234abcd, 99, addrs), "encode/decode"
    assert fnv64(b"") == FNV_OFFSET and fnv64(b"a") == 0xaf63dc4c8601ec8c, "fnv64"
    ranges = [(0x100, 0x200, "ALPHA", "u1"), (0x200, 0x300, "BETA", "u2")]
    syms = [(0x100, "a_one"), (0x180, "a_two"), (0x200, "b_one")]
    insns = [0x100, 0x102, 0x180, 0x182, 0x200, 0x202, 0x204, 0x300]
    mods, routines = cover(insns, {0x100, 0x182, 0x200, 0x202, 0x204}, ranges, syms)
    assert mods == {"ALPHA": [4, 2], "BETA": [3, 3], "(runtime, no unit)": [1, 0]}, mods
    assert routines[("ALPHA", "a_one")] == [2, 1] and routines[("ALPHA", "a_two")] == [2, 1], routines
    assert routines[("BETA", "b_one")] == [3, 3], routines
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        (d / "1.cov").write_bytes(encode(5, 1, {0x40000100}))
        (d / "2.cov").write_bytes(encode(5, 1, {0x40000102}))
        (d / "3.cov").write_bytes(encode(6, 1, {0x40000104}))
        hit, used, other = merge(d, 5)
        assert hit == {0x40000100, 0x40000102} and (used, other) == (2, 1), (hit, used, other)
    print("cf_cover selftest: ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", nargs="?", choices=["report"])
    ap.add_argument("dir", nargs="?")
    ap.add_argument("--image", default=str(ROOT / "out/mainos_bus.bin"))
    ap.add_argument("--platform", default=str(ROOT / "out/platform"))
    ap.add_argument("--module", help="list the routines of this owner (layout.json's key) that no run entered")
    ap.add_argument("--never", action="store_true", help="list every routine no run entered")
    ap.add_argument("--json")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.cmd != "report" or not a.dir:
        ap.error("usage: cf_cover.py report DIR")
    report(a)


if __name__ == "__main__":
    main()
