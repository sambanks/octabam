#!/usr/bin/env python3
"""Check the FRAME RECOVERY join setup in isolation under dsp_host."""

import pathlib
import struct
import subprocess
import tempfile


ROOT = pathlib.Path(__file__).resolve().parents[2]
BIN = ROOT / "vendor/dsp56300/build/source/dsp_host"
SOURCE = ROOT / "modules/frame-recovery/recovery.asm"
INIT, PROC = 0x30100, 0x30101
BASE_PTR, SNAPSHOT, TAG, SCRATCH = 0x204, 0x3BE00, 0x37F80, 0x37F82
WORDS = 512
PARK = 0x6F00
BANKS = (0x2400, 0x4400)
WRAPPER = f"""        rts
        move    #>$ffffff,m0
        move    #>$ffffff,m1
        move    x:>${BASE_PTR:x},r0
        move    r0,r1
        move    #>$55,n0
        bsr     >fr_check
        move    r0,y:>${PARK:x}
        move    r1,y:>${PARK + 1:x}
        move    n0,y:>${PARK + 2:x}
        rts
"""


def assemble(tmp):
    source, binary = tmp / "wrap.asm", tmp / "wrap.bin"
    source.write_text(WRAPPER + SOURCE.read_text())
    subprocess.run([BIN / "dsp_asm", "-in", source, "-org", f"{INIT:x}", "-out", binary], check=True)
    raw = binary.read_bytes()
    return [int.from_bytes(raw[i:i + 3], "little") for i in range(0, len(raw), 3)]


def record(space, address, words):
    return struct.pack(f"<BII{len(words)}I", space, address, len(words), *words)


def run(tmp, code, base, tag, snapshot, current):
    mem, out = tmp / "check.mem", tmp / "check.bin"
    out.unlink(missing_ok=True)
    # Seed the one-block count and give dsp_host an empty setup range.
    mem.write_bytes(b"".join((
        record(0, INIT, code),
        record(1, BASE_PTR, [base]),
        record(1, 0x20D, [16]),
        record(1, base, current),
        record(1, SNAPSHOT, snapshot),
        record(1, TAG, [tag]),
        record(0xFF, 0, []),
    )))
    result = subprocess.run(
        [BIN / "dsp_host", "-mem", mem, "-init", f"{INIT:x}", "-proc", f"{PROC:x}",
         "-ctx", "100,100,100", "-frames", "16", "-blocks", "1", "-inst", "1", "-noctl",
         "-dumpy", f"{PARK:x},{PARK + 3:x},{out}"],
        capture_output=True, text=True, timeout=15,
    )
    if result.returncode or not out.exists():
        raise RuntimeError(f"dsp_host failed ({result.returncode})\n{result.stdout}\n{result.stderr}")
    return struct.unpack("<3I", out.read_bytes())


def main():
    # Distinct 24-bit words make a bad pointer or truncated comparison visible.
    snapshot = [(0x56A92D + i * 0x19B3D5) & 0xFFFFFF for i in range(WORDS)]
    failures = 0
    with tempfile.TemporaryDirectory(prefix="frame-recovery-") as directory:
        tmp = pathlib.Path(directory)
        code = assemble(tmp)
        for base, other in (BANKS, BANKS[::-1]):
            cases = [
                ("unchanged", base, snapshot, True),
                ("different bank", other, snapshot, False),
                ("invalid tag", 0, snapshot, False),
            ]
            for index in (0, WORDS // 2, WORDS - 1):
                changed = snapshot.copy()
                changed[index] ^= 1
                cases.append((f"changed word {index}", base, changed, False))
            for label, tag, current, repeated in cases:
                expected = (base, SCRATCH, 1) if repeated else (base, base, 256)
                actual = run(tmp, code, base, tag, snapshot, current)
                passed = actual == expected
                failures += not passed
                got = ", ".join(f"{value:#x}" for value in actual)
                want = ", ".join(f"{value:#x}" for value in expected)
                print(f"  [{'PASS' if passed else 'FAIL'}] X:{base:04x} {label}: r0, r1, n0 = {got}"
                      + (f" (expected {want})" if not passed else ""))
    print("PASS" if not failures else f"{failures} FAIL")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
