"""Granular source engine with stock effects, for its port and source gates."""
from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="granular",
    family="test",
    evidence=(
        Evidence(
            Level.UNIT,
            unit="MKII",
            who="TWildberger",
            image="OCTABAMG1",
            date="2026-11-28",
            ref="#982",
            commit="34eae0d9cb09d52f95d2965001a7d1c6c58eecbe",
            note="Flashed OCTATRACK_OCTABAMG1.bin on the author's MKII: GRAN* FLEX playback page and four-grain engine confirmed on the unit.",
        ),
        Evidence(
            Level.EMULATOR,
            ref="tools/verify/verify_granular_port.py",
            note=(
                "Linked initialization/ABI/arithmetic and actual loader delivery pass; a 27-case "
                "generated-project firmware run pins pitch, formats, controls, lifecycle, stock "
                "identity and clean four-reference MAIN output."
            ),
        ),
    ),
    doc="The four-grain GRANULAR machine and FLEX source engine with stock effects.",
    modules=(
        "MACHINES", "GRANULAR",
        "FILTER", "EQUALIZER", "DJ EQ", "PHASER", "FLANGER",
        "CHORUS", "SPATIALIZER", "COMB FILTER", "COMPRESSOR", "LO-FI",
        "DELAY", "PLATE REV", "SPRING REV", "DARK REV",
    ),
    fallback="NONE",
)
