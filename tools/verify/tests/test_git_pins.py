"""scripts/git_pins.py: the CI mirror of the submodules and vendored pins.

Built on local upstreams (file://), no network: one fetch per upstream however
many submodules share it, a changed pin fetched and a changed URL a new mirror,
the checkouts each their own clone at the gitlink with the upstream as origin,
retries bounded with backoff, firmware refused, and the cache key moving with
every pin and URL. The last tests read this tree's own pins."""
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve()
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO / "scripts"))
import git_pins  # noqa: E402

ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
           GIT_COMMITTER_EMAIL="t@t", GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")


def run(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                          text=True, env=ENV).stdout.strip()


def commit(repo, name, data=b"x\n"):
    (repo / name).write_bytes(data)
    run("add", name, cwd=repo)
    run("commit", "-q", "-m", name, cwd=repo)
    return run("rev-parse", "HEAD", cwd=repo)


VENDOR = '''FOO_PIN={sha}
vendor_foo() {{
  pin_checkout vendor/foo {url} "$FOO_PIN"
}}
'''
FETCH_OS = 'check_pin "$DL/x.bin" "{h}"\n'


class Fixture(unittest.TestCase):
    """Two upstreams; a superproject with three submodules on the first (two
    at one commit) and one on the second; a vendored pin on the second."""

    def setUp(self):
        self._env = mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": "/dev/null",
                                                 "GIT_CONFIG_NOSYSTEM": "1"})
        self._env.start()
        self.addCleanup(self._env.stop)
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(subprocess.run, ["rm", "-rf", str(self.tmp)])
        self.ups = {}
        for name in ("alpha", "beta"):
            d = self.tmp / "up" / name
            d.mkdir(parents=True)
            run("init", "-q", "-b", "main", cwd=d)
            run("config", "uploadpack.allowAnySHA1InWant", "true", cwd=d)
            self.ups[name] = d
        self.a1 = commit(self.ups["alpha"], "one")
        self.a2 = commit(self.ups["alpha"], "two")
        self.b1 = commit(self.ups["beta"], "one")
        self.url = {n: d.as_uri() for n, d in self.ups.items()}
        self.root = self.tmp / "super"
        (self.root / "scripts").mkdir(parents=True)
        run("init", "-q", "-b", "main", cwd=self.root)
        self.mods = {"m/a1": ("alpha", self.a1), "m/a1b": ("alpha", self.a1),
                     "m/a2": ("alpha", self.a2), "m/b1": ("beta", self.b1)}
        self.write_tree(vendor=(self.url["beta"], self.b1))
        self.mirror = self.tmp / "mirror"
        self.calls = []
        real = git_pins.git

        def spy(*args, **kw):
            if "fetch" in args:
                self.calls.append(args)
            return real(*args, **kw)
        p = mock.patch.object(git_pins, "git", spy)
        p.start()
        self.addCleanup(p.stop)

    def write_tree(self, vendor, urls=None, stock="0" * 64):
        urls = urls or {}
        lines = []
        for path, (up, sha) in self.mods.items():
            lines += [f'[submodule "{path}"]', f"\tpath = {path}", f"\turl = {urls.get(path, self.url[up])}"]
            run("update-index", "--add", "--cacheinfo", f"160000,{sha},{path}", cwd=self.root)
        (self.root / ".gitmodules").write_text("\n".join(lines) + "\n")
        (self.root / "scripts" / "vendor.sh").write_text(VENDOR.format(sha=vendor[1], url=vendor[0]))
        (self.root / "scripts" / "fetch-os.sh").write_text(FETCH_OS.format(h=stock))
        run("add", ".gitmodules", "scripts", cwd=self.root)
        run("commit", "-q", "--allow-empty", "-m", "tree", cwd=self.root)

    def fetch(self):
        return git_pins.fetch(self.mirror, self.root, prune=True, log=lambda *_: None)

    def sync(self):
        git_pins.sync(self.mirror, self.root, log=lambda *_: None)


class Mirror(Fixture):
    def test_one_fetch_per_upstream(self):
        # four submodules and a vendored pin, two upstreams: two fetches
        self.assertEqual(self.fetch(), 3)
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(len(list(self.mirror.iterdir())), 2)

    def test_warm_mirror_fetches_nothing(self):
        self.fetch()
        self.calls.clear()
        self.assertEqual(self.fetch(), 0)
        self.assertEqual(self.calls, [])

    def test_changed_pin_fetches_only_it(self):
        self.fetch()
        a3 = commit(self.ups["alpha"], "three")
        self.mods["m/a2"] = ("alpha", a3)
        self.write_tree(vendor=(self.url["beta"], self.b1))
        self.calls.clear()
        self.assertEqual(self.fetch(), 1)
        self.assertEqual(len(self.calls), 1)
        self.assertIn(f"+{a3}:refs/pins/{a3}", self.calls[0])

    def test_prune_drops_unnamed_pins_and_upstreams(self):
        self.fetch()
        self.mods = {"m/a1": ("alpha", self.a1)}
        run("rm", "-q", "--cached", "m/a2", "m/a1b", "m/b1", cwd=self.root)
        self.write_tree(vendor=(self.url["alpha"], self.a1))
        self.fetch()
        names = [d.name for d in self.mirror.iterdir()]
        self.assertEqual(names, [git_pins.mirror_name(self.url["alpha"])])
        refs = run("for-each-ref", "--format=%(refname)", cwd=self.mirror / names[0]).split()
        self.assertEqual(refs, [f"refs/pins/{self.a1}"])

    def test_changed_url_is_a_new_mirror(self):
        # the same commits served from another URL are fetched from that URL:
        # a pin is proved against the upstream .gitmodules names
        self.fetch()
        moved = self.tmp / "up" / "alpha-moved"
        subprocess.run(["cp", "-r", str(self.ups["alpha"]), str(moved)], check=True)
        self.write_tree(vendor=(self.url["beta"], self.b1),
                        urls={p: moved.as_uri() for p in ("m/a1", "m/a1b", "m/a2")})
        self.calls.clear()
        self.assertEqual(self.fetch(), 2)
        self.assertIn(moved.as_uri(), self.calls[0])
        self.assertNotIn(git_pins.mirror_name(self.url["alpha"]), [d.name for d in self.mirror.iterdir()])

    def test_pin_the_upstream_lacks_fails(self):
        self.mods["m/b1"] = ("beta", "1" * 40)
        self.write_tree(vendor=(self.url["beta"], self.b1))
        with mock.patch.object(git_pins, "ATTEMPTS", 2), mock.patch.object(git_pins.time, "sleep"):
            with self.assertRaisesRegex(RuntimeError, "2 attempts failed"):
                self.fetch()


class Retry(Fixture):
    def test_backoff_then_success(self):
        real = git_pins.git
        fails = {"n": 2}

        def flaky(*args, **kw):
            if "fetch" in args and fails["n"]:
                fails["n"] -= 1
                raise subprocess.TimeoutExpired("git", kw.get("timeout"))
            return real(*args, **kw)
        slept = []
        with mock.patch.object(git_pins, "git", flaky):
            n = git_pins.fetch_one(self.mirror, self.url["beta"], {self.b1}, log=lambda *_: None,
                                   sleep=slept.append, root=self.root)
        self.assertEqual(n, 1)
        self.assertEqual(len(slept), 2)
        self.assertTrue(git_pins.BACKOFF[0] <= slept[0] <= git_pins.BACKOFF[0] * 1.25)
        self.assertTrue(git_pins.BACKOFF[1] <= slept[1] <= git_pins.BACKOFF[1] * 1.25)

    def test_attempts_are_bounded_and_timed(self):
        seen = []

        def dead(*args, **kw):
            if "fetch" in args:
                seen.append(kw.get("timeout"))
                raise subprocess.TimeoutExpired("git", kw.get("timeout"))
            return git_pins.subprocess.run(["git", *args], capture_output=True, text=True,
                                           cwd=kw.get("cwd", git_pins.ROOT))
        with mock.patch.object(git_pins, "git", dead):
            with self.assertRaisesRegex(RuntimeError, f"{git_pins.ATTEMPTS} attempts failed"):
                git_pins.fetch_one(self.mirror, self.url["beta"], {self.b1}, log=lambda *_: None,
                                   sleep=lambda s: None, root=self.root)
        self.assertEqual(seen, [git_pins.ATTEMPT_TIMEOUT] * git_pins.ATTEMPTS)


class Checkout(Fixture):
    def test_each_submodule_its_own_clone_at_its_gitlink(self):
        self.sync()
        for path, (up, sha) in self.mods.items():
            sub = self.root / path
            self.assertEqual(run("rev-parse", "HEAD", cwd=sub), sha)
            self.assertEqual(run("config", "remote.origin.url", cwd=sub), self.url[up])
            self.assertEqual(pathlib.Path(run("rev-parse", "--absolute-git-dir", cwd=sub)),
                             (self.root / ".git" / "modules" / path).resolve())
        # two submodules at one commit are two working trees
        (self.root / "m/a1" / "one").write_text("edited\n")
        self.assertEqual((self.root / "m/a1b" / "one").read_text(), "x\n")

    def test_warm_checkout_needs_no_upstream(self):
        self.fetch()
        for d in self.ups.values():
            subprocess.run(["rm", "-rf", str(d)], check=True)
        self.sync()
        self.assertEqual(run("rev-parse", "HEAD", cwd=self.root / "m/b1"), self.b1)

    def test_verify_refuses_a_moved_checkout(self):
        self.sync()
        run("commit", "-q", "--allow-empty", "-m", "moved", cwd=self.root / "m/a1")
        with self.assertRaisesRegex(RuntimeError, "m/a1: HEAD"):
            git_pins.verify(self.root)

    def test_verify_refuses_an_edited_checkout(self):
        self.sync()
        (self.root / "m/b1" / "one").write_text("edited\n")
        with self.assertRaisesRegex(RuntimeError, "m/b1: working tree differs"):
            git_pins.verify(self.root)

    def test_sync_restores_a_moved_checkout(self):
        self.sync()
        run("commit", "-q", "--allow-empty", "-m", "moved", cwd=self.root / "m/a1")
        (self.root / "m/b1" / "one").write_text("edited\n")
        self.sync()
        git_pins.verify(self.root)

    def test_vendor_mirror_url(self):
        self.fetch()
        self.assertTrue(git_pins.mirror_url(self.mirror, self.url["beta"], self.b1).startswith("file://"))
        self.assertEqual(git_pins.mirror_url(self.mirror, self.url["beta"], "2" * 40), "")
        self.assertEqual(git_pins.mirror_url(self.mirror, "https://example.com/none", self.b1), "")


class Firmware(Fixture):
    def refused(self, name, data, stock="0" * 64):
        b2 = commit(self.ups["beta"], name, data)
        self.mods["m/b1"] = ("beta", b2)
        self.write_tree(vendor=(self.url["beta"], self.b1), stock=stock)
        with self.assertRaisesRegex(RuntimeError, "may hold firmware"):
            self.fetch()

    def test_syx_name(self):
        self.refused("os.SYX", b"anything")

    def test_elektron_sysex(self):
        self.refused("dump.dat", b"\xf0\x00\x20\x3c\x06\x00")

    def test_os_container(self):
        self.refused("c.dat", b"ELEK0140C...")

    def test_stock_image_hash(self):
        import hashlib
        data = b"\x00stock image stand-in"
        self.refused("img.dat", data, stock=hashlib.sha256(data).hexdigest())

    def test_sources_pass(self):
        b2 = commit(self.ups["beta"], "x.s", b"move.l %d0,%d1\n")
        self.mods["m/b1"] = ("beta", b2)
        self.write_tree(vendor=(self.url["beta"], self.b1))
        self.fetch()


class Key(Fixture):
    def test_key_moves_with_pin_and_url_only(self):
        k0 = git_pins.cache_key(self.root)
        commit(self.root, "README", b"unrelated\n")
        self.assertEqual(git_pins.cache_key(self.root), k0)
        self.write_tree(vendor=(self.url["beta"], self.b1),
                        urls={"m/b1": self.url["beta"] + "-other"})
        k1 = git_pins.cache_key(self.root)
        self.assertNotEqual(k1, k0)
        self.mods["m/a2"] = ("alpha", commit(self.ups["alpha"], "three"))
        self.write_tree(vendor=(self.url["beta"], self.b1),
                        urls={"m/b1": self.url["beta"] + "-other"})
        self.assertNotIn(git_pins.cache_key(self.root), (k0, k1))

    def test_url_spellings_share_a_mirror(self):
        names = {git_pins.mirror_name(u) for u in (
            "https://github.com/Zac-Kyoti/octatrack-kyoti-fw",
            "https://github.com/zac-kyoti/octatrack-kyoti-fw.git",
            "HTTPS://GitHub.com/Zac-Kyoti/octatrack-kyoti-fw/")}
        self.assertEqual(len(names), 1)
        self.assertNotEqual(git_pins.mirror_name("https://github.com/a/b"),
                            git_pins.mirror_name("https://github.com/a/b-c"))

    def test_gitlink_without_gitmodules_entry_is_refused(self):
        run("update-index", "--add", "--cacheinfo", f"160000,{self.b1},m/orphan", cwd=self.root)
        run("commit", "-q", "-m", "orphan", cwd=self.root)
        with self.assertRaisesRegex(RuntimeError, "no .gitmodules entry"):
            git_pins.submodules(self.root)


class ThisTree(unittest.TestCase):
    """The tree's own pins parse: every submodule, every vendored pin."""

    def test_vendor_pins(self):
        pins = dict(git_pins.vendor_pins(REPO))
        text = (REPO / "scripts" / "vendor.sh").read_text()
        self.assertEqual(len(pins), text.count("\n  pin_checkout "))
        for url, sha in pins.items():
            self.assertIn(sha, text)

    def test_submodules_dedupe(self):
        mods = git_pins.submodules(REPO)
        self.assertEqual(len(mods), len(subprocess.run(
            ["git", "config", "-f", ".gitmodules", "--get-regexp", r"\.path$"], cwd=REPO,
            capture_output=True, text=True).stdout.splitlines()))
        self.assertLess(len(git_pins.pin_set(REPO)), len(mods))

    def test_stock_hashes(self):
        self.assertEqual(len(git_pins.stock_hashes(REPO)), 2)


if __name__ == "__main__":
    unittest.main()
