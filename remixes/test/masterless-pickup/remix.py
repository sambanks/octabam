"""Stock effects plus BRAIN, STORE, and MASTERLESS PICKUP for 8-track independent Pickup testing."""

from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="masterless-pickup",
    family="test",
    evidence=(Evidence(Level.EMULATOR, ref="tools/verify/verify_masterless_pickup.py"),),
    doc="BRAIN, STORE, and MASTERLESS PICKUP (8 independent Pickup loops).",
    modules=("BRAIN", "STORE", "MASTERLESS PICKUP"),
    fallback="NONE",
)
