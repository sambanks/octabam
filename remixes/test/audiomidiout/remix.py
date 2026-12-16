from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="audiomidiout",
    family="test",
    evidence=(Evidence(Level.EMULATOR,
        note="AUDIOMIDIOUT smoke"),),
    doc="smoke: AUDIOMIDIOUT alone, with STORE (audiomidi.work)",
    modules=("AUDIOMIDIOUT", "STORE"),
    fallback="NONE",
)
