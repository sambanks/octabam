"""CLYPS beside OCTA303, WAVE CF and CX OSC with the stock effects: CLYPS' loads with sound keep the machines' limits."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="clyps-machines",
    image_name="CLYPS-MC",
    family="mods", evidence=(Evidence(Level.EMULATOR),),
    doc="CLYPS beside OCTA303, WAVE CF and CX OSC with the stock effects: a load with its sound that would take a "
        "Part past two machines (MAX 2 MACHINES) or past CX OSC's limit (CX OSC: 6 MAX) is refused whole.",
    modules=("CLYPS", "DIRECT_JUMP_KYOTI", "BATCH_BUGFIXES", "STORE", "OCTA303", "WAVE CF", "CX OSC",
             *stock.EFFECTS),
    fallback="NONE",
)
