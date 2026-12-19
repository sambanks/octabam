#!/usr/bin/env python3
"""The pinned git dependencies -- the author submodules (.gitmodules and their
gitlinks) and the vendored trees (scripts/vendor.sh's *_PIN lines) -- fetched
once into a local mirror and checked out from it.

    python3 scripts/git_pins.py key                    # cache key of the pin set
    python3 scripts/git_pins.py sync --mirror DIR      # fetch what DIR lacks, check out, verify
    python3 scripts/git_pins.py fetch --mirror DIR     # fetch what DIR lacks (CI's populate step)
    python3 scripts/git_pins.py mirror-url --mirror DIR URL SHA   # file:// URL holding SHA, or nothing

The mirror holds one bare repository per upstream (by normalised URL, so the
ten submodules on Zac-Kyoti's repository are one fetch), each pinned commit
at depth 1 under refs/pins/<sha>. A changed pin is a commit the mirror lacks
and is fetched; a changed URL is a different mirror. `fetch` makes one
`git fetch` per upstream for all of its missing pins, a few upstreams at a
time, each attempt under a timeout and retried with backoff.

`sync` then runs `git submodule update --init --force --depth 1` with each
upstream URL rewritten (insteadOf, for that command only) to its mirror over
file://. Each submodule is its own clone in .git/modules/<name> with the
upstream URL as its origin, exactly as a network update leaves it. The
file:// transport sends a pack the receiving side indexes, so every object
is re-hashed on the way in, and each checkout is then checked against its
gitlink: HEAD, a clean tree and its own git directory.

CI keeps the mirror in an actions/cache entry (.github/actions/submodules).
The mirror holds only the upstreams this tree names, and `fetch` refuses a
pinned tree with a file that could be Elektron firmware (`firmware_reason`).
"""
import argparse
import concurrent.futures
import hashlib
import os
import pathlib
import random
import re
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
VERSION = 1                 # bump when the mirror layout changes: a new cache key
ATTEMPTS = 5
ATTEMPT_TIMEOUT = 90        # seconds per fetch attempt; the failures were 300 s connect hangs
BACKOFF = (5, 15, 30, 60)   # seconds before attempts 2..5, plus up to 25% jitter
WORKERS = 4                 # upstreams fetched at once
CHECKOUT_JOBS = 4           # local file:// clones at once
# git's own stall guard inside an attempt: under 1 KB/s for 20 s aborts it
NET = ["-c", "http.lowSpeedLimit=1000", "-c", "http.lowSpeedTime=20"]
# A pinned tree holding what could be Elektron firmware is refused, so the cache
# can never carry it: a .syx name, an Elektron SysEx (manufacturer id 00 20 3C),
# an ELEK OS container, or a file hashing to a stock image scripts/fetch-os.sh pins.
SYSEX = b"\xf0\x00\x20\x3c"
SHA = re.compile(r"^[0-9a-f]{40}$")


def git(*args, cwd=ROOT, check=True, timeout=None, env=None):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                       timeout=timeout, env=env)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip() or r.stdout.strip()}")
    return r


def normalise(url):
    """The upstream identity of a URL: scheme and host lower case, no
    trailing slash or .git; github.com paths are case-insensitive."""
    u = url.strip().rstrip("/")
    if u.endswith(".git"):
        u = u[:-4]
    m = re.match(r"^([a-z+]+://)([^/]+)(/.*)?$", u, re.I)
    if not m:
        return u
    scheme, host, path = m.group(1).lower(), m.group(2).lower(), m.group(3) or ""
    if host == "github.com":
        path = path.lower()
    return scheme + host + path


def mirror_name(url):
    """Directory of URL's mirror: readable, and unique by its normalised form."""
    n = normalise(url)
    tail = re.sub(r"[^A-Za-z0-9._-]+", "_", n.split("://", 1)[-1]).strip("_")
    return f"{tail}-{hashlib.sha256(n.encode()).hexdigest()[:8]}.git"


def submodules(root=ROOT, rev="HEAD"):
    """[(name, path, url, sha)] from .gitmodules and the tree's gitlinks."""
    cfg = git("config", "-f", ".gitmodules", "--get-regexp", r"^submodule\..*\.(path|url)$",
              cwd=root, check=False).stdout
    mods = {}
    for line in cfg.splitlines():
        key, _, val = line.partition(" ")
        name, field = key[len("submodule."):].rsplit(".", 1)
        mods.setdefault(name, {})[field] = val
    links = {}
    for line in git("ls-tree", "-r", rev, cwd=root).stdout.splitlines():
        meta, path = line.split("\t", 1)
        mode, kind, sha = meta.split()
        if mode == "160000":
            links[path] = sha
    out = []
    for name, m in sorted(mods.items()):
        if "path" not in m or "url" not in m:
            raise RuntimeError(f".gitmodules: submodule {name} has no path or no url")
        if m["path"] not in links:
            raise RuntimeError(f".gitmodules: {m['path']} has no gitlink in {rev}")
        out.append((name, m["path"], m["url"], links[m["path"]]))
    unlisted = set(links) - {m["path"] for m in mods.values()}
    if unlisted:
        raise RuntimeError(f"gitlinks with no .gitmodules entry: {sorted(unlisted)}")
    return out


def vendor_pins(root=ROOT):
    """[(url, sha)] of scripts/vendor.sh: `X_PIN=<sha>` and `pin_checkout <dir> <url> "$X_PIN"`."""
    text = (root / "scripts" / "vendor.sh").read_text()
    pins = dict(re.findall(r"^([A-Z0-9_]+_PIN)=([0-9a-f]{40})\s*$", text, re.M))
    out = []
    for url, var in re.findall(r"^\s*pin_checkout\s+\S+\s+(\S+)\s+\"\$([A-Z0-9_]+)\"", text, re.M):
        if var not in pins:
            raise RuntimeError(f"scripts/vendor.sh: pin_checkout names ${var}, which has no 40-hex pin")
        out.append((url, pins[var]))
    return out


def pin_set(root=ROOT):
    """{mirror name: (url, {sha})} over every submodule and vendored pin."""
    want = {}
    for url, sha in [(u, s) for _, _, u, s in submodules(root)] + vendor_pins(root):
        if not SHA.match(sha):
            raise RuntimeError(f"{url}: pin {sha!r} is not a 40-hex commit")
        want.setdefault(mirror_name(url), (url, set()))[1].add(sha)
    return want


def cache_key(root=ROOT):
    lines = sorted(f"{normalise(url)} {sha}" for url, shas in pin_set(root).values() for sha in shas)
    h = hashlib.sha256(f"v{VERSION}\n".encode() + "\n".join(lines).encode()).hexdigest()
    return f"v{VERSION}-{h[:24]}"


def has_commit(repo, sha):
    return git("-C", str(repo), "cat-file", "-e", f"{sha}^{{commit}}", check=False).returncode == 0


def init_mirror(repo):
    if not (repo / "HEAD").exists():
        repo.mkdir(parents=True, exist_ok=True)
        git("init", "-q", "--bare", str(repo))
    # the checkouts fetch a pin by its id
    git("-C", str(repo), "config", "uploadpack.allowAnySHA1InWant", "true")
    git("-C", str(repo), "config", "gc.auto", "0")


def stock_hashes(root=ROOT):
    """The sha256 of each stock file scripts/fetch-os.sh pins (check_pin lines)."""
    text = (root / "scripts" / "fetch-os.sh").read_text()
    return set(re.findall(r'^check_pin\s+\S+\s+"([0-9a-f]{64})"', text, re.M))


def firmware_reason(path, data, stock):
    if path.lower().endswith(".syx"):
        return "a .syx file"
    if data.startswith(SYSEX):
        return "an Elektron SysEx message"
    if data.startswith(b"ELEK"):
        return "an Elektron OS container"
    if hashlib.sha256(data).hexdigest() in stock:
        return "a stock firmware image"
    return None


def audit(repo, sha, root=ROOT):
    """Refuse a pinned tree holding what could be Elektron firmware."""
    stock = stock_hashes(root)
    blobs = []
    for line in git("-C", str(repo), "ls-tree", "-r", sha).stdout.splitlines():
        meta, path = line.split("\t", 1)
        if meta.split()[1] == "blob":
            blobs.append((meta.split()[2], path))
    r = subprocess.run(["git", "-C", str(repo), "cat-file", "--batch"], capture_output=True,
                       input="".join(f"{b}\n" for b, _ in blobs).encode(), check=True)
    out, pos, bad = r.stdout, 0, []
    for _, path in blobs:
        nl = out.index(b"\n", pos)
        size = int(out[pos:nl].split()[2])
        data = out[nl + 1:nl + 1 + size]
        pos = nl + 1 + size + 1
        why = firmware_reason(path, data, stock)
        if why:
            bad.append(f"{path} ({why})")
    if bad:
        raise RuntimeError(f"{repo.name} {sha[:12]}: refused, may hold firmware: {', '.join(bad[:5])}")


def fetch_one(mirror, url, shas, log=print, sleep=time.sleep, root=ROOT):
    """Fetch the pins of one upstream the mirror lacks, in one `git fetch`."""
    repo = mirror / mirror_name(url)
    init_mirror(repo)
    missing = sorted(s for s in shas if not has_commit(repo, s))
    if not missing:
        return 0
    specs = [f"+{s}:refs/pins/{s}" for s in missing]
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    for attempt in range(1, ATTEMPTS + 1):
        t0 = time.monotonic()
        try:
            r = git(*NET, "-C", str(repo), "fetch", "-q", "--no-tags", "--depth", "1", url, *specs,
                    check=False, timeout=ATTEMPT_TIMEOUT, env=env)
            err = r.stderr.strip() if r.returncode else ""
        except subprocess.TimeoutExpired:
            err = f"no answer in {ATTEMPT_TIMEOUT} s"
        still = [s for s in missing if not has_commit(repo, s)]
        if not err and not still:
            log(f"git_pins: {url}: fetched {len(missing)} pin(s) in {time.monotonic() - t0:.1f} s"
                + (f" (attempt {attempt})" if attempt > 1 else ""))
            break
        err = err or f"fetch did not bring {', '.join(s[:12] for s in still)}"
        if attempt == ATTEMPTS:
            raise RuntimeError(f"{url}: {ATTEMPTS} attempts failed; last: {err}")
        wait = BACKOFF[attempt - 1] * (1 + random.random() / 4)
        log(f"git_pins: {url}: attempt {attempt} failed ({err.splitlines()[-1]}); retrying in {wait:.0f} s")
        sleep(wait)
    for s in missing:
        audit(repo, s, root)
    return len(missing)


def fetch(mirror, root=ROOT, prune=False, log=print):
    """Bring every pin of the tree into the mirror; with prune, drop mirrors
    and pins the tree no longer names (what CI saves is the current set)."""
    mirror.mkdir(parents=True, exist_ok=True)
    want = pin_set(root)
    with concurrent.futures.ThreadPoolExecutor(WORKERS) as ex:
        futs = {ex.submit(fetch_one, mirror, url, shas, log, root=root): url for url, shas in want.values()}
        errors = []
        fetched = 0
        for f in concurrent.futures.as_completed(futs):
            try:
                fetched += f.result()
            except Exception as e:  # report every upstream, not just the first
                errors.append(str(e))
    if errors:
        raise RuntimeError("; ".join(sorted(errors)))
    if prune:
        for d in mirror.iterdir():
            if d.name not in want:
                subprocess.run(["rm", "-rf", str(d)], check=True)
        for name, (_, shas) in want.items():
            repo = mirror / name
            refs = git("-C", str(repo), "for-each-ref", "--format=%(refname)", "refs/").stdout.split()
            stale = [r for r in refs if r.rsplit("/", 1)[-1] not in shas]
            for r in stale:
                git("-C", str(repo), "update-ref", "-d", r)
            if stale:
                git("-C", str(repo), "-c", "gc.reflogExpire=now", "gc", "-q", "--prune=now")
    log(f"git_pins: mirror has all {sum(len(s) for _, s in want.values())} pins of "
        f"{len(want)} upstreams ({fetched} fetched)")
    return fetched


def insteadof_args(mirror, urls):
    """-c pairs sending each URL to its mirror, for one git command."""
    args = []
    for url in sorted(set(urls)):
        target = (mirror / mirror_name(url)).resolve().as_uri()
        args += ["-c", f"url.{target}.insteadOf={url}"]
    return args


def verify(root=ROOT):
    """Every submodule checked out at its gitlink, clean, in its own git dir."""
    problems = []
    modules = pathlib.Path(git("rev-parse", "--absolute-git-dir", cwd=root).stdout.strip()) / "modules"
    for name, path, url, sha in submodules(root):
        sub = root / path
        head = git("-C", str(sub), "rev-parse", "HEAD", check=False).stdout.strip()
        top = git("-C", str(sub), "rev-parse", "--show-toplevel", check=False).stdout.strip()
        gdir = git("-C", str(sub), "rev-parse", "--absolute-git-dir", check=False).stdout.strip()
        dirty = git("-C", str(sub), "status", "--porcelain", "--untracked-files=no", check=False).stdout.strip()
        origin = git("-C", str(sub), "config", "remote.origin.url", check=False).stdout.strip()
        if head != sha:
            problems.append(f"{path}: HEAD {head[:12] or 'none'}, gitlink {sha[:12]}")
        elif top and pathlib.Path(top).resolve() != sub.resolve():
            problems.append(f"{path}: is not its own checkout (toplevel {top})")
        elif pathlib.Path(gdir).resolve() != (modules / name).resolve():
            problems.append(f"{path}: git dir {gdir} is not its own ({modules / name})")
        elif dirty:
            problems.append(f"{path}: working tree differs from {sha[:12]}")
        elif normalise(origin) != normalise(url):
            problems.append(f"{path}: origin {origin}, .gitmodules {url}")
    if problems:
        raise RuntimeError("submodule check failed:\n  " + "\n  ".join(problems))
    return len(submodules(root))


def sync(mirror, root=ROOT, log=print):
    t0 = time.monotonic()
    fetch(mirror, root, log=log)
    t1 = time.monotonic()
    mods = submodules(root)
    git(*insteadof_args(mirror, [u for _, _, u, _ in mods]), "-c", "protocol.file.allow=always",
        "submodule", "update", "--init", "--force", "--depth", "1", "--jobs", str(CHECKOUT_JOBS),
        cwd=root)
    n = verify(root)
    log(f"git_pins: {n} submodules at their gitlinks (fetch {t1 - t0:.1f} s, checkout "
        f"{time.monotonic() - t1:.1f} s)")


def mirror_url(mirror, url, sha):
    repo = mirror / mirror_name(url)
    return repo.resolve().as_uri() if (repo / "HEAD").exists() and has_commit(repo, sha) else ""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("key")
    for c in ("fetch", "sync"):
        p = sub.add_parser(c)
        p.add_argument("--mirror", required=True, type=pathlib.Path)
        if c == "fetch":
            p.add_argument("--prune", action="store_true")
    p = sub.add_parser("mirror-url")
    p.add_argument("--mirror", required=True, type=pathlib.Path)
    p.add_argument("url")
    p.add_argument("sha")
    p = sub.add_parser("verify")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "key":
            print(cache_key())
        elif a.cmd == "fetch":
            fetch(a.mirror.resolve(), prune=a.prune)
        elif a.cmd == "sync":
            sync(a.mirror.resolve())
        elif a.cmd == "mirror-url":
            print(mirror_url(a.mirror.resolve(), a.url, a.sha))
        elif a.cmd == "verify":
            verify()
    except RuntimeError as e:
        print(f"git_pins: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
