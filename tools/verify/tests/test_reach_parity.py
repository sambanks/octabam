"""The planner and a gate worker must agree before CI can omit a runner."""
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/verify")]
import check_shards
import gate_cache
import reach


class Parity(unittest.TestCase):
    def test_ci_uses_the_event_base(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()
        self.assertNotIn("origin/${{ github.base_ref }}", workflow)
        self.assertEqual(workflow.count('base="${{ github.event.pull_request.base.sha }}"'), 4)
        self.assertIn('export REFHASH_BASE="$base"', workflow)

    def test_recorded_worker_pass_skips_the_next_matrix(self):
        # Only the image build is synthetic. Use the real job commands,
        # project stamp, cache record and planner lookup in separate trees.
        for override, job in ((None, "image:wavecf-ui"), ("0", "image:octa303-ui"), ("A1", "image:wavecf-ui")):
            with self.subTest(override=override, job=job), tempfile.TemporaryDirectory() as tmp, \
                    mock.patch.dict(os.environ, {"OCTABAM_GATE_CACHE": "1"}, clear=True):
                if override is not None:
                    os.environ["BUILD"] = override
                self.check_pass(Path(tmp), override, job)

    def check_pass(self, tmp, override, job):
        planner, worker = tmp / "plan", tmp / "worker"
        name, cmds, add, scripts = next(j for j in check_shards.remix_jobs("octabam", worker) if j[0] == job)
        scripts |= check_shards.job_scripts(cmds)
        files, (_, _, prefix) = gate_cache.panel_inputs("octabam", job, scripts, {})
        for tree in (planner, worker):
            for f in files:
                p = tree / f
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(f)
        project = tmp / "fresh"
        project.mkdir()
        (project / "project.work").write_text("fixture")
        default = check_shards.makefile_build()
        for tree in (planner, worker):
            (tree / "Makefile").write_text((ROOT / "Makefile").read_text())
        env = dict(check_shards.clean_env(), **add, OT_PROJECT=str(project))
        self.assertEqual(env["BUILD"], override or default)
        unit = dict(name="panel", jobs=[job], remix="octabam", modules=None, project=True)

        def build(cmd, cwd, env, **kw):
            self.assertEqual(cmd, ["make", "bus", "REMIX=octabam"])
            (cwd / "out/mainos_bus.bin").write_text(env.get("BUILD", default))
            return mock.Mock(returncode=0)

        with mock.patch.object(check_shards, "ROOT", planner), \
                mock.patch.object(check_shards, "remix_jobs", return_value=[(name, cmds, add, scripts)]), \
                mock.patch.object(reach, "project_dir", return_value=project), \
                mock.patch.object(reach, "scan_deps", return_value={}), \
                mock.patch.object(reach, "port_digest", return_value="port"), \
                mock.patch.object(gate_cache, "store_dir", return_value=tmp / "passes"), \
                mock.patch.object(check_shards.subprocess, "run", side_effect=build) as run:
            k, hit = check_shards.lookup(worker, "octabam", job, cmds, scripts, {}, io.StringIO(), env)
            self.assertIsNone(hit)
            self.assertIsNotNone(k)
            run.side_effect = None
            run.return_value = mock.Mock(stdout="abc")
            gate_cache.store(k, {"seconds": 1}, root=worker)
            run.side_effect = build
            def plan():
                return reach.cached_units([unit], io.StringIO())
            self.assertEqual(plan(), {"panel": [k]})
            with mock.patch.dict(os.environ, {prefix + "_IMAGE": "external.bin"}):
                self.assertEqual(plan(), {})
            with mock.patch.dict(os.environ, {"BUILD": "ZZ"}):
                self.assertEqual(plan(), {})
            unrelated = planner / "modules/unused/manifest.py"
            unrelated.parent.mkdir(parents=True)
            unrelated.write_text("unrelated")
            self.assertEqual(plan(), {"panel": [k]})
            for f in ("out/platform/runtime/runtime.elf", "modules/hooks/manifest.py",
                      "tools/harness/ab_fixture.py", cmds[-1][-1]):
                p = planner / f
                p.write_text("changed")
                self.assertEqual(plan(), {}, f)
                p.write_text(f)
            (project / "project.work").write_text("a different fixture")
            self.assertEqual(plan(), {})

    def test_unreviewed_gates_keep_full_inputs(self):
        scripts = {"tools/verify/module_gates.py", "tools/verify/verify_wavecf_ui.py"}
        self.assertIsNone(gate_cache.panel_inputs("octabam", "image:unknown", scripts, {}))
        self.assertIsNone(gate_cache.panel_inputs("octabam", "image:wavecf-ui",
                                                  scripts | {"tools/verify/verify_set.py"}, {}))
