"""BLACKPYRAMIDS_303 beside OCTA303 and WAVE CF on MACHINES: three added machines on one list, BLKPYRAMD's renderer last on HOOKS' FLEX renderer chain, SPRING REV and PLATE REV given up for its DSP section."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="bp-machines",
    family="mods", evidence=(Evidence(Level.EMULATOR, ref="tools/verify/verify_hooks.py",
        note="verify_hooks: the FLEX renderer chain ends in BLKPYRAMD's ot_render, and HOOKS' machine_ui draws "
             "BLKPYRAMD's letter and asks its type routine"),),
    doc="BLACKPYRAMIDS_303 beside OCTA303 and WAVE CF on MACHINES: three added machines on one list, BLKPYRAMD's renderer last on HOOKS' FLEX renderer chain, SPRING REV and PLATE REV given up for its DSP section.",
    modules=("BLACKPYRAMIDS_303", "OCTA303", "WAVE CF", "MACHINES", "STORE", "PAGES", "EVENTS",
             *stock.effects("SPRING REV", "PLATE REV")),
    fallback="NONE",
)
