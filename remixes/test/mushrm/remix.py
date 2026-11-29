"""MU-SHRM (the Mu-Tron III's photocell on two Sherman-style filters) on FX1 and FX2 with an id of its own, and KEYBUS for its KEY, beside the stock effects but DJ EQ and LO-FI, whose words it runs in."""

from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="mushrm",
    family="effects",
    evidence=(Evidence(Level.EMULATOR, ref="verify_mushrm",
        note="this remix: verify_mushrm on its dumps (the table in the stock curve bank); not flashed. The module's "
             "unit run is in its manifest"),),
    doc="MU-SHRM on FX1 and FX2 with its own id, and KEYBUS for its KEY, beside the stock effects but DJ EQ and LO-FI, whose words it runs in.",
    modules=(
        "MU-SHRM", "KEYBUS",
        "FILTER", "EQUALIZER", "PHASER", "FLANGER",
        "CHORUS", "SPATIALIZER", "COMB FILTER", "COMPRESSOR",
        "DELAY", "SPRING REV", "PLATE REV", "DARK REV",
    ),
    fx1=("MU-SHRM",
         "FILTER", "EQUALIZER", "PHASER", "FLANGER",
         "CHORUS", "SPATIALIZER", "COMB FILTER", "COMPRESSOR"),
    fallback="NONE",
)
