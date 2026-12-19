"""Stock effects plus PICKUP WINDOW for standalone Pickup DIV/SHFT testing."""

from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="pickup-window",
    family="test",
    evidence=(Evidence(Level.EMULATOR, ref="tools/verify/verify_pickup_window.py"),),
    doc="PICKUP WINDOW (live 18-step DIV + [FUNC] even snap + SHFT 0..127 window scanner on Pickup SRC).",
    modules=("PICKUP WINDOW",),
    fallback="NONE",
)
