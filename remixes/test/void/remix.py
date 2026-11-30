"""VOID replaces COMB FILTER; PLATE REV words host its DSP."""
from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    family="effects",
    evidence=(Evidence(Level.UNIT, unit="MKII",
        who="ilia-murzinov", date="2026-11-20",
        note="SRC=TRCK KEY=T1 drives VOID noise; MKII tip 2026-11-20; verify_void.py"),),
    name="void",
    doc="VOID replaces COMB FILTER; PLATE REV words host its DSP.",
    modules=("VOID", "KEYBUS",
             *stock.effects("COMB FILTER", "PLATE REV")),
    fallback="NONE",
)
