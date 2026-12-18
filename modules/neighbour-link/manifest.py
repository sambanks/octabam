from remix.schema import (
    Gate,
    Module,
    Kind,
    Category,
    Linked,
    Poke,
    Detour,
    Claims,
    Override,
)
from pathlib import Path
import runpy


def inc(modules, remix=None):
    return ".set NL_BP," + str(int("BLACKPYRAMIDS_303" in modules)) + "\n"


H = bytes.fromhex
OPS = runpy.run_path(str(Path(__file__).with_name("layout.py")))["OPS"]
MODULE = Module(
    name="neighbour-link",
    key="NEIGHBOR LINK",
    kind=Kind.CF_PATCH,
    category=Category.MACHINES,
    author="bkkbrls-del2",
    author_url="https://github.com/bkkbrls-del2",
    doc="NEIGHBOR SRC SETUP LINK switch: share the preceding track sequencer while retaining independent neighbour parameters.",
    claims=Claims(
        part_window=tuple((0x1EC + 30 * t, 1, "NEIGHBOR LINK toggle") for t in range(8))
    ),
    linked=(
        Linked("nlruntime", "modules/neighbour-link/runtime.s", dram=True),
        Linked("nlentry", "modules/neighbour-link/entry.s", dram=True, include=inc),
    ),
    pokes=tuple(Poke(a, H(old), H(new), note) for a, old, new, note in OPS),
    detours=(
        Detour(
            0x40005030,
            H("4fefffe848d7047c"),
            "nlentry",
            "nl_voice",
            "linked trigger chain",
            pad_to=8,
        ),
        Detour(
            0x40043FDC,
            H("4fefffbc48d73c7c"),
            "nlentry",
            "nl_lights",
            "shared sequence UI snapshot",
            pad_to=8,
        ),
    ),
)

from dataclasses import replace

_BASE = MODULE


def select(modules):
    return (
        {"overrides": (Override(0x40005030, "BLACKPYRAMIDS_303"),)}
        if "BLACKPYRAMIDS_303" in modules
        else {"overrides": ()}
    )


MODULE = replace(
    MODULE,
    select=select,
    gates=(Gate("tools/verify/verify_neighbor_link.py", remix_arg=False),),
)
