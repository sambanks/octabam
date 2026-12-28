#!/usr/bin/env python3
"""The gate passes a merged pull request's CI recorded, copied into this run's store.

    python3 tools/verify/pr_passes.py --repo OWNER/NAME --before SHA --after SHA --into DIR [--also DIR]

A push to main plans its gates against the pass store (tools/verify/gate_cache.py), and
the store a main run restores is main's own: GitHub scopes an actions cache to the ref
that saved it, so the passes a pull request's run recorded under refs/pull/N/merge are
never read by main. A pull request merged on the base its CI ran against builds the
same images on main, so main's run re-ran every gate the pull request had just passed.

This finds the pull requests merged by the commits before..after, the CI runs of each
one's head commit, and the `passes-*` artifacts those runs uploaded (a file per pass,
`<key>.json`), and copies every pass the store does not hold into DIR (and into each
--also DIR). A key is a sha256 of the built image and every input of the gate, so a
pass only hits where main built what the pull request built; a gate whose inputs moved
when main moved under the pull request has a new key and runs.

Only pull requests whose head is in this repository are read: a fork's run executes
the fork's own workflow and could upload a pass for any key. Nothing here fails the
run: an API error, an expired artifact or a malformed file is reported and skipped.
"""
import argparse
import io
import json
import pathlib
import re
import shutil
import subprocess
import sys
import zipfile

KEY = re.compile(r"^[0-9a-f]{64}\.json$")
WORKFLOW = ".github/workflows/ci.yml"
MAX_COMMITS = 50
MAX_BYTES = 1 << 20     # a pass is about 400 bytes; one artifact holds a unit's passes


def gh(path, raw=False):
    r = subprocess.run(["gh", "api", path], capture_output=True, check=True)
    return r.stdout if raw else json.loads(r.stdout)


def commits(before, after, cwd=None):
    """before..after, newest first; the one commit `after` when there is no usable before."""
    if not before or set(before) == {"0"}:
        return [after]
    r = subprocess.run(["git", "rev-list", f"--max-count={MAX_COMMITS}", f"{before}..{after}"],
                       cwd=cwd, capture_output=True, text=True)
    return r.stdout.split() if r.returncode == 0 and r.stdout.strip() else [after]


def merged_heads(repo, shas, api=gh):
    """The head commit of each pull request in this repository that one of `shas` merged."""
    heads = []
    for sha in shas:
        for pr in api(f"repos/{repo}/commits/{sha}/pulls"):
            head = pr.get("head") or {}
            if not pr.get("merged_at") or (head.get("repo") or {}).get("full_name") != repo:
                continue
            if head.get("sha") and head["sha"] not in heads:
                heads.append(head["sha"])
    return heads


def pass_artifacts(repo, head, api=gh):
    """The unexpired `passes-*` artifacts of this repository's CI runs of `head`, newest run first."""
    runs = api(f"repos/{repo}/actions/runs?event=pull_request&head_sha={head}&per_page=30")["workflow_runs"]
    runs = [r for r in runs if r.get("path") == WORKFLOW
            and (r.get("head_repository") or {}).get("full_name") == repo]
    out = []
    for r in sorted(runs, key=lambda r: r["created_at"], reverse=True):
        arts = api(f"repos/{repo}/actions/runs/{r['id']}/artifacts?per_page=100")["artifacts"]
        out += [a for a in arts if a["name"].startswith("passes-") and not a.get("expired")]
    return out


def passes(data):
    """(name, bytes) of each pass in an artifact's zip: a top-level `<key>.json` that parses as an object."""
    found = []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in z.infolist():
            if not KEY.match(info.filename) or info.file_size > MAX_BYTES:
                continue
            body = z.read(info)
            try:
                if not isinstance(json.loads(body), dict):
                    continue
            except ValueError:
                continue
            found.append((info.filename, body))
    return found


def run(repo, before, after, into, also=(), api=None, cwd=None):
    api = api or gh
    into = pathlib.Path(into)
    into.mkdir(parents=True, exist_ok=True)
    added = 0
    heads = merged_heads(repo, commits(before, after, cwd), api)
    if not heads:
        print("pr_passes: no pull request of this repository merged by this push")
        return 0
    for head in heads:
        arts = pass_artifacts(repo, head, api)
        n = 0
        for a in arts:
            if a.get("size_in_bytes", 0) > MAX_BYTES:
                continue
            for name, body in passes(api(f"repos/{repo}/actions/artifacts/{a['id']}/zip", raw=True)):
                if (into / name).exists():
                    continue
                (into / name).write_bytes(body)
                for d in also:
                    pathlib.Path(d).mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(into / name, pathlib.Path(d) / name)
                n += 1
        print(f"pr_passes: {head[:10]}: {n} passes from {len(arts)} artifacts")
        added += n
    print(f"pr_passes: {added} passes added to {into}")
    return added


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", required=True)
    ap.add_argument("--before", default="")
    ap.add_argument("--after", required=True)
    ap.add_argument("--into", required=True)
    ap.add_argument("--also", action="append", default=[])
    a = ap.parse_args(argv)
    try:
        run(a.repo, a.before, a.after, a.into, a.also)
    except (subprocess.CalledProcessError, OSError, ValueError, KeyError, zipfile.BadZipFile) as e:
        msg = e.stderr.decode(errors="replace").strip() if isinstance(e, subprocess.CalledProcessError) and e.stderr else e
        print(f"pr_passes: skipped ({msg})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
