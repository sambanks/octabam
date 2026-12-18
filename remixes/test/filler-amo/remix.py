from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="filler-amo",
    family="test",
    evidence=(Evidence(Level.EMULATOR,
        note="FILLER and AUDIOMIDIOUT: STORE's two tail clients together"),),
    doc="smoke: FILLER with AUDIOMIDIOUT and STORE: STORE's clients 12 and 13 in one image (their tables, "
        "both files refused and saved)",
    modules=("FILLER", "AUDIOMIDIOUT", "STORE"),
    fallback="NONE",
)
