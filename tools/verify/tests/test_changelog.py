"""tools/changelog.py: listing, checking and folding changelog.d/ entries,
on a throwaway git repository."""
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import changelog  # noqa: E402

HEAD = "# Changelog\n\nIntro.\n\n## Image 2, 1 Dec\n\n- two\n\n## Unreleased\n\n- older entry\n\n## Image 1\n\n- one\n"


class Changelog(unittest.TestCase):
    def repo(self, changelog_text=HEAD):
        d = pathlib.Path(tempfile.mkdtemp())
        (d / "CHANGELOG.md").write_text(changelog_text)
        (d / "changelog.d").mkdir()
        (d / "changelog.d" / "README.md").write_text("# how\n")
        self.run_git(d, "init", "-q")
        self.commit(d, "base", 1000)
        return d

    @staticmethod
    def run_git(d, *args, when=None):
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                   GIT_COMMITTER_EMAIL="t@t")
        if when is not None:
            env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = f"@{1_700_000_000 + when} +0000"
        subprocess.run(["git", *args], cwd=d, check=True, env=env, capture_output=True)

    def commit(self, d, msg, when):
        self.run_git(d, "add", "-A")
        self.run_git(d, "-c", "commit.gpgsign=false", "commit", "-q", "-m", msg, when=when)

    def add(self, d, name, text, when=None):
        (d / "changelog.d" / name).write_text(text)
        if when is not None:
            self.commit(d, name, when)

    def test_fold_newest_first_under_unreleased(self):
        d = self.repo()
        self.add(d, "b-old.md", "- **old** first merged\n", when=2000)
        self.add(d, "a-new.md", "- **new** merged later\n", when=3000)
        self.add(d, "z-local.md", "- **local** not committed\n")
        self.assertEqual(changelog.fold(d), 3)
        text = (d / "CHANGELOG.md").read_text()
        self.assertIn("## Unreleased\n\n- **local** not committed\n- **new** merged later\n"
                      "- **old** first merged\n- older entry\n\n## Image 1", text)
        self.assertTrue(text.startswith("# Changelog\n\nIntro.\n\n## Image 2, 1 Dec\n\n- two\n\n"))
        left = sorted(p.name for p in (d / "changelog.d").iterdir())
        self.assertEqual(left, ["README.md"])

    def test_fold_into_empty_unreleased(self):
        d = self.repo("# Changelog\n\n## Unreleased\n\n## Image 1\n\n- one\n")
        self.add(d, "x.md", "- **x**\n", when=2000)
        changelog.fold(d)
        self.assertEqual((d / "CHANGELOG.md").read_text(),
                         "# Changelog\n\n## Unreleased\n\n- **x**\n\n## Image 1\n\n- one\n")

    def test_fold_makes_unreleased_when_missing(self):
        d = self.repo("# Changelog\n\nIntro.\n\n## Image 1\n\n- one\n")
        self.add(d, "x.md", "- **x**\n", when=2000)
        changelog.fold(d)
        self.assertEqual((d / "CHANGELOG.md").read_text(),
                         "# Changelog\n\nIntro.\n\n## Unreleased\n\n- **x**\n\n## Image 1\n\n- one\n")

    def test_nothing_to_fold(self):
        d = self.repo()
        self.assertEqual(changelog.fold(d), 0)
        self.assertEqual((d / "CHANGELOG.md").read_text(), HEAD)

    def test_check(self):
        d = self.repo()
        self.add(d, "ok.md", "- **fine**\n")
        self.assertEqual(changelog.problems(d), [])
        self.add(d, "empty.md", "\n")
        self.add(d, "prose.md", "Not a list item\n")
        self.add(d, "head.md", "- **x**\n## Unreleased\n")
        got = "\n".join(changelog.problems(d))
        self.assertIn("empty.md: empty", got)
        self.assertIn("prose.md: an entry is a list item", got)
        self.assertIn("head.md: no headings", got)


if __name__ == "__main__":
    unittest.main()
