"""tools/verify/pr_passes.py: a merged pull request's gate passes reach main's run.

A fake API stands in for GitHub: the pull requests a commit merged, the CI runs of a
head, their artifacts and each artifact's zip. Only a same-repository pull request's
CI runs are read, only `passes-*` artifacts, only `<key>.json` files that parse, and
a pass the store already holds is kept as it is."""
import io
import json
import pathlib
import sys
import tempfile
import unittest
import zipfile

HERE = pathlib.Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
import pr_passes  # noqa: E402

REPO = "owner/octabam"
K1, K2, K3 = "a" * 64, "b" * 64, "c" * 64


def zipped(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, body in files.items():
            z.writestr(name, body)
    return buf.getvalue()


def pr(head_sha, repo=REPO, merged=True):
    return {"merged_at": "2026-12-19T00:00:00Z" if merged else None,
            "head": {"sha": head_sha, "repo": {"full_name": repo}}}


def run_(rid, path=".github/workflows/ci.yml", repo=REPO, created="2026-12-19T00:00:00Z"):
    return {"id": rid, "path": path, "head_repository": {"full_name": repo}, "created_at": created}


class FakeAPI:
    def __init__(self, pulls, runs, artifacts, zips):
        self.pulls, self.runs, self.artifacts, self.zips, self.calls = pulls, runs, artifacts, zips, []

    def __call__(self, path, raw=False):
        self.calls.append(path)
        if "/commits/" in path:
            return self.pulls[path.split("/commits/")[1].split("/")[0]]
        if "/actions/runs?" in path:
            return {"workflow_runs": self.runs[path.split("head_sha=")[1].split("&")[0]]}
        if path.endswith("/zip"):
            return self.zips[int(path.split("/artifacts/")[1].split("/")[0])]
        return {"artifacts": self.artifacts[int(path.split("/runs/")[1].split("/")[0])]}


def art(aid, name="passes-1", expired=False, size=500):
    return {"id": aid, "name": name, "expired": expired, "size_in_bytes": size}


class Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.into = pathlib.Path(self.tmp.name) / "store"
        self.also = pathlib.Path(self.tmp.name) / "out"
        self.addCleanup(self.tmp.cleanup)

    def go(self, api, before="", after="m1"):
        return pr_passes.run(REPO, before, after, self.into, [self.also], api=api)

    def test_copies_a_merged_prs_passes(self):
        api = FakeAPI({"m1": [pr("h1")]}, {"h1": [run_(10)]}, {10: [art(1), art(2, "fresh-projects")]},
                      {1: zipped({f"{K1}.json": json.dumps({"job": "x"}), f"{K2}.json": "{}"})})
        self.assertEqual(self.go(api), 2)
        self.assertEqual(sorted(p.name for p in self.into.iterdir()), [f"{K1}.json", f"{K2}.json"])
        self.assertEqual(sorted(p.name for p in self.also.iterdir()), [f"{K1}.json", f"{K2}.json"])
        self.assertFalse(any("/artifacts/2/zip" in c for c in api.calls), "not a passes- artifact")

    def test_fork_unmerged_and_other_workflows_are_not_read(self):
        api = FakeAPI({"m1": [pr("h1", repo="fork/octabam"), pr("h2", merged=False), pr("h3")]},
                      {"h3": [run_(10, path=".github/workflows/fuzz.yml"), run_(11, repo="fork/octabam")]},
                      {}, {})
        self.assertEqual(self.go(api), 0)
        self.assertFalse(any("head_sha=h1" in c or "head_sha=h2" in c for c in api.calls))
        self.assertFalse(any("/runs/1" in c and "artifacts" in c for c in api.calls))

    def test_only_well_formed_passes_and_the_store_wins(self):
        self.into.mkdir(parents=True)
        (self.into / f"{K1}.json").write_text('{"mine": 1}')
        bad = {f"{K1}.json": '{"theirs": 1}', f"{K2}.json": "not json", f"{K3}.json": "[1]",
               "../x.json": "{}", f"sub/{K3}.json": "{}", f"{K3[:-1]}.json": "{}"}
        api = FakeAPI({"m1": [pr("h1")]}, {"h1": [run_(10)]}, {10: [art(1), art(2, expired=True)]},
                      {1: zipped(bad)})
        self.assertEqual(self.go(api), 0)
        self.assertEqual(json.loads((self.into / f"{K1}.json").read_text()), {"mine": 1})
        self.assertEqual([p.name for p in self.into.iterdir()], [f"{K1}.json"])

    def test_each_commit_of_the_push_and_each_run(self):
        api = FakeAPI({"m1": [pr("h1")], "m2": [pr("h2"), pr("h1")]},
                      {"h1": [run_(10)], "h2": [run_(20, created="2026-12-18T00:00:00Z"), run_(21)]},
                      {10: [art(1)], 20: [art(2)], 21: [art(3)]},
                      {1: zipped({f"{K1}.json": "{}"}), 2: zipped({f"{K2}.json": "{}"}), 3: zipped({f"{K3}.json": "{}"})})
        orig = pr_passes.commits
        pr_passes.commits = lambda before, after, cwd=None: ["m1", "m2"]
        try:
            self.assertEqual(self.go(api, before="b0"), 3)
        finally:
            pr_passes.commits = orig
        self.assertEqual(sum("head_sha=h1" in c for c in api.calls), 1)

    def test_no_before_reads_the_pushed_commit_only(self):
        self.assertEqual(pr_passes.commits("0" * 40, "abc"), ["abc"])
        self.assertEqual(pr_passes.commits("", "abc"), ["abc"])

    def test_an_api_error_never_fails_the_run(self):
        import subprocess

        def boom(path, raw=False):
            raise subprocess.CalledProcessError(1, ["gh"], stderr=b"HTTP 502")
        orig = pr_passes.gh
        pr_passes.gh = boom
        try:
            self.assertEqual(pr_passes.main(["--repo", REPO, "--after", "x", "--into", str(self.into)]), 0)
        finally:
            pr_passes.gh = orig


if __name__ == "__main__":
    unittest.main()
