from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="filler",
    family="test",
    evidence=(Evidence(Level.EMULATOR,
        note="FILLER smoke, with ONEHANDFILL"),),
    doc="smoke: FILLER (and ONEHANDFILL, whose PAGE alone it lets choose tracks for)",
    modules=("FILLER", "ONEHANDFILL", "STORE"),
    fallback="NONE",
)
