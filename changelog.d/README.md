# Changelog entries

Each pull request that changes what an image does writes its `CHANGELOG.md`
entry here, as a file of its own, instead of editing `CHANGELOG.md`. Two
pull requests in flight then never edit the same lines, so neither conflicts
with the other.

## Writing an entry

- Name the file after the change, such as `changelog.d/kits-title-bar.md`.
  Any name ending in `.md` works except `README.md`; a name another open
  pull request already uses would conflict, so make it specific.
- Write the entry exactly as it would appear under `## Unreleased`: one list
  item starting with `- `, the bold lead first, then the module path and what
  changed. Look at `CHANGELOG.md` for the house style. One file may hold more
  than one item.
- No headings, and no relative Markdown links: the entry moves into
  `CHANGELOG.md` at the repository root, so write repository paths in
  backticks.
- A later pull request that changes the same feature before an image is built
  edits that file rather than adding a second one.

`python3 tools/changelog.py` lists the pending entries, newest first, and
`python3 tools/changelog.py --check` refuses a malformed one.

## At release

Whoever writes an image's `CHANGELOG.md` entry first runs
`python3 tools/changelog.py fold` on current main. It moves every file here
to the top of `## Unreleased`, newest first, and removes the files. Commit
the result with the image's entry.
