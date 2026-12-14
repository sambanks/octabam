"""WAVE (ColdFire) beside DRUMMER: both are MACHINES clients, DRUMMER on row 5 and WAVE on row 6, and WAVE keeps
its limit of two tracks in a Part (verify_wavecf_ui, modules/machines/verify.py)."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="wavecf-machines",
    family="mods", evidence=(Evidence(Level.EMULATOR, ref="verify_wavecf_ui",
        note="WAVE as a MACHINES client under the port: the pick, its defaults, the page, the limit"),),
    doc="the WAVE machine beside DRUMMER: both are MACHINES clients on one machine list, and a Part holds at "
        "most two WAVE tracks.",
    modules=("WAVE CF", "DRUMMER", "MACHINES", "STORE", "PAGES", "EVENTS", *stock.EFFECTS),
    fallback="NONE",
)
