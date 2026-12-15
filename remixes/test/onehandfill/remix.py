from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="onehandfill",
    family="test",
    evidence=(Evidence(Level.EMULATOR,
        note="ONEHANDFILL smoke"),),
    doc="smoke: ONEHANDFILL alone",
    modules=("ONEHANDFILL",),
    fallback="NONE",
)
