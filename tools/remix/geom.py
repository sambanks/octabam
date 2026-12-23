"""Per-placement lines in a DSP source: `; @B` and `; @DEV`, and the bus
servers' `; AUX` and `; HOSTED` variants.

BusDelay's line geometry differs by where the build places it. Shipping
(payload B, core 1) has two 32K lines -- LineL the shared half
Y:0x38000-0x3FFFF, LineR the core's private FX2 buffer region Y:0x4000-0xBFFF,
which nothing else on core 1 writes (measured under the port, 15 Sep 2026)
-- for 741 ms of TIME. The DEV hatch puts the delay in payload A beside the
reverb, whose tank owns that private region, so there it keeps the two 16K
lines in the shared half (371 ms). A line ending `; @B` is kept only in the
shipping build, one ending `; @DEV` only under DEV=1; everything else is
common. The pricer selects the shipping set.
"""
import re

_TAG = re.compile(r";\s*@(B|DEV)\s*$")


def select(src: str, dev: bool) -> str:
    keep = "DEV" if dev else "B"
    out = []
    for line in src.split("\n"):
        m = _TAG.search(line)
        if m and m.group(1) != keep:
            continue
        out.append(line)
    return "\n".join(out)


def census(src: str) -> tuple[int, int]:
    """(@B lines, @DEV lines)."""
    b = sum(1 for l in src.split("\n") if _TAG.search(l) and _TAG.search(l).group(1) == "B")
    d = sum(1 for l in src.split("\n") if _TAG.search(l) and _TAG.search(l).group(1) == "DEV")
    return b, d


def aux_returns(src: str) -> str:
    """Select each server's stereo ring setup and the two wet stores.

    The stock host path remains executable source for standalone assembly.
    Each alternative starts with '; AUX ' so the same selector can be used
    for cycle pricing and for the linked payload.
    """
    def select_return(match):
        body = "".join(line[6:] for line in match[1].splitlines(True)
                       if line.startswith("; AUX "))
        if not body.strip():
            raise ValueError("empty AUX return site")
        return body

    src, count = re.subn(r"; AUX_BEGIN\n(.*?); AUX_END\n", select_return, src, flags=re.S)
    if count != 3:
        raise ValueError(f"expected three independent return sites, found {count}")
    return src


def frame_engine(src: str) -> str:
    """A server as AUX FRAME runs it: once a frame, with no host track.

    Its input block is silence and its DEL and REV are 0, so everything
    between '; HOSTED_BEGIN' and '; HOSTED_END' (the host's own dry and sends,
    and the delay's wait for the read-back pull) goes, and each line behind
    '; FRAME ' takes its place. Runs after aux_returns, whose text carries
    markers of its own. A source with no such markers is returned as it is.
    """
    if "; HOSTED_" not in src:
        return src
    src, count = re.subn(r"^; HOSTED_BEGIN\n.*?^; HOSTED_END\n", "", src, flags=re.S | re.M)
    if not count or "HOSTED_BEGIN\n" in src or "HOSTED_END\n" in src:
        raise ValueError("no hosted site, or an unpaired marker")
    return re.sub(r"^; FRAME ", "", src, flags=re.M)
