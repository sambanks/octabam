"""VOID replaces COMB FILTER; PLATE REV and SPRING REV words host its DSP.

PLATE alone is 594 words; VOID needs PLATE+SPRING (lofi2/bbd pattern).
"""
from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    family="effects",
    evidence=(
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", date="2026-11-20",
                 note="SRC=TRCK KEY=T1 drives VOID noise; MKII tip 2026-11-20; verify_void.py"),
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", image="VOID 87.RMX",
                 date="2026-11-30", commit="df97c340",
                 note="Ilia: VOID 87 on unit, all good."),
    ),
    name="void",
    doc="VOID replaces COMB FILTER; PLATE REV and SPRING REV words host its DSP.",
    modules=("VOID", "KEYBUS",
             *stock.effects("COMB FILTER", "PLATE REV", "SPRING REV")),
    fallback="NONE",
)
