"""SIDECHAIN_COMPRESSOR -- stock COMPRESSOR with a side-chain KEY from any track and a base-width key filter: MON, KEY, KGN, KBAS and KWID on page 2.

Source: `upstream/` is Zac Kyoti's repository (Zac-Kyoti/octatrack-kyoti-fw,
submodule, pinned to `fb02cf5`). The declaration is
`upstream/octabam-modules/sidechain-compressor/manifest.py`: two linked units
(`patch_sidechain.s`, and `ui_switch.s`: KEY's 9-position rotary switch and KWID's link clip),
placed in a ROM cave or DRAM by the `PLACE` setting
(`octabam.sidechain-compressor`, default CAVE), re-linked and compared with the author's own bytes
(`reference`) every build, and a DSP section reached only from four hooks
(`MenuEntry.stock_dsp`: the effect is stock COMPRESSOR). Its source paths are
derived from its own directory, so it is executed here from the source on disk,
as the registry does for every manifest, and this file only re-exports its
MODULE. Nothing inside `upstream/` is edited here.

"""

import dataclasses
import pathlib
import runpy

from remix.schema import Category, Evidence, Gate, Level

_UPSTREAM = pathlib.Path(__file__).resolve().parent / "upstream" / "octabam-modules" / "sidechain-compressor" / "manifest.py"

MODULE = runpy.run_path(str(_UPSTREAM), run_name="remix_manifest_sidechain_compressor")["MODULE"]
# The module table's fields are octabam's (README.md, `make docs`), so they
# are added here rather than in the author's manifest.
MODULE = dataclasses.replace(
    MODULE, category=Category.TRACK, author="Zac Kyoti", author_url="https://github.com/Zac-Kyoti",
    evidence=(Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="OCTABAM33", date="2026-10-26",
        note="an earlier pin's octabam form (remixes/test/sidechain-compressor) on the author's MKI as OCTABAM33, 26 Oct"
             " 2026: KBAS/KWID, MON's switch and its OFF on older projects, KEY's pressed turn, the fades, all "
             "good; the key-filter table fix alone as OCTABAM32, 25 Oct 2026. The author's standalone image "
             "(140C_SCKF4) and KYOTI V1.6 on the author's MKI, 22 Oct 2026, and KEY's rotary switch and KWID's "
             "clip in the standalone image, 23 Oct 2026: page 2, KBAS/KWID ranges and readouts, a kick fundamental"
             " keyed at short attack and release, MON and KEY declick, load with 1 + 7 and 4 + 4 COMPRESSOR/DJ EQ "
             "per core. The previous version's octabam form ran on the unit on 4 Oct 2026"),
        Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="OB_SCMK1", date="2026-12-11",
            note="the octabam remix with MUTE STOPS: off and on, the solo cases, the setting kept "
                 "across a power cycle, and MUTE MODES"),
        Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="OB_K127A", date="2026-12-13",
            note="the octabam remix with sc_key127: KEY T8 with KGN -64, KBAS OFF and KWID 0.5 dialled by hand "
                 "stays (no reset), and survives a save and reload; a COMPRESSOR saved on stock firmware (OT DEMO "
                 "Part 2 T1 FX2) loads with KEY OFF"),
        Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="OB_KB7E1", date="2026-12-18",
            note="the pin 4496c0a in the octabam remix (key bus at Y:$7E00, MON at Y:$BE00): KEY from a track on the same "
                 "core and on the other core ducks, MON on and off fades cleanly, MON on two COMPRESSORs (T2, T6) "
                 "without bleed, and DARK REV at long decay and high mix on the FX2 of T1, T2, T5 and T6 with the "
                 "side-chain running: no artifacts, ducking and MON unchanged"),
        Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="OCTABAM86", date="2026-12-28",
            note="KEY RANGE in the octabam remix (this pin without MUTE STOPS' MON skip): a COMPRESSOR saved on stock "
                 "firmware (OT DEMO Part 2 T1 FX2) shows KEY OFF, MON OFF, KGN -64, KBAS OFF and KWID 0.5 with the switch "
                 "at OFF; the first KEY turn gives T1 with KGN 0 and KWID OFF; KEY stops at OFF and T8 and the switch "
                 "follows; ducking with MON off and on"),
        Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="OCTABAM87", date="2026-12-28",
            note="this pin in the octabam remix with MUTE STOPS on: a muted KEY track stops the ducking with MON off, "
                 "is heard through MON on, the ducking stops again at MON off and comes back on unmute"),
        Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="KYOTI1.9BC", date="2026-12-28",
            note="the author's KYOTI V1.9BC image with this source: KEY T8, KGN -64, KBAS OFF and KWID 0.5 set by hand "
                 "kept through a save, reload and power cycle; RELOAD PART and a CLYPS full load of a stock-saved "
                 "COMPRESSOR come back KEY OFF; 20-30 Part changes between a COMPRESSOR and another effect while "
                 "playing; MUTE MODES with a key track; this octabam form not flashed for these")),)
# MUTE STOPS (the DRAM unit sc_mk): octabam's gate runs the linked hook against voice-record fixtures.
MODULE = dataclasses.replace(
    MODULE, gates=tuple(MODULE.gates) + (
        Gate("tools/verify/verify_sc_mute_key.py", remix_arg=False, venv=True, stage="image"),))
