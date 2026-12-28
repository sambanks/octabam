"""OCTA303 SEAM beside SAWWW: both DSP source-seam voices chained at the per-track source seam, with dEVILish and the
stock effects that leave room for both sections and their tables in DJ EQ's curve bank."""

from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="octa303-sawww",
    family="mods",
    evidence=(Evidence(Level.EMULATOR, ref="tools/verify/verify_dsp_source_seam.py",
        note="built; OCTA303 (hybrid seam, X:$7c00), SAWWW (3-note chord, X:$7b00) and a plain FLEX sample track "
             "played together on Core B by the sequencer under the port (verify_dsp_source_seam.py); not flashed"),),
    doc="the hybrid OCTA-303 (OCTA303 SEAM) and SAWWW chained at the DSP source seam, with dEVILish and the stock "
        "effects but DJ EQ, COMPRESSOR, LO-FI, PLATE REV and PHASER.",
    modules=("OCTA303", "OCTA303 SEAM", "DEVILISH", "SAWWW", "FILTER", "EQUALIZER", "FLANGER",
             "CHORUS", "SPATIALIZER", "COMB FILTER",
             "DELAY", "SPRING REV", "DARK REV"),
    fx1=("FILTER", "EQUALIZER", "FLANGER", "CHORUS", "SPATIALIZER", "COMB FILTER", "DEVILISH"),
    fallback="NONE",
)
