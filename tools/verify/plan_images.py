#!/usr/bin/env python3
"""The CI plan's images and fresh projects, built side by side.

    python3 tools/verify/plan_images.py --logs DIR REMIX [REMIX ...]

For each remix: `make bus`, then the generated project (tools/hw/ot_fresh.py) from a copy of its image into
out/fresh/<remix>/. The plan used to build the remixes one after another in this tree (each build is one
process, mostly the packer) while the port booted the earlier ones' projects; three remixes that missed the
build memo took about 9 minutes. Here the first remix builds in this tree and each other one in a detached
worktree of its own (check_shards.make_shard, no port), all at once, sharing this tree's build memo
(OCTABAM_CACHE); each project's boot starts as soon as its image is built.

What this tree's out/ holds afterwards is the first remix's build. `reach.py --lookup` builds every remix again
in this tree to key its gates; with the memo filled here those builds are hits.

Exit status 1 when a build or a project failed; the failing logs are printed.
"""
import argparse
import os
import pathlib
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/verify"))
import check_shards  # noqa: E402

TREES = ROOT / "out/plan-trees"


def build(remix, tree, logs):
    """`make bus REMIX=remix` in tree; the image's copy in logs/, or None when the build failed."""
    env = check_shards.clean_env()
    env["OCTABAM_CACHE"] = str(ROOT / "out/cache")
    log = logs / f"bus-{remix}.log"
    with log.open("w") as f:
        r = subprocess.run(["make", "bus", f"REMIX={remix}"], cwd=tree, stdout=f, stderr=subprocess.STDOUT, env=env)
    if r.returncode:
        return None
    image = logs / f"fresh-{remix}.bin"
    shutil.copy2(tree / "out/mainos_bus.bin", image)
    return image


def fresh(remix, image, logs):
    """The remix's generated project from image, made by this tree's port into out/fresh/<remix>/."""
    py = ROOT / ".venv/bin/python3"
    log = logs / f"fresh-{remix}.log"
    with log.open("w") as f:
        r = subprocess.run([str(py if py.exists() else sys.executable), "tools/hw/ot_fresh.py", "--image", str(image),
                            "--name", remix, "--out", "out/fresh"], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT)
    image.unlink(missing_ok=True)
    return r.returncode == 0


def one(remix, first, logs):
    """(remix, what failed or None)."""
    tree = ROOT
    if not first:
        tree = TREES / remix
        try:
            check_shards.make_shard(tree, logs / f"tree-{remix}.log", port=False)
        except SystemExit as e:
            return remix, f"worktree: {e}"
    image = build(remix, tree, logs)
    if image is None:
        return remix, f"make bus ({logs / f'bus-{remix}.log'})"
    if not fresh(remix, image, logs):
        return remix, f"ot_fresh ({logs / f'fresh-{remix}.log'})"
    return remix, None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--logs", required=True, help="a directory for the build and project logs")
    ap.add_argument("remixes", nargs="*")
    a = ap.parse_args()
    logs = pathlib.Path(a.logs).resolve()
    logs.mkdir(parents=True, exist_ok=True)
    if not a.remixes:
        return 0
    with ThreadPoolExecutor(len(a.remixes)) as pool:
        results = list(pool.map(lambda ir: one(ir[1], ir[0] == 0, logs), enumerate(a.remixes)))
    bad = 0
    for remix, failed in results:
        for name in (f"bus-{remix}.log", f"fresh-{remix}.log") if failed else (f"fresh-{remix}.log",):
            p = logs / name
            if p.exists():
                print(f"== {name}")
                text = p.read_text(errors="replace")
                print(text if not failed else "\n".join(text.splitlines()[-60:]))
        if failed:
            print(f"plan_images: {remix}: {failed} failed")
            bad = 1
    return bad


if __name__ == "__main__":
    sys.exit(main())
