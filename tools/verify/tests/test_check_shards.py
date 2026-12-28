"""check_shards --by-gate: the job list mirrors `make verify-remix`."""
import pathlib
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE.parents[2]))
import check_shards  # noqa: E402
from reach import recipe_scripts  # noqa: E402

ROOT = HERE.parents[3]


class ByGate(unittest.TestCase):
    def jobs(self, remix="octabam-bus"):
        return check_shards.remix_jobs(remix, ROOT / "out/shards/0")

    def test_every_recipe_script_has_a_job(self):
        jobs = self.jobs()
        check_shards.check_recipe(jobs)          # raises SystemExit on drift
        recipe = recipe_scripts((ROOT / "Makefile").read_text(), "verify-remix")
        named = set().union(*(scripts for _n, _c, _e, scripts in jobs)) | {"tools/verify/step.py", "tools/verify/card_retention.py"}
        self.assertTrue(recipe <= named, recipe - named)

    def test_remix_without_module_gates_passes_the_recipe_check(self):
        """A remix with no module gate (blackpyramids-303 on 4 Nov 2026) still
        has a job standing for module_gates.py."""
        jobs = self.jobs("blackpyramids-303")
        check_shards.check_recipe(jobs)
        self.assertIn("module-gates", [j[0] for j in jobs])

    def test_drift_is_refused(self):
        jobs = [j for j in self.jobs() if j[0] != "usb"]
        with self.assertRaises(SystemExit) as cm:
            check_shards.check_recipe(jobs)
        self.assertIn("verify_usb.py", str(cm.exception))

    def test_image_stage_stages_its_own_card(self):
        """TEMPO BUS boots the card verify_set stages: its job stages it
        (--stage-only) and runs apart from verify_set's own run."""
        (_n, cmds, _e, _s), = [j for j in self.jobs() if j[0] == "set"]
        self.assertEqual([c[1] for c in cmds], ["tools/verify/verify_set.py"])
        staged = [j for j in self.jobs() if j[0].startswith("image:") and j[1][0][1].endswith("verify_set.py")]
        self.assertTrue(staged, "an image-stage gate that boots the staged card stages it first")
        for _n, cmds, _e, _s in staged:
            self.assertIn("--stage-only", cmds[0])
            self.assertEqual(cmds[1][cmds[1].index("--stage") + 1], "image")
            self.assertIn("--only-script", cmds[1])

    def test_image_stage_gates_are_one_job_each(self):
        image = [j for j in self.jobs() if j[0].startswith("image:")]
        self.assertGreater(len(image), 1)
        for _n, cmds, _e, _s in image:
            scripts = [c[cmds[-1].index("--only-script") + 1] for c in cmds[-1:]]
            self.assertEqual(len(scripts), 1)
        self.assertNotIn("image", [j[0] for j in self.jobs()])

    def test_module_gates_are_one_job_each(self):
        names = [j[0] for j in self.jobs()]
        self.assertIn("scenes-p2", names)
        self.assertEqual(len(names), len(set(names)))

    def test_every_job_carries_the_remix(self):
        for _n, _c, env, _s in self.jobs():
            self.assertEqual(env["REMIX"], "octabam-bus")

    def test_without_a_venv_the_skip_jobs_still_stand_for_their_scripts(self):
        real = check_shards.ROOT
        try:
            check_shards.ROOT = pathlib.Path("/nonexistent-tree")   # no .venv there
            jobs = [j for j in check_shards.remix_jobs("octabam-bus", ROOT / "out/shards/0") if j[0] == "labels"]
        finally:
            check_shards.ROOT = real
        self.assertEqual(jobs[0][1][0][0], "echo")
        self.assertEqual(jobs[0][3], {"tools/verify/verify_labels.py"})


class FailureExcerpt(unittest.TestCase):
    def test_keeps_failure_lines_and_the_tail_once_each_in_order(self):
        log = "\n".join([f"ok {i}" for i in range(100)] + ["  [FAIL] verify_x: boom"]
                        + [f"ok {i}" for i in range(100, 200)] + ["make: *** [x] Error 2"])
        out = check_shards.failure_excerpt(log, fails=5, tail=3)
        self.assertEqual(out, ["  [FAIL] verify_x: boom", "ok 198", "ok 199", "make: *** [x] Error 2"])

    def test_a_short_log_is_returned_whole(self):
        self.assertEqual(check_shards.failure_excerpt("a\nb", tail=40), ["a", "b"])


class StatusOf(unittest.TestCase):
    """A job that exited 0 with SKIP lines is not reported as a plain `ok` (sambanks/octabam#1051)."""

    def test_plain_ok_and_cached(self):
        self.assertEqual(check_shards.status_of(dict(rc=0, skips=[])), "ok")
        self.assertEqual(check_shards.status_of(dict(rc=0, skips=[], cached={"head": "x"})), "cached")

    def test_skips_are_in_the_status(self):
        self.assertEqual(check_shards.status_of(dict(rc=0, skips=["[SKIP] a", "[SKIP] b"])), "ok, 2 SKIP")
        self.assertEqual(check_shards.status_of(dict(rc=0, skips=["[SKIP] a"], cached={"head": "x"})), "cached, 1 SKIP")

    def test_a_failure_stays_a_failure(self):
        self.assertEqual(check_shards.status_of(dict(rc=2, skips=["[SKIP] a"])), "FAILED (2)")


if __name__ == "__main__":
    unittest.main()


class PickJobs(unittest.TestCase):
    """--only-jobs / --skip-jobs: two parts of one remix cover every gate job once."""

    def test_the_two_parts_are_a_partition_of_the_jobs(self):
        jobs = [(n, [], {}, set()) for n in ("cycles", "image", "usb", "remix-switch")]
        long = {j[0] for j in check_shards.pick_jobs(jobs, ["remix-switch", "image"], [])}
        rest = {j[0] for j in check_shards.pick_jobs(jobs, [], ["remix-switch", "image"])}
        self.assertEqual(long, {"remix-switch", "image"})
        self.assertEqual(rest, {"cycles", "usb"})

    def test_a_name_that_is_no_job_is_refused_in_either_part(self):
        jobs = [("cycles", [], {}, set())]
        for only, skip in ((["nope"], []), ([], ["nope"])):
            with self.assertRaises(SystemExit) as e:
                check_shards.pick_jobs(jobs, only, skip)
            self.assertIn("no gate job nope", str(e.exception))

    def test_a_job_outside_the_scoped_list_is_left_out_not_refused(self):
        # --modules BRAIN: jobs holds BRAIN's; plocks-p2 is another module's job of the same remix
        jobs = [(n, [], {}, set()) for n in ("set", "mode-defaults", "image")]
        known = {j[0] for j in jobs} | {"plocks-p2"}
        got = {j[0] for j in check_shards.pick_jobs(jobs, ["set", "mode-defaults", "plocks-p2"], [], known)}
        self.assertEqual(got, {"set", "mode-defaults"})
        got = {j[0] for j in check_shards.pick_jobs(jobs, [], ["set", "plocks-p2"], known)}
        self.assertEqual(got, {"mode-defaults", "image"})
        with self.assertRaises(SystemExit):      # a name no job has is still refused
            check_shards.pick_jobs(jobs, [], ["nope"], known)

    def test_extra_units_run_a_script_of_a_module_the_remix_carries(self):
        import reach
        from remix import registry
        for remix, units in reach.SPLIT_EXTRA_UNITS.items():
            for unit, (module, command) in units.items():
                self.assertIn(module, registry.remix(remix).modules, unit)
                script = next(w for w in command.split() if w.endswith(".py"))
                self.assertTrue((ROOT / script).is_file(), unit)
                self.assertIn(script, {g.script for g in registry.by_key(module).gates}, unit)

    def test_job_names_are_the_remix_jobs_without_the_placeholder(self):
        names = check_shards.job_names("octabam")
        self.assertEqual(names, [j[0] for j in check_shards.remix_jobs("octabam", ROOT) if j[0] != "module-gates"])
        self.assertEqual(len(names), len(set(names)))
        self.assertLess(set(check_shards.job_names("octabam", ["BRAIN"])), set(names))
        self.assertIsNone(check_shards.SCOPE)           # the scope is restored

    def test_gates_alone_are_their_jobs_and_with_modules_join_the_scoped_half(self):
        chords = ["tools/verify/verify_chords.py"]
        self.assertEqual(check_shards.job_names("octabam", None, chords), ["image:chords"])
        self.assertIsNone(check_shards.GATES)           # restored
        # the floor is left out of the cut, so the recipe check reads the whole list (main does)
        with check_shards.scoped(None, chords):
            with self.assertRaises(SystemExit):
                check_shards.check_recipe(check_shards.remix_jobs("octabam", ROOT))
        check_shards.check_recipe(check_shards.remix_jobs("octabam", ROOT))
        # a gate the scope does not reach joins it, and nothing else does
        scoped = check_shards.job_names("octabam", ["BRAIN"])
        name, _c, _e, scripts = next(j for j in check_shards.remix_jobs("octabam", ROOT)
                                     if j[0] not in scoped and j[0].startswith("image:") and ":" not in j[0][6:])
        script = _c[-1][_c[-1].index("--only-script") + 1]
        self.assertEqual(set(check_shards.job_names("octabam", ["BRAIN"], [script])), set(scoped) | {name})

    def test_a_gated_run_runs_the_gate_jobs_and_never_the_whole_half(self):
        """`check_shards --gates <script> <remix>` (what reach plans for a verifier edit): the remix is split into
        gate jobs, the recipe check reads the whole job list, and only the script's jobs run."""
        from unittest import mock
        ran, whole = [], []
        raw = ROOT / "out/raw/section_3_MAIN_OS.bin"
        is_file = pathlib.Path.is_file

        def run_job(shard, remix, job, logdir, deps=None, owner=None):
            ran.append((remix, job[0]))
            return dict(remix=remix, rc=0, seconds=1.0, skips=[], log=ROOT / "out/check_shards/x.log")

        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(pathlib.Path, "is_file", lambda self: self == raw or is_file(self)), \
                mock.patch.object(check_shards.card_retention, "Gate", mock.MagicMock()), \
                mock.patch.object(check_shards, "make_shard"), \
                mock.patch.object(check_shards, "run_job", run_job), \
                mock.patch.object(check_shards, "run_remix", lambda *a, **k: whole.append(a[1])), \
                mock.patch.object(check_shards, "times_path", return_value=pathlib.Path(d) / "times.json"):
            try:
                rc = check_shards.main(["--no-cache", "--jobs", "2", "--shards", str(pathlib.Path(d) / "shards"),
                                        "--gates", "tools/verify/verify_chords.py", "octabam"])
            finally:
                check_shards.SCOPE = check_shards.GATES = None      # main sets them for its process
        self.assertEqual(rc, 0)
        self.assertEqual(whole, [])
        self.assertEqual(ran, [("octabam", "image:chords")])


class Split(unittest.TestCase):
    """Which remixes run as gate jobs (check_shards.choose_split)."""

    def test_none_and_named(self):
        self.assertEqual(check_shards.choose_split(["a", "b"], "none", {}, 3), set())
        self.assertEqual(check_shards.choose_split(["a", "b"], "b,zz", {}, 3), {"b"})

    def test_recorded_times_pick_the_long_pole(self):
        times = {"octabam-bus": 780.0, "usb": 140.0, "miniverb": 80.0, "euclid": 130.0}
        self.assertEqual(check_shards.choose_split(list(times), "auto", times, 3), {"octabam-bus"})
        # nothing over 300 s: nothing split
        small = {k: 100.0 for k in times}
        self.assertEqual(check_shards.choose_split(list(small), "auto", small, 3), set())

    def test_without_a_record_nothing_is_split(self):
        got = check_shards.choose_split(["octabam-bus", "usb-midi", "octatrick"], "auto", {}, 3)
        self.assertEqual(got, set())


class InnerCached(unittest.TestCase):
    """A job's recorded time counts the shared gates module_gates skipped on their own pass."""

    def test_a_skipped_shared_gate_adds_its_recorded_seconds(self):
        hit = {"head": "abc1234", "when": "2026-12-10 22:00", "seconds": 1260.4}
        # module_gates' own line for a skipped shared gate
        line = (f"  gate_cache: a pass at {hit.get('head', '?')} ({hit.get('when', '?')}, {hit.get('seconds', 0):.0f} s), "
                f"same inputs: not run (key 0123456789ab)")
        text = f"$ make bus REMIX=octabam\n\n== wavecf-ui: tools/verify/verify_wavecf_ui.py\n{line}\n"
        self.assertEqual(check_shards.inner_cached_seconds(text), 1260.0)
        self.assertEqual(check_shards.inner_cached_seconds(text + line + "\n"), 2520.0)

    def test_a_gate_that_ran_adds_nothing(self):
        text = "== wavecf-ui: tools/verify/verify_wavecf_ui.py\n  gate: 1260 s  rc=0  tools/verify/verify_wavecf_ui.py\n"
        self.assertEqual(check_shards.inner_cached_seconds(text), 0)

    def test_the_line_matches_module_gates(self):
        src = (ROOT / "tools/verify/module_gates.py").read_text()
        self.assertIn('"  gate_cache: a pass at {hit.get(\'head\', \'?\')} ({hit.get(\'when\', \'?\')}, '
                      '{hit.get(\'seconds\', 0):.0f} s), "', src)
        self.assertIn('f"same inputs: not run (key {ck[:12]})"', src)
