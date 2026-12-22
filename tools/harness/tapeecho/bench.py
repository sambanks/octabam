"""Run one fixed Tape Echo setting through Octabam's DSP tools."""
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

import numpy as np

TOOLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TOOLS / "build"))
import dsp_forms  # noqa: E402

ASM = os.getenv("DSP_ASM", dsp_forms.ASM)
DIS = os.getenv("DSP_DISASM", dsp_forms.DIS)
HOST = os.getenv("DSP_HOST", dsp_forms.ASM.with_name("dsp_host"))


def assemble(work, source):
    (work / "echo.asm").write_text(source)
    subprocess.run([ASM, "-in", "echo.asm", "-org", "2000", "-out", "echo.bin",
                    "-sym", "echo.sym"], cwd=work, check=True, stdout=subprocess.DEVNULL)
    binary = (work / "echo.bin").read_bytes()
    words = [lo + (mid << 8) + (hi << 16) for lo, mid, hi in struct.iter_unpack("BBB", binary)]
    assert len(words) <= 0x1000  # P:$3000 begins the coefficient table
    (work / "code.txt").write_text(" ".join(f"{word:06x}" for word in words))
    listing = subprocess.check_output([DIS, "-in", "code.txt", "-pc", "2000"],
                                      cwd=work, text=True)
    # TRAPS.md, trap-asm. Reject changed opcodes and unsigned products.
    decoded = [m[2].split()[0] for line in listing.splitlines() if (m := dsp_forms.LINE.match(line))]
    expected = [s.split()[0] for line in source.splitlines()
                if (s := line.partition(";")[0].strip()) and not s.endswith(":")]
    # dsp56kDisassemble omits zero words (NOP).
    expected = [op for op in expected if op != "nop"]
    decoded = [op for op in decoded if op != "nop"]
    if decoded != expected or set(decoded) & {"mpysu", "macsu", "rep"}:
        raise ValueError(f"Unexpected disassembly ({len(decoded)}/{len(expected)} instructions): "
                         f"{[(a, b) for a, b in zip(expected, decoded) if a != b][:5]}")
    return words, dict(line.split() for line in (work / "echo.sym").read_text().splitlines() if line)


def memory(work, words, table):
    """Minimal dispatcher and allocator for a single stereo FX2 insert per core."""
    with (work / "echo.mem").open("wb") as target:
        def block(space, address, data):
            target.write(struct.pack(f"<BII{len(data)}I", space, address, len(data), *data))

        block(0, 0x2000, words)
        block(0, 0x3000, table)
        block(0, 0x40, [0] * 4)
        block(1, 0x415, [0x700, 0x700])
        block(1, 0x419, [0])
        block(1, 0x208, [0x500])
        block(1, 0x20a, [0x6000])
        block(1, 0x20c, [0, 16, 0])
        block(1, 0x213, [0x256])
        block(1, 0x256, [0x4000] * 16)
        block(0xff, 0, [])


def render(source, table, x, split, dirty, dual):
    assert x.shape == (len(x), 2) and len(x) % 16 == 0
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        words, symbols = assemble(work, source)
        memory(work, words, table)
        scale = 1 << 23
        np.rint(x * scale).clip(-scale, scale - 1).astype("<i4").tofile(work / "in.raw")
        command = [HOST, "-mem", "echo.mem", "-init", symbols["init"], "-proc", symbols["proc"],
                   "-ctx", "40,41,42", "-frames", "16", "-blocks", str(len(x) // 16),
                   "-stereo", "-in", "in.raw", "-out", "out.raw", "-dirty", hex(dirty),
                   "-guard", "0x3dc0"]
        if dual:
            command.extend(["-inst", "2", "-core", "0,1", "-memB", "echo.mem", "-ctxB", "40,41,42"])
        if split:
            command.extend(["-split", str(split)])
        report = subprocess.check_output(command, cwd=work, text=True, timeout=150)
        readings = re.findall(r"core (\d+) meter: .*?\(([\d.]+)/sample max, ([\d.]+)/sample mean", report)
        if len(readings) != 1 + dual or report.count("0 stray write regions, 0 CLOBBERING") != 1 + dual:
            raise RuntimeError(report[-2000:])
        if dual:
            assert (work / "out.raw").read_bytes() == (work / "out.raw.i1").read_bytes()
        audio = np.fromfile(work / "out.raw", dtype="<i4").reshape(x.shape)
        signed = (audio << 8) >> 8
        return signed / scale, dict(words=len(words) + len(table),
                                    peak=max(float(row[1]) for row in readings),
                                    means={int(i): float(mean) for i, _, mean in readings})
