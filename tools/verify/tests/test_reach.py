"""The path classifier, against a fake registry and a fake dependency graph:
no manifests, no firmware."""
import json
import os
import pathlib
import re
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import reach

MAKE_BASE = """\
BUILD ?= 79
define need-remix
@test -n "$(REMIX)"
endef
.PHONY: bus
bus: ## the build
\tpython3 tools/build/build_bus.py
verify-shared: ## shared
\tpython3 tools/remix/selftest.py
\tpython3 tools/verify/verify_knob_clicks.py
verify-remix: ## per remix
\tpython3 tools/verify/verify_menu.py
\tpython3 tools/verify/verify_set.py
accept: ## runner
\tpython3 tools/verify/acceptance.py
ci-dsp: ## ci
\tscripts/vendor.sh dsp56300
render: ## a tool
\tpython3 tools/harness/render_reverb.py
"""


def ctx(make_head=MAKE_BASE, make_base=MAKE_BASE):
    deps = {
        "tools/build/build_bus.py": {"tools/remix/schema.py", "tools/build/dsp_modmap.py"},
        "tools/remix/schema.py": set(),
        "tools/build/dsp_modmap.py": set(),
        "tools/remix/selftest.py": {"tools/remix/schema.py", "tools/build/stock_labels.py"},
        "tools/verify/verify_knob_clicks.py": {"tools/harness/send_probe.py"},
        "tools/verify/verify_menu.py": {"tools/remix/schema.py"},
        "tools/verify/verify_set.py": {"tools/hw/ot_project.py", "tools/emu/emu_bringup.py"},
        "tools/verify/verify_character.py": {"tools/harness/send_probe.py"},
        "tools/verify/verify_burn.py": {"tools/harness/rig_render.py"},
        "tools/harness/rig_render.py": {"tools/harness/send_probe.py"},
        "tools/harness/pressure.py": {"tools/harness/rig_render.py"},
        "tools/verify/verify_docs.py": {"tools/remix/index.py"},
        "tools/hw/bcr2000.py": {"tools/remix/schema.py"},
        "tools/harness/render_reverb.py": {"tools/harness/send_probe.py"},
    }
    return reach.Context(
        module_key={"character": "CHARACTER", "miniverb": "MINIVERB", "orphan": "ORPHAN", "send": "SEND"},
        remixes_of={"CHARACTER": ["bamsep26", "usb"], "MINIVERB": ["miniverb"], "ORPHAN": [], "SEND": ["bamsep26", "usb"]},
        gate_owners={"tools/verify/verify_character.py": ["CHARACTER"], "tools/verify/verify_burn.py": ["SEND"]},
        remixes=["bamsep26", "miniverb", "usb"],
        exists=lambda path: path not in ("modules/gone", "remixes/gone", "remixes/test/gone"),
        deps=deps,
        shared_scripts=reach.recipe_scripts(make_head, "verify-shared") | {"tools/verify/verify_docs.py"},
        remix_scripts=reach.recipe_scripts(make_head, "verify-remix"),
        gate_shared={"tools/verify/verify_character.py": True, "tools/verify/verify_burn.py": False},
        make_base=make_base, make_head=make_head)


SHARED_ALL = 'make check-shared REMIXES="bamsep26 miniverb usb"'
REMIX_ALL = ["make check-remix REMIX=bamsep26", "make check-remix REMIX=miniverb", "make check-remix REMIX=usb"]
EVERY = [SHARED_ALL] + REMIX_ALL
ACCEPT_ALL = 'make accept REMIXES="bamsep26 miniverb usb" STRESS_SOURCE=${STRESS_SOURCE}'
# The floor is the cover: bamsep26 carries CHARACTER and SEND, miniverb
# MINIVERB; usb adds nothing bamsep26 has not.
SHARED = 'make check-shared REMIXES="bamsep26 miniverb"'
REMIX = ["make check-remix REMIX=bamsep26", "make check-remix REMIX=miniverb"]
COVER = [SHARED] + REMIX
ACCEPT = 'make accept REMIXES="bamsep26 miniverb" STRESS_SOURCE=${STRESS_SOURCE}'
IDENTITY = "python3 tools/verify/image_identity.py --base ${BASE}"
BUS = "python3 tools/verify/verify_bus.py --base ${BASE}"
BUILD = ["make test-acceptance", "scripts/refhash.sh check", BUS, IDENTITY, SHARED]


def commands(paths, accept_runs_check=False, c=None):
    return [cmd for _, cmd, _ in reach.plan(reach.classify(paths, c or ctx()), accept_runs_check)]


def note(path, c=None):
    return reach.classify([path], c or ctx())[0][2]


class DefaultRemixTests(unittest.TestCase):
    """QUICK checks octabam, and only it, for every module it carries."""

    def quick(self, remixes_of, remixes):
        return reach.Context(
            module_key={"character": "CHARACTER", "miniverb": "MINIVERB"}, remixes_of=remixes_of, gate_owners={},
            remixes=remixes, deps={}, shared_scripts=(), remix_scripts=(), quick=True, test_remixes=(),
            make_base=MAKE_BASE, make_head=MAKE_BASE)

    def test_a_module_octabam_carries_is_checked_on_octabam_alone(self):
        c = self.quick({"CHARACTER": ["bamsep26", "octabam", "usb"], "MINIVERB": ["miniverb"]},
                       ["bamsep26", "miniverb", "octabam", "usb"])
        self.assertEqual(c.carriers(["bamsep26", "octabam", "usb"]), ["octabam"])
        self.assertEqual(c.carriers(["miniverb"]), ["miniverb"])
        self.assertEqual(c.carriers(["bamsep26", "usb"]), ["bamsep26", "usb"])

    def test_octabam_is_the_floor_and_the_cover_stands_in_without_it(self):
        both = self.quick({"CHARACTER": ["bamsep26", "octabam"], "MINIVERB": ["miniverb"]}, ["bamsep26", "miniverb", "octabam"])
        self.assertEqual(both.floor, ["octabam"])
        without = self.quick({"CHARACTER": ["bamsep26"], "SEND": ["bamsep26"], "MINIVERB": ["miniverb"]}, ["bamsep26", "miniverb"])
        self.assertEqual(without.floor, ["bamsep26"])

    REMIX_SRC = """from remix.schema import Remix
REMIX = Remix(name="usb", family="rig", modules=({mods}), fallback="CHARACTER", doc={doc!r}, name_tag={tag})
"""

    def selection(self, base_mods, head_mods, doc="a", tag=False, name="usb"):
        src = lambda mods, d, t: self.REMIX_SRC.format(mods="".join(f"{m!r}, " for m in mods), doc=d, tag=t)
        files = {f"remixes/{name}/remix.py": (src(base_mods, "a", False), src(head_mods, doc, tag))}
        return reach.Context(
            module_key={"character": "CHARACTER", "scope": "SCOPE", "miniverb": "MINIVERB"},
            remixes_of={"CHARACTER": ["octabam", "usb"], "SCOPE": ["octabam"], "MINIVERB": ["usb"]},
            gate_owners={}, remixes=["octabam", "usb"], deps={}, shared_scripts=(), remix_scripts=(), quick=True,
            test_remixes=(), make_base=MAKE_BASE, make_head=MAKE_BASE, exists=lambda path: True,
            read=lambda path: files[path][1] if path in files else None,
            read_base=lambda path: files[path][0] if path in files else None)

    def test_a_user_remix_whose_selection_changed_checks_its_floor_and_those_modules(self):
        # octabam carries the test load; usb runs where it differs
        for added in (("SCOPE",), ("MINIVERB",), ("SCOPE", "MINIVERB")):
            c = self.selection(("CHARACTER",), ("CHARACTER",) + added, doc="a, and more")
            keys = ",".join(sorted(added))
            self.assertEqual(commands(["remixes/usb/remix.py"], c=c),
                             [f'make check-shared REMIXES="usb" MODULES="{keys}"',
                              f'make check-remix REMIX=usb MODULES="{keys}"',
                              'make accept REMIX=usb STRESS_SOURCE=${STRESS_SOURCE}'])
        c = self.selection(("CHARACTER", "SCOPE"), ("CHARACTER",))
        self.assertIn("modules SCOPE added or removed", note("remixes/usb/remix.py", c))

    def test_any_other_remix_change_checks_the_whole_remix(self):
        whole = ["make check REMIX=usb", "make accept REMIX=usb STRESS_SOURCE=${STRESS_SOURCE}"]
        # a setting beside the module
        c = self.selection(("CHARACTER",), ("CHARACTER", "SCOPE"), tag=True)
        self.assertEqual(commands(["remixes/usb/remix.py"], c=c), whole)
        # the default remix itself
        c = self.selection(("CHARACTER",), ("CHARACTER", "SCOPE"), name="octabam")
        self.assertEqual(commands(["remixes/octabam/remix.py"], c=c)[0], "make check REMIX=octabam")

    def test_full_checks_every_carrier_and_the_cover(self):
        c = reach.Context(module_key={"character": "CHARACTER"}, remixes_of={"CHARACTER": ["bamsep26", "octabam"]},
                          gate_owners={}, remixes=["bamsep26", "octabam"], deps={}, shared_scripts=(),
                          remix_scripts=(), quick=False, test_remixes=(), make_base=MAKE_BASE, make_head=MAKE_BASE)
        self.assertEqual(c.carriers(["bamsep26", "octabam"]), ["bamsep26", "octabam"])
        self.assertEqual(c.floor, ["bamsep26"])


class ModuleAndRemixTests(unittest.TestCase):
    def test_module_reaches_every_remix_that_carries_it(self):
        # the shared half scoped to the module's own shared gates
        self.assertEqual(commands(["modules/character/engine.asm"]),
                         ['make check-shared REMIXES="bamsep26 usb" MODULES="CHARACTER"',
                          'make check-remix REMIX=bamsep26 MODULES="CHARACTER"', 'make check-remix REMIX=usb MODULES="CHARACTER"',
                          'make accept REMIXES="bamsep26 usb" STRESS_SOURCE=${STRESS_SOURCE}'])

    def test_accept_runs_the_checks_of_the_remixes_it_accepts(self):
        self.assertEqual(commands(["modules/character/engine.asm"], accept_runs_check=True),
                         ['make accept REMIXES="bamsep26 usb" STRESS_SOURCE=${STRESS_SOURCE}'])
        cmds = commands(["modules/miniverb/a.asm", "tools/verify/verify_character.py"], accept_runs_check=True)
        # a verifier's own gate alone, not the rest of the shared half
        self.assertEqual(cmds, ['make check-shared REMIXES="bamsep26 usb" MODULES="CHARACTER" SHARED_PART=modules '
                                'MODULE_GATES_ONLY=tools/verify/verify_character.py',
                                "make accept REMIX=miniverb STRESS_SOURCE=${STRESS_SOURCE}"])

    def test_submodule_pin_is_the_module(self):
        self.assertEqual(commands(["modules/miniverb/upstream"]),
                         ['make check-shared REMIXES="miniverb" MODULES="MINIVERB"', 'make check-remix REMIX=miniverb MODULES="MINIVERB"', "make accept REMIX=miniverb STRESS_SOURCE=${STRESS_SOURCE}"])

    def test_module_no_remix_carries_is_the_selftests_refusal(self):
        self.assertIn("no remix carries", note("modules/orphan/manifest.py"))
        self.assertEqual(commands(["modules/orphan/manifest.py"]), ["python3 tools/remix/selftest.py"])

    def test_removed_module_directory_runs_nothing_and_says_so(self):
        self.assertIn("removed module directory", note("modules/gone/manifest.py"))
        self.assertEqual(commands(["modules/gone/manifest.py"]), [])

    def test_unknown_but_present_module_directory_is_the_floor(self):
        self.assertEqual(commands(["modules/mystery/manifest.py"]), COVER)

    def test_template_runs_nothing(self):
        self.assertEqual(commands(["modules/_template/manifest.py"]), [])

    def test_remix_selection_and_readme(self):
        self.assertEqual(commands(["remixes/miniverb/remix.py"]),
                         ["make check REMIX=miniverb", "make accept REMIX=miniverb STRESS_SOURCE=${STRESS_SOURCE}"])
        self.assertEqual(commands(["remixes/miniverb/README.md"]), ["python3 tools/verify/verify_docs.py"])
        self.assertEqual(commands(["modules/miniverb/README.md"]), ["python3 tools/verify/verify_docs.py"])

    def test_shared_coldfire_selection_reaches_all_official_remixes(self):
        self.assertEqual(commands(["tools/remix/official.py"]), EVERY + [ACCEPT_ALL])

    def test_one_remix_stays_make_check(self):
        self.assertEqual(commands(["remixes/miniverb/remix.py"])[0], "make check REMIX=miniverb")

    def test_removed_remix_runs_the_selftest_and_the_index(self):
        self.assertIn("removed remix", note("remixes/gone/remix.py"))
        self.assertEqual(commands(["remixes/gone/remix.py"]),
                         ["python3 tools/verify/verify_docs.py", "python3 tools/remix/selftest.py"])
        self.assertEqual(commands(["remixes/test/gone/remix.py"]),
                         ["python3 tools/verify/verify_docs.py", "python3 tools/remix/selftest.py"])
        self.assertEqual(commands(["remixes/gone/README.md"]), ["python3 tools/verify/verify_docs.py"])

    def test_test_remix_selection_and_readme(self):
        self.assertEqual(commands(["remixes/test/miniverb/remix.py"]),
                         ["make check REMIX=miniverb", "make accept REMIX=miniverb STRESS_SOURCE=${STRESS_SOURCE}"])
        self.assertEqual(commands(["remixes/test/miniverb/README.md"]), ["python3 tools/verify/verify_docs.py"])


class DependencyTests(unittest.TestCase):
    def test_the_build_and_what_it_imports_reach_refhash_identity_and_the_shared_half(self):
        for p in ("tools/build/build_bus.py", "tools/remix/schema.py", "tools/build/dsp_modmap.py", "dsp/probe.asm"):
            self.assertEqual(commands([p]), BUILD, p)
        self.assertIn("the build", note("tools/remix/schema.py"))
        self.assertIn("identity", note("tools/remix/schema.py"))

    def test_selftest_edit_preserves_module_scope_and_runs_once(self):
        script = "tools/remix/selftest.py"
        self.assertEqual(commands([script]), ["python3 " + script])
        paths = ["modules/character/a.asm", "remixes/test/new/remix.py"]
        c = ctx()
        c.test_remixes = {"new"}
        c.include_tests = False
        base = commands(paths[:1], c=c)
        self.assertEqual(commands(paths + [script], c=c),
                         ["python3 tools/verify/verify_docs.py"] + base)
        self.assertIn('make check-shared REMIXES="bamsep26 usb" MODULES="CHARACTER"', base)
        self.assertIn("python3 " + script, commands([script, "tools/verify/verify_menu.py"]))

    def test_test_only_verifier_routes_through_bound_selection(self):
        c = reach.Context.from_registry(quick=True)
        for path, kind in (("tools/verify/verify_masterless_pickup.py", "check-remix"),
                           ("tools/verify/verify_neighbor_link.py", "check-shared")):
            routes, _ = reach.route_tool(path, c)
            self.assertEqual([k for k, _ in routes], [kind])
            self.assertEqual(reach.remixes_reached([(path, routes, "")]), c.carriers(sorted(c.gate_remixes[path])))

    def test_a_shared_gate_reaches_the_shared_half_only(self):
        for p in ("tools/verify/verify_knob_clicks.py", "tools/build/stock_labels.py"):
            self.assertEqual(commands([p]), [SHARED], p)
        self.assertIn("shared half", note("tools/build/stock_labels.py"))

    def test_a_per_remix_gate_reaches_the_covers_per_remix_halves_only(self):
        for p in ("tools/verify/verify_menu.py", "tools/verify/verify_set.py", "tools/hw/ot_project.py", "tools/emu/emu_bringup.py"):
            self.assertEqual(commands([p]), REMIX, p)
        self.assertIn("the cover (2 of 3 remixes)", note("tools/verify/verify_menu.py"))

    def test_a_manifest_gate_reaches_its_owners(self):
        # remix_arg=False: the owners' shared gate alone, for the owners' remixes
        G = " SHARED_PART=modules MODULE_GATES_ONLY="
        self.assertEqual(commands(["tools/verify/verify_character.py"]),
                         ['make check-shared REMIXES="bamsep26 usb" MODULES="CHARACTER"' + G + "tools/verify/verify_character.py"])
        # remix_arg=True: the gate's own jobs on the owners' remixes, not their whole halves
        self.assertEqual(commands(["tools/verify/verify_burn.py"]),
                         ['make check-remix REMIX=bamsep26 GATES="tools/verify/verify_burn.py"',
                          'make check-remix REMIX=usb GATES="tools/verify/verify_burn.py"'])
        # once=True: run by the shared half, scoped to its owners
        c = ctx()
        c.gate_once = {"tools/verify/verify_burn.py": True}
        self.assertEqual(commands(["tools/verify/verify_burn.py"], c=c),
                         ['make check-shared REMIXES="bamsep26 usb" MODULES="SEND"' + G + "tools/verify/verify_burn.py"])
        self.assertIn("a gate of SEND", note("tools/verify/verify_burn.py"))
        # once=True and the command of a split unit (it needs a project): that remix's line as well
        with mock.patch.dict(reach.SPLIT_EXTRA_UNITS, {"usb": {"burn": ("SEND", "python3 tools/verify/verify_burn.py usb")}}):
            self.assertEqual(commands(["tools/verify/verify_burn.py"], c=c),
                             ['make check-shared REMIXES="bamsep26 usb" MODULES="SEND"' + G + "tools/verify/verify_burn.py",
                              'make check-remix REMIX=usb GATES="tools/verify/verify_burn.py"'])

    def test_a_harness_file_reaches_what_runs_it(self):
        # send_probe: the knob census (shared), Character's gate (shared), the burn (SEND's remixes), the acceptance machinery via pressure
        cmds = commands(["tools/harness/send_probe.py"])
        self.assertIn("make test-acceptance", cmds)
        self.assertIn(ACCEPT, cmds)
        # rig_render also runs under verify_burn (SEND's gate, bamsep26 + usb): usb's check is not
        # among the cover's accepts, so it stays
        self.assertEqual(commands(["tools/harness/rig_render.py"], accept_runs_check=True),
                         ["make test-acceptance", 'make check-remix REMIX=usb MODULES="SEND"', ACCEPT])

    def test_a_file_no_gate_depends_on_reaches_nothing(self):
        for p in ("tools/hw/bcr2000.py", "tools/harness/render_reverb.py", "tools/hw/new_tool.py"):
            self.assertEqual(commands([p]), [], p)
            self.assertEqual(note(p), "no gate depends on it", p)

    def test_the_docs_renderer_reaches_verify_docs_as_a_shared_gate(self):
        self.assertEqual(commands(["tools/remix/index.py"]), [SHARED])

    def test_a_verifier_nothing_runs_is_named(self):
        self.assertEqual(commands(["tools/verify/verify_roll.py"]), [])
        self.assertIn("own make target", note("tools/verify/verify_roll.py"))

    def test_acceptance_machinery_and_classifier(self):
        for p in ("tools/verify/acceptance.py", "tools/harness/pressure.py"):
            self.assertEqual(commands([p]), ["make test-acceptance"] + COVER + [ACCEPT], p)
        self.assertEqual(commands(["tools/verify/reach.py"]), ["make test-acceptance"])
        self.assertEqual(commands(["tools/verify/tests/test_reach.py"]), ["make test-acceptance"])

    def test_the_bus_gate_follows_the_bus(self):
        # a module of remix bus, and the gate itself
        self.assertIn(BUS, commands(["modules/send/send_client.asm"]))
        self.assertIn(BUS, commands(["tools/verify/verify_bus.py"]))
        self.assertNotIn(BUS, commands(["modules/character/engine.asm"]))

    def test_toolchain_and_port(self):
        self.assertEqual(commands(["tools/patches/dsp56300.patch"]), ["make ci-dsp", BUS] + COVER)
        self.assertEqual(commands(["tools/emu/ot_emu/machine.h"]), ["make ci-emu", "make emu-cf"] + REMIX)
        self.assertEqual(commands(["scripts/refhash.sh"]), ["scripts/refhash.sh check"])


class MakefileTests(unittest.TestCase):
    def test_unchanged_makefile_reaches_nothing(self):
        self.assertEqual(commands(["Makefile"]), [])
        self.assertIn("no target", note("Makefile"))

    def test_a_new_target_outside_the_check_graph_reaches_nothing(self):
        head = MAKE_BASE + "ghidra: ## import\n\tpython3 tools/ghidra/ot_ghidra.py\n"
        self.assertEqual(commands(["Makefile"], c=ctx(make_head=head)), [])
        self.assertIn("ghidra", note("Makefile", ctx(make_head=head)))

    def test_a_check_target_reaches_identity_the_cover_and_ci(self):
        head = MAKE_BASE.replace("\tpython3 tools/verify/verify_menu.py\n", "\tpython3 tools/verify/verify_menu.py\n\tpython3 tools/verify/verify_usb.py\n")
        self.assertEqual(commands(["Makefile"], c=ctx(make_head=head)), [IDENTITY] + COVER + ["make ci"])

    def test_a_variable_or_define_reaches_identity_and_the_cover(self):
        self.assertEqual(commands(["Makefile"], c=ctx(make_head=MAKE_BASE.replace("BUILD ?= 79", "BUILD ?= 80"))), [IDENTITY] + COVER + ["make ci"])
        self.assertEqual(commands(["Makefile"], c=ctx(make_head=MAKE_BASE.replace('@test -n "$(REMIX)"', "@true"))), [IDENTITY] + COVER + ["make ci"])

    def test_runner_and_ci_targets(self):
        head = MAKE_BASE.replace("\tpython3 tools/verify/acceptance.py\n", "\tpython3 tools/verify/acceptance.py --x\n")
        self.assertEqual(commands(["Makefile"], c=ctx(make_head=head)), ["make test-acceptance"])
        head = MAKE_BASE.replace("\tscripts/vendor.sh dsp56300\n", "\tscripts/vendor.sh dsp56300 mc68k\n")
        self.assertEqual(commands(["Makefile"], c=ctx(make_head=head)), ["make ci"])

    def test_comments_and_phony_are_not_changes(self):
        head = MAKE_BASE.replace("## the build", "## THE build").replace(".PHONY: bus\n", ".PHONY: bus cycles\n# a note\n")
        self.assertEqual(commands(["Makefile"], c=ctx(make_head=head)), [])

    def test_without_a_base_the_makefile_is_the_cover(self):
        self.assertEqual(commands(["Makefile"], c=ctx(make_base=None)), COVER + ["make ci"])


class PlanTests(unittest.TestCase):
    def test_docs_and_ci(self):
        self.assertEqual(commands(["docs/contributing/MODULES.md", "README.md"]), ["python3 tools/verify/verify_docs.py"])
        self.assertEqual(commands([".github/workflows/ci.yml"]), ["make ci"])

    def test_unclassified_reaches_the_cover_and_says_so(self):
        self.assertIn("unclassified: the cover (2 of 3 remixes)", note("mystery.bin"))
        self.assertEqual(commands(["mystery.bin"]), COVER)

    def test_all_makes_the_floor_every_remix(self):
        c = ctx(); c.floor = list(c.remixes)
        self.assertEqual(commands(["mystery.bin"], c=c), EVERY)
        self.assertEqual(note("mystery.bin", c), "unclassified: every remix")

    def test_the_cover_is_the_fewest_remixes_carrying_every_module(self):
        self.assertEqual(ctx().cover(), ["bamsep26", "miniverb"])
        c = ctx()
        c.remixes_of = {"A": ["x", "y"], "B": ["x"], "C": ["z"]}
        self.assertEqual(c.cover(), ["x", "z"])      # y is a subset of x
        c.remixes_of = {"A": ["x", "y"], "B": ["y"], "C": ["z"], "D": ["x"]}
        self.assertEqual(c.cover(), ["x", "y", "z"])  # B only in y, D only in x
        c.remixes_of = {"A": ["x"], "B": []}
        self.assertEqual(c.cover(), ["x"])           # a module no remix carries is not coverable

    def test_order_is_fixed_and_each_command_once(self):
        cmds = commands(["docs/x.md", "modules/character/a.asm", "tools/build/dsp_modmap.py", "modules/character/b.asm", "tools/verify/verify_menu.py"])
        self.assertEqual(cmds[0], "python3 tools/verify/verify_docs.py")
        self.assertEqual(len(cmds), len(set(cmds)))
        shared = [c for c in cmds if c.startswith("make check-shared")]
        self.assertEqual(shared, [SHARED_ALL])        # the cover's and CHARACTER's shared lines, merged
        self.assertLess(cmds.index("scripts/refhash.sh check"), cmds.index(IDENTITY))
        self.assertLess(cmds.index(IDENTITY), cmds.index(SHARED_ALL))
        self.assertLess(cmds.index(SHARED_ALL), cmds.index("make check-remix REMIX=bamsep26"))
        self.assertEqual(cmds.count("make check-remix REMIX=bamsep26"), 1)

    def test_halves_merge_into_one_shared_line(self):
        # a shared gate + a per-remix gate + one module's full check: one check-shared, one check-remix each
        cmds = commands(["tools/verify/verify_knob_clicks.py", "tools/verify/verify_menu.py", "modules/miniverb/a.asm"])
        self.assertEqual(cmds, COVER + ["make accept REMIX=miniverb STRESS_SOURCE=${STRESS_SOURCE}"])

    def test_manifest_display_fields_alone_reach_the_docs_gate(self):
        base = 'MODULE = Module(name="x", key="X", doc="old", proof=Proof.PORT, proof_note="n", params=(Param("A", doc="a"),))\n'
        head = base.replace('doc="old"', 'doc="new"').replace('proof=Proof.PORT', 'proof=Proof.HARDWARE').replace('doc="a"', 'doc="b"')
        self.assertTrue(reach.manifest_display_only(base, head))
        self.assertTrue(reach.manifest_display_only('"""a docstring"""\n' + base, '"""another"""\n' + head))
        self.assertFalse(reach.manifest_display_only(base, head.replace('key="X"', 'key="Y"')))
        self.assertFalse(reach.manifest_display_only(base, head + 'dear={"A": 1}\n'))
        self.assertFalse(reach.manifest_display_only(None, head))
        c = ctx()
        c.read_base = lambda p: base
        c.read = lambda p: head
        rows = reach.classify(["modules/character/manifest.py"], c)
        self.assertEqual([cmd for _, g, _ in rows for _, cmd in g], ["python3 tools/verify/verify_docs.py"])
        self.assertIn("display fields only", rows[0][2])
        c.read = lambda p: head.replace('key="X"', 'key="Y"')
        self.assertIn('make check-remix REMIX=bamsep26 MODULES="CHARACTER"', [cmd for _, g, _ in reach.classify(["modules/character/manifest.py"], c) for _, cmd in g])

    def test_remix_display_fields_alone_reach_the_docs_gate(self):
        base = 'REMIX = Remix(name="miniverb", doc="old", proof=Proof.PORT, proof_note="n", modules=("MINIVERB",))\n'
        head = base.replace('doc="old"', 'doc="new"').replace('proof_note="n"', 'proof_note="m"')
        c = ctx()
        c.read_base = lambda p: base
        c.read = lambda p: head
        rows = reach.classify(["remixes/miniverb/remix.py"], c)
        self.assertEqual([cmd for _, g, _ in rows for _, cmd in g], ["python3 tools/verify/verify_docs.py"])
        self.assertIn("display fields only", rows[0][2])
        c.read = lambda p: head.replace('("MINIVERB",)', '("MINIVERB", "SEND")')
        self.assertEqual([cmd for _, g, _ in reach.classify(["remixes/miniverb/remix.py"], c) for _, cmd in g],
                         ["make check REMIX=miniverb", "make accept REMIX=miniverb STRESS_SOURCE=${STRESS_SOURCE}"])

    def test_identity_extras_replan_into_the_accept_line_and_the_shards(self):
        queue = [("check-remix", "python3 tools/verify/check_shards.py --jobs 4 bamsep26 miniverb", ["p"]),
                 ("accept", 'make accept REMIXES="bamsep26 miniverb" STRESS_SOURCE=${STRESS_SOURCE} JOBS=4', ["p"])]
        extra = [reach.cmd_check("usb"), reach.cmd_accept("usb")]
        cmds = [c for _, c, _ in reach.replan(queue, extra, stress="/p", jobs=4)]
        self.assertEqual(cmds, ['make accept REMIXES="bamsep26 miniverb usb" STRESS_SOURCE=${STRESS_SOURCE} JOBS=4'])
        cmds = [c for _, c, _ in reach.replan([("check-remix", "make check-remix REMIX=bamsep26", ["p"])],
                                              [reach.cmd_check("usb")], stress=None, jobs=1)]
        self.assertEqual(cmds, ['make check-shared REMIXES="usb"', "make check-remix REMIX=bamsep26", "make check-remix REMIX=usb"])

    def test_a_stale_port_is_detected(self):
        import os, tempfile, time
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / "src").mkdir(); (d / "src/machine.cpp").write_text("x")
            exe = d / "ot_emu"; exe.write_text("bin")
            old = time.time() - 100
            os.utime(d / "src/machine.cpp", (old, old))
            self.assertFalse(reach.port_is_stale(exe, d / "src"))
            os.utime(exe, (old - 100, old - 100))
            self.assertTrue(reach.port_is_stale(exe, d / "src"))
            # a missing binary is stale: without it the port gates SKIP
            self.assertTrue(reach.port_is_stale(d / "missing", d / "src"))

    def test_sharded_gives_the_accept_line_jobs(self):
        items = [("accept", 'make accept REMIXES="bamsep26 miniverb" STRESS_SOURCE=${STRESS_SOURCE}', ["p"]),
                 ("accept", "make accept REMIX=usb STRESS_SOURCE=${STRESS_SOURCE}", ["p"])]
        self.assertEqual([c for _, c, _ in reach.sharded(items, 4)],
                         ['make accept REMIXES="bamsep26 miniverb" STRESS_SOURCE=${STRESS_SOURCE} JOBS=4',
                          "make accept REMIX=usb STRESS_SOURCE=${STRESS_SOURCE}"])
        self.assertEqual(reach.unsharded(reach.sharded(items, 4)), items)

    def test_sharded_collapses_the_check_remix_lines(self):
        items = reach.plan(reach.classify(["tools/verify/verify_menu.py"], ctx()))
        cmds = [c for _, c, _ in reach.sharded(items, 4)]
        self.assertEqual(cmds, ["python3 tools/verify/check_shards.py --jobs 4 bamsep26 miniverb"])
        # one remix: its shared half, then its per-remix half split by gate
        one = reach.plan(reach.classify(["remixes/miniverb/remix.py"], ctx()), accept_runs_check=False)
        self.assertEqual([c for _, c, _ in reach.sharded(one, 4)],
                         ['make check-shared REMIXES="miniverb"', "python3 tools/verify/check_shards.py --jobs 4 miniverb",
                          "make accept REMIX=miniverb STRESS_SOURCE=${STRESS_SOURCE}"])

    def test_scoped_shared_lines_merge_and_an_unscoped_one_wins(self):
        self.assertEqual(reach.shared_modules('make check-shared REMIXES="a" MODULES="KITS,CC MAP"'), ["KITS", "CC MAP"])
        self.assertIsNone(reach.shared_modules('make check-shared REMIXES="a"'))
        cmds = commands(["modules/character/a.asm", "modules/send/b.asm"])
        self.assertIn('make check-shared REMIXES="bamsep26 usb" MODULES="CHARACTER,SEND"', cmds)
        cmds = commands(["modules/character/a.asm", "tools/verify/verify_knob_clicks.py"])
        self.assertEqual([c for c in cmds if c.startswith("make check-shared")], [SHARED_ALL])

    def test_an_unscoped_shared_line_stands_for_its_own_remixes_modules(self):
        # a tool change's floor (miniverb) beside a SEND change on bamsep26:
        # CHARACTER, which only bamsep26 carries and nothing reached, stays out
        rows = [("tools/x.py", [reach.cmd_check_shared(["miniverb"])], ""),
                ("modules/send/b.asm", [reach.cmd_check_shared(["bamsep26"], ["SEND"])], "")]
        cmds = [c for _, c, _ in reach.plan(rows, keys_of=ctx().keys_of)]
        self.assertEqual(cmds, ['make check-shared REMIXES="bamsep26 miniverb" MODULES="MINIVERB,SEND"'])
        # without the remixes' modules the unscoped line wins, as before
        cmds = [c for _, c, _ in reach.plan(rows)]
        self.assertEqual(cmds, ['make check-shared REMIXES="bamsep26 miniverb"'])

    def test_quick_cuts_another_user_remix_to_where_it_differs_from_octabam(self):
        gates = [reach.cmd_check_remix("octabam", ["SEQ"]), reach.cmd_check_remix("octabam-verbs", ["SEQ"]),
                 reach.cmd_check_remix("octabam-verbs"), reach.cmd_check_shared(["octabam-verbs"], ["SEQ"]),
                 reach.cmd_check_remix("octabam-verbs", gates=["tools/verify/verify_verb_parts.py"])]
        c = reach.Context.from_registry(quick=True, include_tests=False)
        self.assertEqual(c.differing(gates), [gates[0], reach.cmd_check_remix("octabam-verbs", ["=SEQ"]), *gates[2:]])
        import check_shards
        cut, was = (check_shards.job_names("octabam-verbs", [k]) for k in ("=SEQ", "SEQ"))
        self.assertTrue(set(cut) < set(was))
        self.assertTrue({"cycles", "dirty-state", "menu", "set", "usb", "image:seq"} <= set(cut))
        full = reach.Context.from_registry(quick=False, include_tests=False)
        self.assertEqual(full.differing(gates), gates)

    def test_per_remix_lines_carry_their_modules_into_the_shards(self):
        rows = [("modules/send/a.asm", [reach.cmd_check_remix("bamsep26", ["SEND"])], ""),
                ("modules/character/b.asm", [reach.cmd_check_remix("bamsep26", ["CHARACTER"])], "")]
        self.assertEqual([c for _, c, _ in reach.plan(rows)],
                         ['make check-remix REMIX=bamsep26 MODULES="CHARACTER,SEND"'])
        rows.append(("tools/x.py", [reach.cmd_check_remix("bamsep26")], ""))
        self.assertEqual([c for _, c, _ in reach.plan(rows)], ["make check-remix REMIX=bamsep26"])
        items = reach.sharded([("check-remix", 'make check-remix REMIX=bamsep26 MODULES="CHARACTER,SEND"', ["p"]),
                               ("check-remix", 'make check-remix REMIX=usb MODULES="SEND"', ["p"])], 3)
        # each remix keeps its scope: a line per scope
        self.assertEqual([c for _, c, _ in items],
                         ['python3 tools/verify/check_shards.py --jobs 3 --modules "CHARACTER,SEND" bamsep26',
                          'python3 tools/verify/check_shards.py --jobs 3 --modules "SEND" usb'])
        self.assertEqual(reach.shards_line(items[0][1]), (["bamsep26"], ["CHARACTER", "SEND"]))
        self.assertEqual([c for _, c, _ in reach.unsharded(items)],
                         ['make check-remix REMIX=bamsep26 MODULES="CHARACTER,SEND"',
                          'make check-remix REMIX=usb MODULES="SEND"'])

    def test_a_whole_remix_does_not_widen_a_scoped_one(self):
        items = [("check-shared", 'make check-shared REMIXES="octabam octabam-bus"', ["a"]),
                 ("check-remix", "make check-remix REMIX=octabam", ["a"]),
                 ("check-remix", 'make check-remix REMIX=octabam-bus MODULES="SEND"', ["b"]),
                 ("check-remix", "make check-remix REMIX=usb", ["c"])]
        out = reach.sharded(items, 3)
        self.assertEqual(out[1:], [
            ("check-remix", "python3 tools/verify/check_shards.py --jobs 3 octabam usb", ["a", "c"]),
            ("check-remix", 'python3 tools/verify/check_shards.py --jobs 3 --modules "SEND" octabam-bus', ["b"])])
        self.assertEqual(sorted(c for _, c, _ in reach.unsharded(out)), sorted(c for _, c, _ in items))

    def test_a_variant_only_gate_is_a_gate_of_its_module(self):
        from remix import registry
        scripts = {g.script for g in reach.variant_gates(registry.modules()["USB"])}
        self.assertIn("tools/verify/verify_usb_post.py", scripts)
        self.assertIn("tools/verify/verify_usb_align.py", scripts)

    def test_selection_only_store_gate_reaches_its_actual_clients(self):
        context = reach.Context.from_registry()
        script = "tools/verify/verify_store_part_selection.py"
        self.assertEqual(context.gate_owners[script], ["STORE"])
        self.assertEqual(context.gate_remixes[script],
                         {"chords", "chords-alone", "cxosc-core", "delay-ring-reclaim", "granular-bus",
                          "granular-octabam", "hooks-boot", "lfo-phase-smooth", "midi-follow",
                          "midi-follow-events", "midi-routing", "midi-routing-scenes", "octabam",
                          "octabam-bus", "octabam-verbs", "scales", "scales-quantizer", "seq"})
        rows = reach.classify([script], context)
        self.assertEqual(reach.remixes_reached(rows),
                         ["chords", "chords-alone", "cxosc-core", "delay-ring-reclaim", "granular-bus",
                          "granular-octabam", "hooks-boot", "lfo-phase-smooth", "midi-follow",
                          "midi-follow-events", "midi-routing", "midi-routing-scenes", "octabam",
                          "octabam-bus", "octabam-verbs", "scales", "scales-quantizer", "seq"])

    def test_remixes_reached(self):
        rows = reach.classify(["modules/character/a.asm", "remixes/miniverb/remix.py"], ctx())
        self.assertEqual(reach.remixes_reached(rows), ["bamsep26", "miniverb", "usb"])
        rows = reach.classify(["tools/verify/verify_knob_clicks.py"], ctx())
        self.assertEqual(reach.remixes_reached(rows), ["bamsep26", "miniverb"])


class GraphTests(unittest.TestCase):
    def test_path_refs_count_runs_and_reads_not_prose(self):
        src = '''
"""tools/harness/prose.py is named in this docstring."""
import subprocess, sys
# tools/harness/comment.py
subprocess.run([sys.executable, "tools/harness/run_me.py", "--x"])
p = ROOT / "tools/hw/read_me.py"
print("see tools/harness/message.py")
sys.exit(f"run tools/harness/exit_msg.py first")
open("scripts/opened.sh")
'''
        self.assertEqual(reach.path_refs(src), {"tools/harness/run_me.py", "tools/hw/read_me.py", "scripts/opened.sh"})

    def test_resolve_import_by_toolpath_rules(self):
        known = {"tools/remix/__init__.py", "tools/remix/schema.py", "tools/harness/send_probe.py", "tools/hw/ot_bank.py"}
        ex = known.__contains__
        self.assertEqual(reach.resolve_import("remix", ["schema"], ex), {"tools/remix/__init__.py", "tools/remix/schema.py"})
        self.assertEqual(reach.resolve_import("remix.schema", ["Module"], ex), {"tools/remix/schema.py"})
        self.assertEqual(reach.resolve_import("send_probe", [], ex), {"tools/harness/send_probe.py"})
        self.assertEqual(reach.resolve_import("hw", ["ot_bank"], ex), {"tools/hw/ot_bank.py"})
        self.assertEqual(reach.resolve_import("json", [], ex), set())

    def test_makefile_targets_and_changes(self):
        t, v, d = reach.makefile_targets(MAKE_BASE)
        self.assertIn("verify-shared", t)
        self.assertEqual(v["BUILD"], "BUILD ?= 79")
        self.assertIn("need-remix", d)
        self.assertEqual(reach.makefile_changes(MAKE_BASE, MAKE_BASE), ([], []))
        self.assertEqual(reach.makefile_changes(MAKE_BASE, MAKE_BASE + "x: y\n\tz\n"), (["x"], []))
        self.assertEqual(reach.recipe_scripts(MAKE_BASE, "verify-remix"), {"tools/verify/verify_menu.py", "tools/verify/verify_set.py"})


if __name__ == "__main__":
    unittest.main()


class QuickTests(unittest.TestCase):
    """The quick tier: fewer remixes, no identity, no accept."""

    def quick(self):
        c = ctx()
        c.quick = True
        c.test_remixes = {"miniverb"}
        c.floor = [max(c.floor, key=lambda r: (c._modules_of().get(r, 0), r))]
        return c

    def test_a_module_checks_its_user_facing_carriers(self):
        c = self.quick()
        self.assertEqual(c.carriers(["bamsep26", "usb"]), ["bamsep26", "usb"])
        self.assertEqual(c.carriers(["miniverb"]), ["miniverb"])

    def test_only_test_carriers_check_the_smallest(self):
        c = self.quick()
        c.test_remixes = {"bamsep26", "usb", "miniverb"}
        self.assertEqual(len(c.carriers(["bamsep26", "usb"])), 1)

    def test_excluded_test_remixes_still_have_sizes(self):
        c = self.quick()
        c.test_remixes = {"large", "small"}
        c.test_carriers = {"A": ["large", "small"], "B": ["large"]}
        self.assertEqual(c.carriers(["large", "small"]), ["small"])

    def test_the_floor_is_one_remix_and_a_build_change_skips_identity(self):
        c = self.quick()
        self.assertEqual(len(c.floor), 1)
        kinds = [k for k, _ in c.build_change()]
        self.assertIn("refhash", kinds)
        self.assertNotIn("identity", kinds)

    def test_full_is_unchanged(self):
        c = ctx()
        self.assertEqual(c.carriers(["bamsep26", "usb"]), ["bamsep26", "usb"])
        self.assertIn("identity", [k for k, _ in c.build_change()])

    def test_a_makefile_check_target_skips_identity_when_quick(self):
        head = MAKE_BASE.replace("\tpython3 tools/verify/verify_menu.py", "\tpython3 tools/verify/verify_menu.py --x")
        c = ctx(make_head=head)
        c.quick = True
        kinds = [k for _, g, _ in reach.classify(["Makefile"], c) for k, _ in g]
        self.assertNotIn("identity", kinds)
        c.quick = False
        self.assertIn("identity", [k for _, g, _ in reach.classify(["Makefile"], c) for k, _ in g])


class TestRemixTests(unittest.TestCase):
    """remixes/test/ is left out unless TESTS=1."""

    def ctx_without_tests(self):
        c = ctx()
        c.include_tests = False
        c.test_remixes = {"miniverb"}
        c.test_carriers = {"MINIVERB": ["miniverb"]}
        c.remixes_of = {k: [r for r in v if r != "miniverb"] for k, v in c.remixes_of.items()}
        c.remixes = [r for r in c.remixes if r != "miniverb"]
        return c

    def test_a_module_only_in_test_remixes_runs_its_own_gates_there(self):
        # #953: a green run must not read as a checked module when only the selftest ran
        rows = reach.classify(["modules/miniverb/engine.asm"], self.ctx_without_tests())
        self.assertEqual([cmd for _, g, _ in rows for _, cmd in g],
                         ['make check-shared REMIXES="miniverb" MODULES="MINIVERB"',
                          'make check-remix REMIX=miniverb MODULES="MINIVERB"'])
        self.assertIn("carried only by test remixes", rows[0][2])

    def test_a_test_remix_edit_is_not_checked(self):
        rows = reach.classify(["remixes/test/miniverb/remix.py"], self.ctx_without_tests())
        kinds = [k for _, g, _ in rows for k, _ in g]
        self.assertNotIn("check", kinds)
        self.assertNotIn("accept", kinds)

    def test_identity_names_only_the_remixes_in_play(self):
        c = self.ctx_without_tests()
        self.assertIn("--remixes bamsep26 usb", c.identity()[1])
        self.assertNotIn("--remixes", ctx().identity()[1])


# Gates that SKIP without a project and are left unflagged (Gate.project) because running them as a unit is red: flagging one
# runs it in CI and fails CI on a fault that was already there. Take it off when fixed and set project=True.
KNOWN_RED = {
}


class PlanJsonTests(unittest.TestCase):
    def test_one_entry_per_command_in_plan_order(self):
        rows = reach.classify(["remixes/miniverb/remix.py"], ctx())
        items = reach.plan(rows)
        d = reach.plan_json("origin/main", "abc", True, 2, reach.remixes_reached(rows), items)
        self.assertEqual([g["command"] for g in d["gates"]], [c for _, c, _ in items])
        self.assertEqual(d["remixes"], ["miniverb"])
        self.assertEqual((d["tier"], d["jobs"], d["merge_base"]), ("quick", 2, "abc"))
        self.assertEqual(json.loads(json.dumps(d)), d)

    def test_a_full_plan_says_so_and_nothing_to_run_is_an_empty_list(self):
        d = reach.plan_json("origin/main", None, False, 1, [], [])
        self.assertEqual((d["tier"], d["gates"]), ("full", []))

    def test_main_prints_only_the_json_on_stdout(self):
        import contextlib
        import io
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = reach.main(["--json", "--paths", "docs/README.md"])
        self.assertEqual(rc, 0)
        d = json.loads(out.getvalue())
        self.assertEqual(d["tier"], "quick")
        self.assertIn("docs/README.md", err.getvalue())

    def items(self):
        return [("verify_docs", "python3 tools/verify/verify_docs.py", ["a"]),
                ("test-acceptance", "make test-acceptance", ["b"]),
                ("ci", "make ci", ["g"]),
                ("ci-dsp", "make ci-dsp", ["h"]),
                ("ci-emu", "make ci-emu", ["i"]),
                ("selftest", "python3 tools/remix/selftest.py", ["f"]),
                ("refhash", "scripts/refhash.sh check", ["c"]),
                ("check-shared", 'make check-shared REMIXES="x y"', ["d"]),
                ("check-remix", 'python3 tools/verify/check_shards.py --jobs 3 --modules "K1,K2" x y', ["e"])]

    def test_entries_group_the_quick_commands_and_split_the_shards_per_remix(self):
        got = {e["name"]: [c for _, c, _ in e["items"]] for e in reach.entries(self.items(), 3)}
        # x and y are no remix of the registry: each stays one unit, and the shared half one `check-shared`
        self.assertEqual(list(got), ["refhash", "check-shared", "check-remix x", "check-remix y", "selftest"])
        self.assertEqual(got["selftest"], ["python3 tools/remix/selftest.py"])
        commands = [c for cs in got.values() for c in cs]
        for dedicated in ("verify_docs.py", "make test-acceptance", "make ci", "make ci-dsp", "make ci-emu"):
            self.assertFalse([c for c in commands if dedicated in c], dedicated)
        self.assertEqual(got["check-shared"], ['make check-shared REMIXES="x y"'])
        self.assertEqual(got["check-remix y"],
                         ['python3 tools/verify/check_shards.py --jobs 3 --modules "K1,K2" y'])

    def units(self, remix, modules=""):
        flag = f'--modules "{modules}" ' if modules else ""
        items = [("check-remix", f"python3 tools/verify/check_shards.py --jobs 3 {flag}{remix}", ["e"])]
        return {e["name"]: e for e in reach.entries(items, 3)}

    def test_a_remix_is_one_unit_per_gate_job_and_every_job_is_in_exactly_one(self):
        import check_shards
        for r in ("octabam", "octabam-verbs", "octabam-bus"):
            got = self.units(r)
            ran = [j for e in got.values() for j in e["jobs"]]
            self.assertEqual(sorted(ran), sorted(check_shards.job_names(r)))
            self.assertEqual(len(ran), len(set(ran)))
            for name, e in got.items():
                self.assertEqual(name, f"check-remix {r} ({e['jobs'][0]})")
                self.assertEqual(e["items"][0][1],
                                 f"python3 tools/verify/check_shards.py --jobs 3 --only-jobs {e['jobs'][0]} {r}")
                self.assertEqual(reach.shards_line(e["items"][0][1])[0], [r])

    def test_the_slow_gates_are_units_of_their_own_on_the_three_octabam_remixes(self):
        """Run 43734790095: `scales` alone was each unit's wall time (62, 75, 46 min); `image:chords` was next."""
        import check_shards
        for r in ("octabam", "octabam-verbs", "octabam-bus"):
            got = self.units(r)
            for job in ("scales:mki", "scales:mkii", "image:chords"):
                self.assertIn(f"check-remix {r} ({job})", got)
            jobs = {j[0]: j[1] for j in check_shards.remix_jobs(r, reach.ROOT)}
            self.assertNotIn("scales", jobs)        # the sections replace the whole gate's job
            for section in ("mki", "mkii"):
                self.assertEqual(jobs[f"scales:{section}"][0][-2:], ["--section", section])

    def test_only_the_jobs_that_read_a_project_get_one(self):
        """sambanks/octabam#1051: `check-remix slow-lfo` ran verify_slow_lfo with no OT_PROJECT, it SKIPped, the unit was green."""
        got = self.units("slow-lfo", "SLOW LFO")
        self.assertTrue(got["check-remix slow-lfo (image:slow-lfo)"]["project"])
        self.assertEqual([n for n, e in got.items() if e["project"]], ["check-remix slow-lfo (image:slow-lfo)"])
        self.assertTrue(self.units("slow-lfo")["check-remix slow-lfo (image:slow-lfo)"]["project"])   # unscoped too
        self.assertNotIn("check-remix slow-lfo (image:slow-lfo)", self.units("slow-lfo", "KITS"))     # not reached
        self.assertEqual({e["project"] for n, e in self.units("octabam").items() if "(set)" in n}, {True})
        self.assertEqual({e["project"] for n, e in self.units("octabam-bus").items() if "(set)" in n}, {False})

    def test_a_matrix_over_the_limit_shares_runners_and_still_covers_every_job_once(self):
        import check_shards
        items = [("check-remix", "python3 tools/verify/check_shards.py --jobs 3 octabam", ["e"])]
        whole = reach.entries(items, 3)
        got = reach.entries(items, 3, limit=len(whole) // 2)
        self.assertLessEqual(len(got), len(whole) // 2)
        ran = [j for e in got for j in e["jobs"]]
        self.assertEqual(sorted(ran), sorted(check_shards.job_names("octabam")))
        for e in got:
            self.assertEqual(len({e["project"]}), 1)
            self.assertTrue(e["name"].startswith("check-remix octabam ("))

    def test_a_job_left_out_of_one_remixs_project_unit_is_left_out_there_only(self):
        """reach.PROJECT_GATE_SKIP leaves a job out of one remix's project units; plocks-p2 and mode-defaults on
        octabam-verbs (#1127) were its entries until fixed, and run there now."""
        verbs = {n for _, n in reach.project_gate_jobs("octabam-verbs")}
        for job in ("plocks-p2", "mode-defaults", "verb-parts"):
            self.assertIn(job, verbs)
        saved = dict(reach.PROJECT_GATE_SKIP)
        try:
            reach.PROJECT_GATE_SKIP["octabam-verbs"] = {"plocks-p2": "#test"}
            self.assertNotIn("plocks-p2", {n for _, n in reach.project_gate_jobs("octabam-verbs")})
            self.assertIn("plocks-p2", {n for _, n in reach.project_gate_jobs("octabam-bus")})
        finally:
            reach.PROJECT_GATE_SKIP.clear(); reach.PROJECT_GATE_SKIP.update(saved)

    def test_a_split_project_gate_is_a_project_unit_per_section(self):
        """reach.SPLIT_GATE_SECTIONS on a project gate, isolated (dlload) or image-stage (load-meter): one unit per
        section, each with the project, and none under the whole gate's name."""
        units = dict(reach.remix_units("octabam", None))
        for gate, script in (("dlload", "tools/verify/verify_dlload.py"),
                             ("image:load-meter", "tools/verify/verify_load_meter.py")):
            self.assertNotIn(gate, units)
            for section in reach.SPLIT_GATE_SECTIONS[script]:
                self.assertIs(units.get(f"{gate}:{section}"), True, f"{gate}:{section}")

    def test_a_remix_without_such_a_gate_stays_one_unit(self):
        items = [("check-remix", "python3 tools/verify/check_shards.py --jobs 3 not-a-remix", ["e"])]
        self.assertEqual([e["name"] for e in reach.entries(items, 3)], ["check-remix not-a-remix"])

    def test_every_module_gate_that_skips_without_a_project_is_flagged_or_has_its_own_unit(self):
        """A gate that prints `[SKIP] ... no project` and exits 0 is green in a unit that gives it none; `Gate.project`
        is what gives a unit a project, so the flag may not be forgotten when a gate is added."""
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
        from remix import registry
        root = pathlib.Path(__file__).resolve().parents[3]
        # reach.SPLIT_EXTRA_UNITS: verify_brain's five units, one per section, and verify_scenes' own
        own_units = {c for units in reach.SPLIT_EXTRA_UNITS.values() for _, cmd in units.values() for c in cmd.split()}
        # Red with a generated project before this unit existed (15 Nov 2026), so flagging them would turn CI red on a
        # fault that was already there: unflag until fixed, then set project=True
        known_red = KNOWN_RED
        missing = []
        for m in registry.modules().values():
            for g in getattr(m, "gates", ()):
                text = (root / g.script).read_text(errors="replace") if (root / g.script).exists() else ""
                if not re.search(r"\[SKIP\][^\n]*no project", text) or g.project or g.script in own_units or g.script in known_red:
                    continue
                missing.append(f"{m.key}: {g.script}")
        self.assertEqual(missing, [], "a gate that SKIPs without a project needs Gate(project=True)")

    def test_the_known_red_gates_are_still_unflagged_and_still_skip(self):
        """A gate on the known-red list that gets flagged runs in CI and fails it: take it off the list in the same change."""
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
        from remix import registry
        flagged = {g.script for m in registry.modules().values() for g in getattr(m, "gates", ()) if g.project}
        self.assertFalse(flagged & set(KNOWN_RED))

    def shared(self, remixes, modules=""):
        flag = f' MODULES="{modules}"' if modules else ""
        items = [("check-shared", f'make check-shared REMIXES="{remixes}"{flag}', ["e"])]
        return {e["name"]: e for e in reach.entries(items, 3)}

    def test_every_shared_module_gate_is_a_unit_and_the_rest_of_the_shared_half_is_one(self):
        got = self.shared("octabam bbd rnd-name")
        base = 'make check-shared REMIXES="octabam bbd rnd-name"'
        self.assertEqual(got["check-shared"]["items"][0][1], base + " SHARED_PART=rest")
        self.assertNotIn("check-shared (module gates)", got)
        copy = got["check-shared (copy-project)"]
        self.assertEqual(copy["items"][0][1], base + " SHARED_PART=modules MODULE_GATES_ONLY=tools/verify/verify_copy_project.py")
        self.assertEqual((copy["remix"], copy["project"]), ("octabam", True))       # a once gate: the carrier
        rnd = got["check-shared (rnd-name)"]
        self.assertEqual((rnd["remix"], rnd["project"]), ("octabam", True))         # octabam over a smaller remix
        rnd = self.shared("bbd rnd-name")["check-shared (rnd-name)"]
        self.assertEqual((rnd["remix"], rnd["project"]), ("rnd-name", True))        # not named: the smallest carrier
        self.assertFalse(got["check-shared (test-morph)"]["project"])
        self.assertIn("check-shared (scenes)", got)       # runs here without a project, as before; its project run is a check-remix unit
        self.assertIn("check-shared (trackpatterns/verify)", got)        # two modules' `verify.py`
        self.assertIn("check-shared (chords/verify)", got)
        self.assertEqual(len(got), len({n for n in got}))
        self.assertNotIn("check-shared (copy-project)", self.shared("octabam", "BRAIN"))   # COPY PROJECT not reached
        self.assertIn("check-shared (test-morph)", self.shared("octabam", "KITS,MORPH"))
        self.assertNotIn("check-shared (test-morph)", self.shared("octabam", "KITS"))
        self.assertEqual(list(self.shared("x y")), ["check-shared"])      # a fixture's remixes: the shared half whole

    def test_the_brain_units_exist_only_when_brain_is_reached(self):
        got = self.units("octabam", "BRAIN,KITS")
        for job in ("brain", "brain-stores", "brain-templates", "brain-panes", "brain-screens"):
            self.assertTrue(got[f"check-remix octabam ({job})"]["project"], job)
        self.assertEqual(got["check-remix octabam (brain)"]["items"][0][1],
                         'python3 tools/verify/check_shards.py --jobs 3 --modules "BRAIN,KITS" --only-jobs brain octabam')
        self.assertIn("check-remix octabam (brain)", self.units("octabam"))          # an unscoped run reaches BRAIN too
        self.assertNotIn("check-remix octabam (brain)", self.units("octabam", "KITS"))

    def test_recipe_scripts_follow_an_implementation_cut_into_halves(self):
        mk = ("verify-shared: ## x\n\t$(MAKE) -j1 verify-shared-impl\n\n"
              "verify-shared-impl: verify-shared-rest-impl $(if $(Y),,verify-shared-modules-impl)\n\n"
              "verify-shared-rest-impl:\n\tpython3 tools/a.py\n\n"
              "verify-shared-modules-impl:\n\tpython3 tools/b.py\n")
        self.assertEqual(reach.recipe_scripts(mk, "verify-shared"), {"tools/a.py", "tools/b.py"})

    def test_entries_name_a_lone_check_and_make_repeated_names_unique(self):
        items = [("check", "make check REMIX=x", []), ("check", "make check REMIX=x", []),
                 ("accept", 'make accept REMIXES="x y"', [])]
        self.assertEqual([e["name"] for e in reach.entries(items, 1)], ["check x", "check x #2", "accept"])

    def test_the_json_matrix_lists_each_units_commands(self):
        d = reach.plan_json("origin/main", None, True, 3, ["x", "y"], self.items())
        self.assertEqual([e["name"] for e in d["matrix"]][-1], "selftest")
        self.assertEqual(len(d["gates"]), 9)

    def test_the_matrix_starts_the_longest_recorded_units_first(self):
        """reach.longest_first: unrecorded units first (they may be the slow ones), then by recorded seconds, a
        chunked unit as the sum of its jobs; ties and the unrecorded keep plan order. No record leaves the order."""
        units = [{"name": "a", "remix": "x", "jobs": ["a"]},
                 {"name": "b", "remix": "x", "jobs": ["b", "c"]},
                 {"name": "s", "remix": "x", "shared": {"script": "tools/verify/verify_s.py"}},
                 {"name": "new", "remix": "x", "jobs": ["new"]},
                 {"name": "selftest", "remix": None}]
        times = {("x", "a"): 300.0, ("x", "b"): 200.0, ("x", "c"): 250.0, ("", "tools/verify/verify_s.py"): 900.0}
        self.assertEqual([u["name"] for u in reach.longest_first(units, times)], ["new", "selftest", "s", "b", "a"])
        self.assertEqual([u["name"] for u in reach.longest_first(units, {})], ["a", "b", "s", "new", "selftest"])

    def _remix_unit(self, job, project=False):
        cmd = f'python3 tools/verify/check_shards.py --jobs 3 --modules "M" --only-jobs {job} x'
        return {"name": f"check-remix x ({job})", "items": [("check-remix", cmd, [f"p/{job}"])], "remix": "x",
                "modules": ["M"], "jobs": [job], "project": project}

    def test_small_units_are_packed_by_recorded_time_and_project_flag(self):
        """reach.pack_small: units under PACK_SMALL_S share a unit, by first fit under PACK_TARGET_S; a unit with a
        project never shares one with a unit without; an unrecorded or slow unit stays alone; a pack runs every job of
        its members in one check_shards line and names them in `pack`."""
        units = [self._remix_unit(j) for j in ("a", "b", "c", "slow", "new")] + [self._remix_unit("p", project=True),
                                                                               self._remix_unit("q", project=True)]
        times = {("x", "a"): 100.0, ("x", "b"): 60.0, ("x", "c"): 30.0, ("x", "slow"): 900.0, ("x", "p"): 50.0,
                 ("x", "q"): 50.0}
        out = reach.pack_small(units, times)
        self.assertEqual([u["name"] for u in out], ["check-remix x (pack: a +2)", "check-remix x (slow)",
                                                    "check-remix x (new)", "check-remix x (pack: p +1)"])
        self.assertEqual(out[0]["items"][0][1], 'python3 tools/verify/check_shards.py --jobs 3 --modules "M" --only-jobs a,b,c x')
        self.assertEqual(out[0]["pack"], ["check-remix x (a)", "check-remix x (b)", "check-remix x (c)"])
        self.assertEqual(out[0]["items"][0][2], ["p/a", "p/b", "p/c"])
        self.assertTrue(out[3]["project"])
        self.assertEqual(reach.unit_seconds(out[0], times), 190.0)

    def test_units_are_packed_by_time_up_to_the_longest_and_past_it_only_for_the_limit(self):
        """reach.fit_runners: the two shortest units that can share a runner are merged while the pair stays within
        the plan's longest unit, so the long jobs keep a runner each (entries() paired a remix's jobs in list order:
        15 + 14 minutes on one runner); past that, only to get under the limit. A pack from pack_small is merged by
        its members; an unrecorded unit, and a unit with a project beside one without, never share; None when the
        limit cannot be met."""
        jobs = {"long1": 900.0, "long2": 840.0, "s1": 500.0, "s2": 480.0, "s3": 460.0, "s4": 450.0, "t1": 100.0, "t2": 90.0}
        units = [self._remix_unit(j) for j in jobs] + [self._remix_unit("new"), self._remix_unit("p", project=True)]
        times = {("x", j): s for j, s in jobs.items()} | {("x", "p"): 10.0}
        packed = reach.pack_small(units, times)                      # t1 + t2
        self.assertEqual(len(packed), 9)
        out = reach.fit_runners(packed, times)
        self.assertEqual([(u["name"], u["jobs"]) for u in out],
                         [("check-remix x (long1)", ["long1"]), ("check-remix x (long2)", ["long2"]),
                          ("check-remix x (s1)", ["s1"]), ("check-remix x (s2)", ["s2"]), ("check-remix x (s3)", ["s3"]),
                          ("check-remix x (pack: s4 +2)", ["s4", "t1", "t2"]), ("check-remix x (new)", ["new"]),
                          ("check-remix x (p)", ["p"])])
        self.assertEqual(max(reach.unit_seconds(u, times) or 0 for u in out), 900.0)    # s3 + s2 would be 940
        # a pack of packs is one pack of the one-job units, which a unit's own job rebuilds from `pack`
        merged = out[5]
        self.assertEqual(merged["pack"], ["check-remix x (s4)", "check-remix x (t1)", "check-remix x (t2)"])
        self.assertEqual(reach.merge_units([self._remix_unit(j) for j in merged["jobs"]])["name"], merged["name"])
        # past the longest only for the limit, shortest pairs first
        out = reach.fit_runners(packed, times, limit=5)
        self.assertEqual(len(out), 5)
        self.assertEqual(max(reach.unit_seconds(u, times) or 0 for u in out), 1740.0)
        self.assertEqual(len(reach.fit_runners(packed, times, limit=3)), 3)    # every recorded job on one runner
        self.assertIsNone(reach.fit_runners(packed, times, limit=2))           # `new` and `p` cannot join it

    def test_a_pack_is_made_again_from_its_member_names(self):
        """A unit's own job plans without the store: `--only NAME --pack MEMBERS` rebuilds the same unit."""
        units = [self._remix_unit(j) for j in ("a", "b")]
        packed = reach.pack_small(units, {("x", "a"): 10.0, ("x", "b"): 10.0})[0]
        self.assertEqual(reach.merge_units(units), packed)
        shared = [{"name": f"check-shared ({n})", "remix": "x", "project": False, "shared": {"script": f"tools/verify/{n}.py"},
                   "items": [("check-shared", f'make check-shared REMIXES="x" SHARED_PART=modules MODULE_GATES_ONLY=tools/verify/{n}.py', [])]}
                  for n in ("s", "t")]
        m = reach.merge_units(shared)
        self.assertEqual(m["name"], "check-shared (pack: s +1)")
        self.assertTrue(m["items"][0][1].endswith("MODULE_GATES_ONLY=tools/verify/s.py,tools/verify/t.py"))
        with self.assertRaises(ValueError):
            reach.merge_units([units[0], shared[0]])

    def test_stale_times_drops_the_record_of_a_gate_the_change_edits(self):
        """reach.stale_times: a gate whose own script is among the changed paths loses its record, so pack_small
        leaves it alone and longest_first starts it first; other gates, and module_gates.py, keep theirs."""
        cmd = "python3 tools/verify/check_shards.py --jobs 3 --only-jobs {} x"
        changed = ["modules/m/m.s", "tools/verify/verify_b.py", "tools/verify/verify_s.py"]
        units = [{"name": f"check-remix x ({j})", "items": [("check-remix", cmd.format(j), changed)], "remix": "x",
                  "project": False, "jobs": [j]} for j in ("a", "b", "c")]
        units += [{"name": f"check-shared ({n})", "remix": "x", "project": False, "shared": {"script": f"tools/verify/{n}.py"},
                   "items": [("check-shared", f'make check-shared REMIXES="x" SHARED_PART=modules MODULE_GATES_ONLY=tools/verify/{n}.py', changed)]}
                  for n in ("verify_s", "verify_t")]
        scripts = {"a": {"tools/verify/verify_a.py"}, "b": {"tools/verify/verify_b.py"}, "c": {"tools/verify/verify_c.py"}}
        times = {("x", "a"): 10.0, ("x", "b"): 10.0, ("x", "c"): 10.0,
                 ("", "tools/verify/verify_s.py"): 5.0, ("", "tools/verify/verify_t.py"): 5.0}
        out = reach.stale_times(units, times, scripts_of=lambda remix: scripts)
        self.assertEqual(out, {("x", "a"): 10.0, ("x", "c"): 10.0, ("", "tools/verify/verify_t.py"): 5.0})
        packed = reach.pack_small(units[:3], out)
        self.assertEqual([u["name"] for u in packed], ["check-remix x (pack: a +1)", "check-remix x (b)"])
        self.assertEqual(reach.longest_first(packed, out)[0]["name"], "check-remix x (b)")
        self.assertEqual(times[("x", "b")], 10.0)          # the caller's dict is left as it was
        # a change to module_gates.py alone, or no change, keeps every record
        mg = [dict(u, items=[(k, c, ["tools/verify/module_gates.py"])]) for u in units[:3] for k, c, _ in u["items"]]
        self.assertEqual(reach.stale_times(mg, times, scripts_of=lambda remix: scripts), times)
        self.assertEqual(reach.stale_times(units, {}, scripts_of=lambda remix: scripts), {})

    def test_job_scripts_names_each_gate_jobs_own_script(self):
        scripts = reach._job_scripts("octabam")
        if not scripts:
            self.skipTest("no module manifests in this tree (submodules not fetched)")
        self.assertIn("tools/verify/verify_dirty_state.py", scripts["dirty-state"])
        self.assertTrue(all("tools/verify/module_gates.py" not in s for s in scripts.values()))

    def test_recorded_seconds_reads_the_median_pass_of_each_job(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d, mock.patch.object(reach, "ROOT", pathlib.Path(d)), \
                mock.patch("gate_cache.store_dir", return_value=pathlib.Path(d)):
            for i, (remix, job, secs) in enumerate((("x", "a", 10), ("x", "a", 30), ("x", "a", 20), (None, "t.py", 5))):
                (pathlib.Path(d) / f"{i}.json").write_text(json.dumps({"remix": remix, "job": job, "seconds": secs}))
            (pathlib.Path(d) / "bad.json").write_text("{")
            self.assertEqual(reach.recorded_seconds(pathlib.Path(d)), {("x", "a"): 20.0, ("", "t.py"): 5.0})

    def test_only_keeps_one_unit_and_refuses_an_unknown_one(self):
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            rc = reach.main(["--paths", "scripts/refhash.sh", "--only", "refhash"])
        self.assertEqual(rc, 0)
        self.assertIn("refhash.sh check", out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), \
                self.assertRaises(SystemExit) as e:
            reach.main(["--paths", "scripts/refhash.sh", "--only", "nope"])
        self.assertIn("no such unit", str(e.exception))

    def test_json_refuses_run(self):
        import contextlib
        import io
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            reach.main(["--json", "--run"])


class VendorWriterTests(unittest.TestCase):
    """`reach --run` in a worktree must not run a step that writes the shared vendor/."""

    def test_a_shared_vendor_runs_the_tree_build_for_ci_emu_and_leaves_ci_dsp_and_ci_to_ci(self):
        cmd, note = reach.vendor_safe("ci-emu", "make ci-emu", True)
        self.assertEqual(cmd, "make ci-emu-tree")
        self.assertIn("scripts/vendor.sh", note)
        for kind in ("ci-dsp", "ci"):
            cmd, note = reach.vendor_safe(kind, f"make {kind}", True)
            self.assertIsNone(cmd)
            self.assertIn("left to CI", note)

    def test_an_own_vendor_or_another_step_is_unchanged(self):
        self.assertEqual(reach.vendor_safe("ci-dsp", "make ci-dsp", False), ("make ci-dsp", None))
        self.assertEqual(reach.vendor_safe("check-shared", 'make check-shared REMIXES="a"', True),
                         ('make check-shared REMIXES="a"', None))

    def test_a_symlinked_vendor_is_shared(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / "real").mkdir()
            os.symlink(d / "real", d / "vendor")
            self.assertTrue(reach.shared_vendor(d))
            (d / "own").mkdir()
            (d / "own" / "vendor").mkdir()
            self.assertFalse(reach.shared_vendor(d / "own"))


class VerifierAloneTests(unittest.TestCase):
    """An edit to a verifier (or a helper only verifiers use) runs that verifier's own gate jobs on the remixes that
    install it, not their whole per-remix halves or the rest of the shared half (19 Dec 2026)."""

    G = " SHARED_PART=modules MODULE_GATES_ONLY="

    def ctx(self):
        c = ctx()
        c.deps = dict(c.deps)
        c.deps["tools/verify/verify_burn.py"] = {"tools/harness/rig_render.py", "tools/verify/burn_fixture.py"}
        c.deps["tools/verify/burn_fixture.py"] = set()
        c.deps["tools/verify/verify_menu.py"] = {"tools/remix/schema.py", "tools/verify/menu_fixture.py"}
        c.deps["tools/verify/verify_character.py"] = {"tools/harness/send_probe.py", "tools/verify/menu_fixture.py"}
        c.deps["tools/verify/menu_fixture.py"] = set()
        c._dependents = None
        return c

    def test_a_helper_only_verifiers_use_runs_their_jobs_alone(self):
        self.assertEqual(commands(["tools/verify/burn_fixture.py"], c=self.ctx()),
                         ['make check-remix REMIX=bamsep26 GATES="tools/verify/verify_burn.py"',
                          'make check-remix REMIX=usb GATES="tools/verify/verify_burn.py"'])

    def test_shared_infrastructure_keeps_the_whole_scope(self):
        c = self.ctx()
        # a helper a recipe script uses: the floor's halves, and the verifier's owners' halves with them
        cmds = commands(["tools/verify/menu_fixture.py"], c=c)
        self.assertIn("make check-remix REMIX=bamsep26", cmds)
        self.assertFalse([x for x in cmds if "GATES" in x], cmds)
        # outside tools/verify/ (a harness, the port's python, a project generator): the owners' halves, as before
        cmds = commands(["tools/harness/rig_render.py"], c=c)
        self.assertIn('make check-remix REMIX=usb MODULES="SEND"', cmds)
        self.assertFalse([x for x in cmds if "GATES" in x], cmds)
        # what plans and runs the jobs is never a verifier
        for runner in reach.RUNNER + reach.CLASSIFIER + reach.ACCEPTANCE:
            c.deps[runner] = {"tools/verify/burn_fixture.py"}
            c._dependents = None
            self.assertFalse([x for x in commands(["tools/verify/burn_fixture.py"], c=c) if "GATES" in x], runner)
            del c.deps[runner]

    def test_a_dependent_the_tools_graph_cannot_see_keeps_the_scope_unless_it_is_a_gate(self):
        c = self.ctx()
        alone = ['make check-remix REMIX=bamsep26 GATES="tools/verify/verify_burn.py"',
                 'make check-remix REMIX=usb GATES="tools/verify/verify_burn.py"']
        # a module's own gate that imports the helper: its gate alone joins the verifier's
        c.outside = {"modules/send/verify.py": "import burn_fixture\n",
                     "modules/send/manifest.py": "Gate('modules/send/verify.py')\n"}
        c.gate_owners = dict(c.gate_owners, **{"modules/send/verify.py": ["SEND"]})
        c._outside_deps = None
        self.assertEqual(commands(["tools/verify/burn_fixture.py"], c=c),
                         ['make check-remix REMIX=bamsep26 GATES="modules/send/verify.py,tools/verify/verify_burn.py"',
                          'make check-remix REMIX=usb GATES="modules/send/verify.py,tools/verify/verify_burn.py"'])
        # a helper of the module's (named by its gate) that imports it: the owners' halves, as before
        c.outside = {"modules/send/common.py": "from burn_fixture import x\n",
                     "modules/send/verify.py": "import common\n"}
        c._outside_deps = None
        cmds = commands(["tools/verify/burn_fixture.py"], c=c)
        self.assertEqual(cmds, ['make check-remix REMIX=bamsep26 MODULES="SEND"', 'make check-remix REMIX=usb MODULES="SEND"'])
        # a probe nothing runs (a module's probes/ that only other probes name): run by hand, not a dependent
        c.outside = {"modules/send/probes/probe_a.py": "import burn_fixture\n",
                     "modules/send/probes/probe_b.py": "# see probe_a.py\n"}
        c._outside_deps = None
        self.assertEqual(commands(["tools/verify/burn_fixture.py"], c=c), alone)
        # a dependent in the tools/ graph that is no gate and not under tools/verify/ (a project generator)
        c.outside = {}
        c._outside_deps = None
        c.deps["tools/hw/ot_fresh.py"] = {"tools/verify/burn_fixture.py"}
        c._dependents = None
        self.assertFalse([x for x in commands(["tools/verify/burn_fixture.py"], c=c) if "GATES" in x])

    def test_a_module_change_and_a_verifier_on_one_remix_merge_and_a_whole_line_wins(self):
        rows = [("modules/send/a.asm", [reach.cmd_check_remix("bamsep26", ["SEND"])], ""),
                ("tools/verify/verify_burn.py", [reach.cmd_check_remix("bamsep26", gates=["tools/verify/verify_burn.py"])], "")]
        self.assertEqual([c for _, c, _ in reach.plan(rows)],
                         ['make check-remix REMIX=bamsep26 MODULES="SEND" GATES="tools/verify/verify_burn.py"'])
        rows.append(("tools/x.py", [reach.cmd_check_remix("bamsep26")], ""))
        self.assertEqual([c for _, c, _ in reach.plan(rows)], ["make check-remix REMIX=bamsep26"])

    def test_gates_go_through_the_shards_and_back(self):
        gated = ("check-remix", 'make check-remix REMIX=usb GATES="tools/verify/verify_burn.py"', ["p"])
        items = reach.sharded([gated], 3)
        self.assertEqual(items[0][1], 'python3 tools/verify/check_shards.py --jobs 3 --gates "tools/verify/verify_burn.py" usb')
        self.assertEqual(reach.shards_line(items[0][1]), (["usb"], None))
        self.assertEqual(reach.shards_gates(items[0][1]), ["tools/verify/verify_burn.py"])
        self.assertEqual([c for _, c, _ in reach.unsharded(items)], [gated[1]])
        # beside a module change on another remix: a line each, with its own switch
        items = reach.sharded([gated, ("check-remix", 'make check-remix REMIX=bamsep26 MODULES="SEND"', ["q"])], 3)
        self.assertEqual([c for _, c, _ in items],
                         ['python3 tools/verify/check_shards.py --jobs 3 --gates "tools/verify/verify_burn.py" usb',
                          'python3 tools/verify/check_shards.py --jobs 3 --modules "SEND" bamsep26'])
        # one shard (FULL): `make check-remix` cannot run a gate alone, so the gated lines still go through check_shards
        one = reach.gated_sharded([("check-shared", 'make check-shared REMIXES="usb"', ["s"]), gated,
                                   ("check-remix", 'make check-remix REMIX=bamsep26 GATES="tools/verify/verify_x.py"', ["q"])])
        self.assertEqual([c for _, c, _ in one], [
            'make check-shared REMIXES="usb"',
            'python3 tools/verify/check_shards.py --jobs 1 --gates "tools/verify/verify_burn.py,tools/verify/verify_x.py" usb bamsep26'])

    def test_a_gated_shared_line_is_its_gate_alone_and_a_whole_one_takes_it_in(self):
        c = self.ctx()
        cmds = commands(["tools/verify/verify_character.py"], c=c)
        self.assertEqual(cmds, ['make check-shared REMIXES="bamsep26 usb" MODULES="CHARACTER"' + self.G
                                + "tools/verify/verify_character.py"])
        self.assertEqual(reach.shared_gates(cmds[0]), ["tools/verify/verify_character.py"])
        self.assertEqual(reach.shared_modules(cmds[0]), ["CHARACTER"])
        # a module change of the same remixes runs every CHARACTER shared gate: the gated line goes
        cmds = commands(["tools/verify/verify_character.py", "modules/character/a.asm"], c=c)
        self.assertEqual([x for x in cmds if x.startswith("make check-shared")],
                         ['make check-shared REMIXES="bamsep26 usb" MODULES="CHARACTER"'])
        # two gated lines are one; the selftest is not folded into a line that does not run it
        rows = [("a", [reach.cmd_check_shared(["usb"], ["SEND"], ["tools/verify/a.py"])], ""),
                ("b", [reach.cmd_check_shared(["bamsep26"], ["CHARACTER"], ["tools/verify/b.py"])], ""),
                ("tools/remix/selftest.py", [reach.CMD["selftest"]], "")]
        self.assertEqual([x for _, x, _ in reach.plan(rows)],
                         ["python3 tools/remix/selftest.py",
                          'make check-shared REMIXES="bamsep26 usb" MODULES="CHARACTER,SEND"' + self.G
                          + "tools/verify/a.py,tools/verify/b.py"])

    def test_ci_units_of_a_verifier_edit_are_its_own_jobs(self):
        """verify_chords.py alone planned 73 units on octabam (its floor and every gate PAGES reaches); image:chords
        is the one job that runs it. verify_scenes.py is a once gate with a project unit of its own."""
        plan = lambda paths: reach.entries(reach.sharded(reach.plan(reach.classify(paths, reach.Context.from_registry(
            quick=True)), keys_of=None), 3), 3)
        got = plan(["tools/verify/verify_chords.py"])
        if not got or got[0]["name"] == "check-remix octabam":
            self.skipTest("no module manifests in this tree (submodules not fetched)")
        self.assertEqual([u["name"] for u in got], ["check-remix octabam (image:chords)"])
        got = {u["name"]: u for u in plan(["tools/verify/verify_scenes.py"])}
        self.assertIn("check-remix octabam (scenes)", got)
        self.assertTrue(got["check-remix octabam (scenes)"]["project"])
        self.assertNotIn("check-shared", got)            # not the rest of the shared half
        self.assertNotIn("check-remix octabam (cycles)", got)

    def test_every_gated_remix_runs_every_job_that_runs_the_verifier_and_no_other(self):
        """Coverage: for each verifier under tools/verify/ the quick plan routes alone, and each remix it plans, the
        gated jobs are exactly the remix's jobs whose commands run that script; none is empty. Test-only verifiers
        (#1482) are among them."""
        import check_shards
        c = reach.Context.from_registry(quick=True)
        pairs = set()
        for path in sorted(c.gate_owners):
            if path.startswith("tools/verify/"):
                for kind, command in reach.classify([path], c)[0][1]:
                    if kind == "check-remix" and reach.remix_gates(command):
                        pairs.add((reach.accept_remix(command), tuple(reach.remix_gates(command))))
        if not pairs:
            self.skipTest("no module manifests in this tree (submodules not fetched)")
        from remix import registry
        self.assertTrue([r for r, _ in pairs if registry.is_test(r)], "a verifier only test remixes install")
        full = {}
        for r, gates in sorted(pairs):
            if r not in full:
                with check_shards.scoped(None):
                    full[r] = {n: set(s) | check_shards.job_scripts(cmds)
                               for n, cmds, _e, s in check_shards.remix_jobs(r, reach.ROOT)}
            got = set(check_shards.job_names(r, None, list(gates)))
            want = {n for n, s in full[r].items() if set(gates) & s}
            self.assertTrue(got, (r, gates))
            self.assertEqual(got, want, (r, gates))

    def test_a_gated_jobs_cache_key_moves_with_the_verifier(self):
        """The job a gated unit runs is the job a whole plan runs (same argv, same scripts), so a pass recorded
        before the edit is not a hit after it."""
        import check_shards
        import gate_cache
        import subprocess
        import tempfile
        with check_shards.scoped(None, ["tools/verify/verify_chords.py"]):
            jobs = check_shards.remix_jobs("octabam", reach.ROOT)
        if not jobs:
            self.skipTest("no module manifests in this tree (submodules not fetched)")
        (name, cmds, env, scripts), = jobs
        scripts = set(scripts) | check_shards.job_scripts(cmds)
        self.assertIn("tools/verify/verify_chords.py", scripts)
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / "out").mkdir(); (d / "out/mainos_bus.bin").write_text("image")
            (d / "tools/verify").mkdir(parents=True)
            gate = d / "tools/verify/verify_chords.py"
            gate.write_text("one")
            subprocess.run(["git", "init", "-q"], cwd=d, check=True)
            subprocess.run(["git", "add", "-A", "-f"], cwd=d, check=True)
            argv = [a for c in cmds for a in c]
            with mock.patch.object(reach, "port_digest", return_value="p"):
                one = gate_cache.key(d, "octabam", name, argv, scripts, deps={}, env={})
                self.assertEqual(one, gate_cache.key(d, "octabam", name, argv, scripts, deps={}, env={}))
                gate.write_text("two")
                self.assertNotEqual(one, gate_cache.key(d, "octabam", name, argv, scripts, deps={}, env={}))
