"""CLYPS -- a clip launcher and reload suite, in the spirit of Ableton Live's Session view.

Source: `upstream/` is Zac Kyoti's repository (Zac-Kyoti/octatrack-kyoti-fw, submodule). The
declaration is `upstream/octabam-modules/clyps/manifest.py`: one DRAM unit (`tools/clyps/patch_clyps.s`
assembled with CL_OCTABAM), its sites read from the author's own builder, compared with the author's
bytes (`reference`) every build. Its paths are derived from its own directory, so it is executed here
from the source on disk, and this file re-exports its MODULE with its proofs on a unit added. Nothing
inside `upstream/` is edited here.
"""

import dataclasses
import pathlib
import runpy

from remix.schema import Evidence, Level

_UPSTREAM = pathlib.Path(__file__).resolve().parent / "upstream" / "octabam-modules" / "clyps" / "manifest.py"

MODULE = runpy.run_path(str(_UPSTREAM), run_name="remix_manifest_clyps")["MODULE"]

MODULE = dataclasses.replace(MODULE, evidence=(
    Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="CLYPS-BP 5", date="2026-12-03",
             note="this octabam form beside BLACKPYRAMIDS_303 (remixes/test/clyps-bp): a new project starts with no "
                  "names and no temp saves, TRACK + [NO] says SAVE FIRST! until a TRACK + [YES], SAVE AS NEW retakes "
                  "the originals and an open view drops its x marks, [NO] hides a showing Multi before it closes "
                  "CLYPS, and the earlier test images' lists (loads with and without sound, Direct Jump on and off, "
                  "temp saves, card reloads, one BLKPYRAMD per core): all pass"),
    Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="CLYPS-MC 12", date="2026-12-05",
             note="this octabam form beside OCTA303, WAVE CF and CX OSC (remixes/test/clyps-machines): a load with its "
                  "sound past a limit refused whole with the list's message; a refused card reload shows that message "
                  "alone, an allowed one its toast after the read; a waiting load that loses its room cancelled with "
                  "T3 LOAD CANCELLED (two: 2 LOADS CANCELLED) while the list's pick stays; a Multi brought back keeps "
                  "a member active track and moves a non-member to the member it was last left on: all pass"),
    Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="CLYPS-MC 13", date="2026-12-12",
             note="this octabam form beside OCTA303, WAVE CF and CX OSC (remixes/test/clyps-machines), CLYPS answering "
                  "cl_mc_after: with a load with its sound waiting, a machine picked or pasted on another track that "
                  "would break the limit once it lands is refused with MACHINE LIMIT and the load lands; cancelled "
                  "first, the same pick is allowed; a pick on the waiting track itself is allowed and the load "
                  "replaces it; a waiting load that removes a machine leaves the Part counted as it is; a refused "
                  "load with its sound says MACHINE LIMIT; a stock Part reload that brings a machine back cancels "
                  "the waiting load with T3 LOAD CANCELLED over MACHINE LIMIT: all pass"),
    Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="CLYPS-MC 14", date="2026-12-19",
             note="this octabam form beside OCTA303, WAVE CF and CX OSC (remixes/test/clyps-machines), CLYPS asking "
                  "HOOKS' mc_admit_track on a scratch copy of the Part with its loads applied (no rules of its own): "
                  "the CLYPS-MC 13 list again (a waiting load keeps its room against a pick and a paste, the cancel "
                  "control, a pick on the waiting track, a waiting load that removes a machine, MACHINE LIMIT on a "
                  "refused load, T3 LOAD CANCELLED over MACHINE LIMIT after a stock Part reload), a CX OSC loaded with "
                  "its sound beside an OCTA303 and a WAVE CF lands as the list allows, a third OCTA303 is refused, and "
                  "a waiting load lands on time at the pattern change: all pass"),))
