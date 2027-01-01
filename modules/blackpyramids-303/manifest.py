"""BLACKPYRAMIDS_303 -- BLKPYRAMD, a TB-303 voice (adapted from Open303, recalibrated on the TB-303's circuit, on
the DSP56300) as a track machine, one per DSP core.

Source: `upstream/` is Zac Kyoti's repository (Zac-Kyoti/octatrack-kyoti-fw,
submodule, pinned to `ad86933`). The declaration is
`upstream/octabam-modules/blackpyramids-303/manifest.py`: one DRAM unit (`bp_runtime.s`, the
ColdFire runtime generated from its sources as a MACHINES client), re-linked and compared with the author's own
bytes (`reference`) every build; 29 detours and the FLEX renderer `SymbolRef` (the machine list, SRC SETUP and the
Part validator are MACHINES', which asks the module's page, keep, admit and change hooks); and the DSP voice
as a `DspSection` (`bp_sect.asm`) that the builder places like any effect's code, entered by a `DspHook`
at the source seam, its X and Y declared as `DspRange` claims.
Its source paths are derived from its own directory, so it is executed here from the source on
disk, as the registry does for every manifest, and this file only re-exports its MODULE. Nothing
inside `upstream/` is edited here.
"""

import dataclasses
import pathlib
import runpy

from remix.schema import Category, Evidence, Level

_UPSTREAM = pathlib.Path(__file__).resolve().parent / "upstream" / "octabam-modules" / "blackpyramids-303" / "manifest.py"

MODULE = runpy.run_path(str(_UPSTREAM), run_name="remix_manifest_blackpyramids_303")["MODULE"]
# The author's conflict with SCALE QUANTIZER names the MIDI note site 0x4000e746,
# which SCALE QUANTIZER no longer claims (SYNTH MACHINE's po_mon took it, 30 Sep
# 2026: modules/quantizer). The three CHROMATIC sites the two do share are
# bridged by HOOKS (modules/hooks, chromatic), so that one conflict is dropped
# here; the author's manifest is not edited.
MODULE = dataclasses.replace(MODULE, conflicts=tuple(
    c for c in MODULE.conflicts if c[0] != "SCALE QUANTIZER"))
# The module table's fields are octabam's (README.md, `make docs`), so they
# are added here rather than in the author's manifest.
MODULE = dataclasses.replace(
    MODULE, category=Category.MACHINES, author="Zac Kyoti", author_url="https://github.com/Zac-Kyoti",
    evidence=(Evidence(Level.EMULATOR, who="Zac Kyoti", date="2026-12-29",
        ref="tools/verify/verify_hooks.py",
        note="beside OCTA303 and WAVE CF (remixes/test/bp-machines): the FLEX renderer chain o3_render -> wc_render -> "
             "ot_render -> stock; HOOKS' machine_ui draws BLKPYRAMD's 3 and its row 7 from ot_row_type in the built "
             "image under Unicorn; MACHINES' gate; upstream/tools/ot303/verify_mc_client.py (its page on row 7, the "
             "one-per-core refusal, parked knobs, SRC SETUP's rows) and octabam_image_check.py: all pass"),
        Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="OCTABAM88", date="2026-12-29",
        note="this MACHINES client form (remixes/test/blackpyramids-303, octabam main with the client merged): both "
             "cores, ONE 303 PER CORE! from the list and a paste, its knobs back after FLEX and back with AMP and LFO "
             "kept, WAVE in SRC SETUP, a project saved and reloaded, Part and pattern changes, ties and slides: all good"),
        Evidence(Level.EMULATOR, who="Zac Kyoti", date="2026-12-29",
        ref="upstream/tools/ot303/host_check.py",
        note="the section with one-word branches (short_branches, dsp_asm -short): 923 P words on payload A and 920 "
             "on B (977 / 974 every branch long), the standalone's instructions; BIT-EXACT against the integer twin "
             "on both payloads, table in X or P at four orgs; saw 280.7 / square 296.6 cycles a sample and 47.8 a "
             "non-BP record, the standalone's (283.3 / 300.2 / 51.5 every branch long); octabam's assemble_syms "
             "writes the same words at each (upstream/tools/ot303/octabam_section_check.py)"),
        Evidence(Level.EMULATOR, who="Zac Kyoti", date="2026-12-28",
        ref="upstream/tools/ot303/verify_mc_client.py",
        note="this MACHINES client form (remixes/test/blackpyramids-303, MACHINES in it), by the panel's keys under "
             "ot_emu: STATIC -> BLKPYRAMD on T2 and T6 through MACHINES' commit (both Part copies, the defaults, its "
             "page as row 5's), a second on T2's core refused (bp_mc_admit, ONE 303 PER CORE!), BLKPYRAMD -> FLEX "
             "leaving the Part as stock left it, its knobs parked and back (PTCH and CUT through the signing), WAVE "
             "edited in SRC SETUP: all pass"),
        Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="BP_OBVRB2", date="2026-12-18",
        note="the section form (before the MACHINES client) beside SIDECHAIN_COMPRESSOR (key bus at Y:$7E00) and VERBERATION, in a local "
             "octabam-verbs set on main of that day: both voices play; SC keyed from BP on the same and the other "
             "core, with MON; SC ducking BP; VERBERATION on BP's FX2; pattern and Part changes: all pass. "
             "remixes/test/bp-section-fx (OB_BPSFX1) and remixes/test/blackpyramids-303 (OB_BPSEC1), 2026-12-15: "
             "play and sound as the author's standalone, with the ties fault that pin b9cdde7 fixed"),
        Evidence(Level.EMULATOR, who="Zac Kyoti", image="OB_BPFIX1", date="2026-12-15",
        ref="upstream/tools/ot303/diag_tie_trigless.py",
        note="this octabam form at pin b9cdde7 (remixes/test/blackpyramids-303): a line of notes, trigless-lock ties "
             "and slide trigs at 120 BPM sends every gate as written; a trig forced stray at the pattern wrap is "
             "still taken, and a forced pairing shift drops the stale note so the held note keeps its ties. The same "
             "ColdFire runtime in the author's standalone image on the MKI: ties and slides held through long "
             "hands-off runs, where before the note after the pattern's first lost them now and then. This octabam "
             "form with it not flashed (the earlier form, the voice written over SPRING REV)"),
        Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="OCTABAM46", date="2026-12-12",
        note="the earlier form (the voice written over SPRING REV), with the light voice (remixes/test/blackpyramids-303): boot, BLKPYRAMD on T1 and "
             "T5 and a second on T2 refused, the FX2 list (SPRING REV gone, PLATE REV there), both cores alike, "
             "PTCH C0-C6 with octave steps, very short notes, click-free note starts, CUT / RES sweeps, a cued "
             "Part switch without pop, a tie across the pattern end, the first note after a load or Part switch, "
             "switching away with no stray sample, a project round trip, by ear the same as the author's "
             "KYOTI V1.9BC: all pass (at pin 7ea1d26; pin 8e23b65 changes only how the ColdFire runtime computes the "
             "words, the same records bit for bit on the bench)"),
        Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="OCTABAM45", date="2026-11-28",
        note="the earlier form (the voice written over SPRING REV) beside VARISPEED (remixes/test/bp-varispeed): VARI round trips through BLKPYRAMD, "
             "choosing it while a track plays, switching away with no FLEX-sample blip, one per core (machine "
             "list, TRACK PASTE, SRC page paste), cued Part switches back and forth between two tracks of a core "
             "(the last step plays, no pop), ties across a pattern change, the first note's GATE, a project round "
             "trip: all pass (OCTABAM44 2026-11-27: all but the back-and-forth Part switch, fixed in this pin)"),
        Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="OCTABAM43", date="2026-11-19",
        note="remixes/test/blackpyramids-303 with one BLKPYRAMD per core on every path, SRC page copy / paste and "
             "the Part / pattern change fixes: all checks pass; earlier forms 19 / 21 Oct 2026, the author's "
             "standalone images 14 Oct - 3 Nov 2026 (FINAL voices ecc85887, 88d49307, 5b7dfb2f)"),))
