"""WAVE beside DRUMMER: WAVE CF as a MACHINES client, DRUMMER on row 5 and WAVE on row 6."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="wavecf-machines",
    family="mods", evidence=(Evidence(Level.EMULATOR, ref="verify_wavecf_ui",
        note="MACHINES's list, commits and validator with WAVE as a client under Unicorn (modules/machines/verify.py);"
             " WAVE's rows, limit and sound under the port (verify_wavecf_ui.py, verify_wavecf_port.py)"),),
    doc="WAVE beside DRUMMER: WAVE CF as a MACHINES client, DRUMMER on row 5 and WAVE on row 6.",
    modules=("WAVE CF", "DRUMMER", "MACHINES", "STORE", "PAGES", "EVENTS", *stock.EFFECTS),
    fallback="NONE",
)
