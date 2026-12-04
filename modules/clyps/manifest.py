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
                  "temp saves, card reloads, one BLKPYRAMD per core): all pass"),))
