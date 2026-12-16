"""The changelog's Unreleased entries, one file per pull request.

A pull request writes its entry to `changelog.d/<topic>.md` instead of
editing CHANGELOG.md, so two PRs in flight never touch the same lines.
`changelog.d/README.md` says how to write one.

    python3 tools/changelog.py           # the pending entries, newest first
    python3 tools/changelog.py --check   # refuse a malformed entry file
    python3 tools/changelog.py fold      # move them into CHANGELOG.md

`fold` puts the entries at the top of CHANGELOG.md's `## Unreleased`
section, newest first (by the commit that added each file; a file not yet
committed counts as newest), and removes the files with `git rm`. Run it on
a tree of current main when writing an image's entry, then commit.
"""
import argparse
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
FRAGMENTS = "changelog.d"
CHANGELOG = "CHANGELOG.md"
HEADING = "## Unreleased"


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True).stdout


def fragments(root):
    """[(path, text)] of the entry files, newest first."""
    d = root / FRAGMENTS
    paths = sorted(p for p in d.glob("*.md") if p.name != "README.md") if d.is_dir() else []

    def added(p):
        out = git(root, "log", "--diff-filter=A", "--format=%ct", "--", str(p.relative_to(root))).split()
        return int(out[-1]) if out else sys.maxsize

    paths.sort(key=lambda p: (-added(p), p.name))
    return [(p, p.read_text()) for p in paths]


def problems(root):
    out = []
    for p, text in fragments(root):
        name = p.relative_to(root)
        body = text.strip()
        if not body:
            out.append(f"{name}: empty")
        elif not body.startswith("- "):
            out.append(f"{name}: an entry is a list item: start it with '- '")
        elif any(line.startswith("#") for line in body.splitlines()):
            out.append(f"{name}: no headings; CHANGELOG.md's sections are made at release")
    return out


def fold(root):
    """Insert the entries under ## Unreleased, remove their files; the count."""
    frags = fragments(root)
    if not frags:
        return 0
    block = "\n".join(text.strip() for _, text in frags) + "\n"
    path = root / CHANGELOG
    lines = path.read_text().splitlines(keepends=True)
    try:
        i = next(n for n, line in enumerate(lines) if line.rstrip() == HEADING)
        j = i + 1
        while j < len(lines) and not lines[j].strip():
            j += 1
        new = lines[:i + 1] + ["\n", block] + (["\n"] if j < len(lines) and lines[j].startswith("## ") else []) + lines[j:]
    except StopIteration:
        i = next((n for n, line in enumerate(lines) if line.startswith("## ")), len(lines))
        new = lines[:i] + [HEADING + "\n", "\n", block, "\n"] + lines[i:]
    path.write_text("".join(new))
    for p, _ in frags:
        git(root, "rm", "-q", "--cached", "--ignore-unmatch", "--", str(p.relative_to(root)))
        p.unlink()
    return len(frags)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", nargs="?", choices=["list", "fold"], default="list")
    ap.add_argument("--check", action="store_true", help="refuse a malformed entry file")
    ap.add_argument("--root", type=pathlib.Path, default=ROOT)
    a = ap.parse_args(argv)
    bad = problems(a.root)
    if bad:
        print("\n".join(bad), file=sys.stderr)
        return 1
    if a.check:
        return 0
    if a.command == "fold":
        n = fold(a.root)
        print(f"folded {n} entr{'y' if n == 1 else 'ies'} into {CHANGELOG}")
        return 0
    for p, text in fragments(a.root):
        print(f"{p.relative_to(a.root)}:\n{text.strip()}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
