#!/usr/bin/env python3
"""Which gates a change reaches, in two tiers.

QUICK (the default, 29 Sep 2026) is for working: a module change checks the
remixes carrying it that users flash (remixes/), or, when only test remixes
carry it, the smallest of those; the floor for tool and build changes is
the one cover remix carrying the most modules; a build change runs refhash
but not `make identity` (every remix built twice); no `make accept` (the
stress fixture and the pressure stages); a shard per gate slot no other
session holds (at least two); every command at
nice 10 on the performance cores, so the machine stays usable.
FULL (`make reach FULL=1`, `--full`) is everything below, at full speed, and
only ever a manual choice.

Which gates a change reaches: the diff against main, classified by what
depends on each changed file.

    python3 tools/verify/reach.py [--base origin/main] [--run] [--paths ...]
    make reach [BASE=origin/main] [RUN=1] [KEEP=1] [JOBS=n]

CONTRIBUTING's "every remix the change can reach" was worked out by hand:
a module's remixes from the selections, a build change's refhash, a
verifier's callers. This reads the changed paths (committed and not,
against the merge-base with `--base`) and prints the commands, one line
each, with the paths that put them there; `--run` runs them in order and
stops at the first failure (`--keep-going`: every one, then a table).
The default remix is `octabam` (DEFAULT_REMIX, the golden master, 27 Oct
2026): QUICK checks it, and only it, for every module it carries, and it is
the floor. A module it does not carry is checked on the remixes that do.
Otherwise (FULL, or no `octabam`) there is no default remix. The FLOOR --
what a change to the build, the
port, a shared tool or an unclassified path reaches -- is the COVER: the
fewest remixes that between them carry every module (greedy from the
registry, 9 of 27 on 28 Sep 2026), so every module's gates and every kind
of per-remix gate run at least once. `--all` makes it every remix. A
change to the BUILD adds `image_identity.py`: every remix built from the
base and from this tree, and `--run` then checks the ones whose image
moved (dry mode says so). Together with refhash (the flag matrix of one
layout) that replaces "every remix" for a build change; before 28 Sep
2026 every such change ran all 25-27 remixes' checks.

HOW A PATH IS PLACED (28 Sep 2026; before, by directory):

  modules/<name>/           the remixes carrying the module: the shared half
                            scoped to the module (MODULES=<key>), the
                            per-remix half and make accept for each
  remixes/<name>/remix.py   that remix (remixes/test/<name>/ and remixes/community/<name>/ too); QUICK, a
                            user remix other than octabam whose change only adds or removes modules:
                            its floor and those modules' gates (MODULES)
  tools/, scripts/          by DEPENDENCY: the Python imports (`from remix
                            import`, `import send_probe`) and the
                            `tools/x/y.py` path strings in every tools/ file
                            are a graph; a changed file reaches the gates
                            that transitively depend on it --
                              the build (build_bus.py, cycle_count.py, dsp/)
                                -> refhash, identity (then the changed remixes'
                                   checks), the runner tests, check-shared once
                                   for the cover
                              a gate of the SHARED half (the verify-shared
                              recipe: selftest, slots, replaces, docs,
                              label_fmt, the knob census; a manifest gate
                              with remix_arg=False)
                                -> make check-shared once (for the cover) / its owners
                              a gate of the PER-REMIX half (the verify-remix
                              recipe: dirty-state, init-regs, dram-boot, labels,
                              mode-names, hidden, menu, set, usb)
                                -> make check-remix for the cover
                              a manifest gate with remix_arg=True
                                -> make check-remix for its owners' remixes
                                   (once=True: the shared half, scoped);
                                   a verifier under tools/verify/ (or a
                                   helper only gates use) runs its own gate
                                   jobs alone (GATES=, check_shards --gates;
                                   MODULE_GATES_ONLY= in the shared half)
                              the acceptance machinery (acceptance.py,
                              module_gates.py, stress_project.py, pressure.py)
                                -> the runner tests, the cover, accept for the cover
                              a file no gate depends on (bcr2000.py, a render
                              tool a `make render*` target runs)
                                -> nothing, and the note says so
                            tools/emu/ (the port) is the cover's per-remix
                            half plus ci-emu and emu-cf; tools/harness/dsp_host,
                            tools/patches, setup.sh, vendor.sh are ci-dsp
                            plus the cover (identity cannot see a toolchain
                            change: both trees build with the same binary)
  Makefile                  by TARGET: the targets whose recipe or
                            prerequisites changed against the base --
                            the check graph (bus, cycles, verify*, check*)
                            reaches identity, the cover and make ci; the
                            runner's targets (accept, reach, check-remixes,
                            test-acceptance) the runner tests; the ci
                            targets make ci; any other target nothing; a
                            changed variable or define, identity + the cover
  docs/, *.md               verify_docs
  .github/                  make ci
  anything else             the cover, named unclassified

It refuses a tree that is not rebased onto the base (the base must be an
ancestor of HEAD): gates run before a rebase are not a result (PR #396).
CI plans with `--json` and runs each unit of its `matrix` with `--run --only
NAME` on a runner of its own (the `gates` jobs fetch the 1.40C into the runner
each run); for pushes to main and every pull request.

Two or more remixes to check are printed as one `make check-shared
REMIXES="..."` (once) and a `make check-remix REMIX=<r>` each; one remix
alone stays `make check`. `make accept` runs both halves itself (the shared
half once for every remix it is given), so with STRESS_SOURCE set a remix
that reaches accept has no separate check line and the accept remixes are
one `make accept REMIXES="..."`; without it the check lines stay and the
accept line is listed as blocked. `--run --jobs N` runs the check-remix
lines through `check_shards.py`, N worktrees at a time; a lone `make check`
becomes its shared half and one remix split by gate. Each command run in
this tree holds a machine gate slot (slots.py); check_shards takes one per
job and skips a job whose pass is cached (gate_cache.py, `--no-cache`).
`--run` starts the `check-shared` line and the `check_shards` line together: the
shards build in their own worktrees and the shared half in this one.
"""
import argparse
import ast
import concurrent.futures as cf
import contextlib
import hashlib
import shutil
import json
import os
import pathlib
import re
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/verify"))
import slots  # noqa: E402
import check_shards  # noqa: E402
import gate_ledger  # noqa: E402

# One command per gate; the order is the order they run in.
OVERLAP = ("test-acceptance", "refhash", "verify-bus", "check-shared")
BUILDS = ("refhash", "verify-bus", "check-shared")


def is_shards(item):
    return item[0] == "check-remix" and "check_shards.py" in item[1]


ORDER = ("verify_docs", "selftest", "test-acceptance", "ci-dsp", "ci-emu", "emu-cf", "emu-get", "refhash", "verify-bus", "identity", "check-shared", "check", "check-remix", "accept", "ci")

# The build: a change here is every remix, both halves, and refhash proves
# the artifacts identical. dsp/ holds the sources build_bus assembles.
BUILD_ROOTS = ("tools/build/build_bus.py", "tools/build/cycle_count.py")
# The acceptance runner and what it drives: the runner tests, then accept
# for every remix (which runs both halves of every check itself).
ACCEPTANCE = ("tools/verify/acceptance.py", "tools/verify/module_gates.py",
              "tools/harness/stress_project.py", "tools/harness/pressure.py")
CLASSIFIER = ("tools/verify/reach.py",)
# What plans and runs the gate jobs: a file they depend on is no verifier, whatever else imports it.
RUNNER = ("tools/verify/check_shards.py", "tools/verify/gate_cache.py")
# The bus's bit-identity gate, and the remix whose modules reach it.
BUS_GATE = "tools/verify/verify_bus.py"
BUS_REMIX = "bus"


# The golden master: QUICK checks this remix for every module it carries and
# takes it as the floor (the cover stands in when it does not exist).
DEFAULT_REMIX = "octabam"


def bus_modules():
    """The module keys of remix `bus` (the gate's subject)."""
    sys.path.insert(0, str(ROOT / "tools"))
    from remix import registry
    return set(registry.remix(BUS_REMIX).modules)
# QUICK runs every command at nice 10: the performance cores, below the
# desktop; the shards are the gate slots free at the start, so the run takes
# part of the machine, not all of it.
# (Background QoS, taskpolicy -b, moved it onto the efficiency cores and was
# several times slower: 28-29 Sep 2026.) FULL runs at nice 0.
BACKGROUND = "nice -n 10" if shutil.which("nice") else ""
# Makefile targets by what a change to them reaches.
MAKE_CHECK = {"bus", "cycles", "verify", "verify-shared", "verify-remix", "check", "check-shared", "check-remix",
              "need-remix", "os", "recon"}
MAKE_RUNNER = {"accept", "test-acceptance", "reach", "check-remixes"}
MAKE_CI = {"ci", "ci-dsp", "ci-emu", "emu-cf", "check-asm"}


def cmd_check(remix):
    return ("check", f"make check REMIX={remix}")


def cmd_check_remix(remix, modules=None, gates=None):
    """A remix's per-remix half; with `modules` (a module change), its floor
    and the module gates of what those modules reach (12 Oct 2026); with
    `gates` (gate scripts a change edited, route_tool), those scripts' gate
    jobs: alone, nothing else of the half (19 Dec 2026). A line with GATES
    runs through check_shards (--gates), never as `make check-remix`."""
    line = f"make check-remix REMIX={remix}"
    if modules:
        line += f' MODULES="{",".join(sorted(set(modules)))}"'
    if gates:
        line += f' GATES="{",".join(sorted(set(gates)))}"'
    return ("check-remix", line)


def remix_gates(command):
    """A check-remix line's GATES, or None."""
    return command.split('GATES="')[1].split('"')[0].split(",") if 'GATES="' in command else None


def remix_scope(command):
    """A check-remix line's (modules, gates); both None for the whole half."""
    modules = command.split(' MODULES="')[1].split('"')[0].split(",") if ' MODULES="' in command else None
    return modules, remix_gates(command)


def merge_scopes(scopes):
    """One (modules, gates) for several check-remix scopes: (None, None), the whole half, when any is whole; else
    the union of each."""
    if any(m is None and g is None for m, g in scopes):
        return None, None
    modules = sorted({k for m, _ in scopes for k in (m or ())})
    gates = sorted({x for _, g in scopes for x in (g or ())})
    return modules or None, gates or None


def shards_line(command):
    """A check_shards line's (remixes, modules or None); --only-jobs and
    --skip-jobs (a unit's share of one remix, entries()) are not read."""
    import shlex
    words = shlex.split(command.split("check_shards.py", 1)[1])
    remixes, modules, i = [], None, 0
    while i < len(words):
        if words[i] in ("--jobs", "--modules", "--gates", "--only-jobs", "--skip-jobs"):
            if words[i] == "--modules":
                modules = words[i + 1].split(",")
            i += 2
            continue
        remixes.append(words[i]); i += 1
    return remixes, modules


def shards_gates(command):
    """A check_shards line's --gates, or None."""
    import shlex
    words = shlex.split(command.split("check_shards.py", 1)[1])
    return words[words.index("--gates") + 1].split(",") if "--gates" in words else None


def cmd_check_shared(remixes, modules=None, gates=None):
    """The shared half once for `remixes`; with `modules`, only those
    modules' shared gates (MODULES: a module change, 11 Oct 2026); with
    `gates` (gate scripts a change edited, route_tool), only those module
    gates, and not the rest of the half (19 Dec 2026)."""
    line = f'make check-shared REMIXES="{" ".join(sorted(remixes))}"'
    if modules:
        line += f' MODULES="{",".join(sorted(set(modules)))}"'
    if gates:
        line += SHARED_GATES + ",".join(sorted(set(gates)))
    return ("check-shared", line)


# A check-shared line cut to named module gates: the module half only, those scripts (the Makefile's own switches).
SHARED_GATES = " SHARED_PART=modules MODULE_GATES_ONLY="


def shared_modules(command):
    """A check-shared line's MODULES, or None for the whole shared half."""
    return command.split('MODULES="')[1].split('"')[0].split(",") if 'MODULES="' in command else None


def shared_gates(command):
    """A check-shared line's named module gates (cmd_check_shared's `gates`), or None."""
    return command.split(SHARED_GATES)[1].split()[0].split(",") if SHARED_GATES in command else None


def shared_runs(whole, gated, keys_of=None):
    """Whether the shared line `whole` (no named gates) runs the gate of the line `gated` (one script, MODULES its
    owners, REMIXES carriers of them): module_gates --shared runs the gates of every module of its remixes that is in
    its MODULES, so it does when one owner is both: every owner in MODULES (or none named) and every carrier among
    the remixes, or with `keys_of` (remix -> module keys) one owner in MODULES that one of the remixes carries."""
    remixes, modules = set(shared_remixes(whole)), shared_modules(whole)
    owners = set(shared_modules(gated) or ())
    if not owners:
        return False
    if set(shared_remixes(gated)) <= remixes and (modules is None or owners <= set(modules)):
        return True
    # keys_of names the remixes in play only (a test remix carries nothing there): the rule above is for those
    carried = {k for r in remixes for k in keys_of(r)} if keys_of and modules is not None else set()
    return bool(owners & set(modules or ()) & carried)


def shared_base(command):
    """A check-shared line without its named module gates."""
    return command.split(SHARED_GATES)[0]


def cmd_accept(remix):
    return ("accept", f"make accept REMIX={remix} STRESS_SOURCE=${{STRESS_SOURCE}}")


def accept_remix(command):
    return command.split("REMIX=")[1].split()[0]


def shared_remixes(command):
    return command.split('REMIXES="')[1].split('"')[0].split()


CMD = {
    "verify_docs": ("verify_docs", "python3 tools/verify/verify_docs.py"),
    "selftest": ("selftest", "python3 tools/remix/selftest.py"),
    "test-acceptance": ("test-acceptance", "make test-acceptance"),
    "ci-dsp": ("ci-dsp", "make ci-dsp"),
    "ci-emu": ("ci-emu", "make ci-emu"),
    "emu-cf": ("emu-cf", "make emu-cf"),
    "emu-get": ("emu-get", "make emu-get"),
    "refhash": ("refhash", "scripts/refhash.sh check"),
    # Names the remixes whose IMAGE the change moved; --run then checks
    # those (dry mode says so). scripts/refhash.sh pins the build FLAGS of
    # one layout, this pins the 27 remixes: together they replace "every
    # remix" for a build change.
    "identity": ("identity", "python3 tools/verify/image_identity.py --base ${BASE}"),
    # The bus's audio bit-identity: the DEV hatch of remix `bus` built from
    # the merge-base and from this tree, every case rendered on both
    # (tools/verify/verify_bus.py). A change to the build, the DSP
    # toolchain, a module of `bus` or the gate itself reaches it.
    "verify-bus": ("verify-bus", "python3 tools/verify/verify_bus.py --base ${BASE}"),
    "ci": ("ci", "make ci"),
}

# ---- the dependency graph over tools/ ------------------------------------

IMPORT = re.compile(r"^\s*(?:from\s+([A-Za-z_][\w.]*)\s+import\s+([\w, ]+)|import\s+([A-Za-z_][\w.]*))", re.M)
PATHREF = re.compile(r"\b((?:tools|scripts|dsp)/[A-Za-z0-9_./-]+\.[A-Za-z0-9]+)\b")
# A path string is a dependency when the code RUNS or READS it: an argument
# of one of these calls (an argv list inside subprocess.run counts), or a
# `ROOT / "tools/x/y.py"`. A path in a comment, a docstring, a message or a
# build-report hint is prose (build_bus.py names render_reverb.py and
# verify_delay.py in hints, and every remix "depended" on both).
RUNS_OR_READS = {"run", "Popen", "check_output", "check_call", "call", "open", "Path", "PurePath",
                 "read_text", "read_bytes", "exists", "is_file", "glob", "rglob", "joinpath", "execv", "execvp"}


def path_refs(text):
    """The repo paths a Python source runs or reads (see RUNS_OR_READS)."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return set()
    parents = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[child] = node
    out = set()
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        refs = PATHREF.findall(node.value)
        if not refs:
            continue
        p = parents.get(node)
        while p is not None and not isinstance(p, ast.stmt):
            if isinstance(p, ast.BinOp) and isinstance(p.op, ast.Div):
                out.update(refs); break
            if isinstance(p, ast.Call):
                f = p.func
                name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
                if name in RUNS_OR_READS:
                    out.update(refs); break
            p = parents.get(p)
    return out


def resolve_import(module, names, exists):
    """The repo files an import statement names, by toolpath's rules: the
    `remix` package under tools/, every group directory by bare name."""
    out = set()
    parts = module.split(".")
    base = "tools/" + "/".join(parts)
    if exists(base + ".py"):
        out.add(base + ".py")
    if exists(base + "/__init__.py"):
        out.add(base + "/__init__.py")
    for n in names:                     # `from hw import ot_bank`: tools/hw has no __init__
        if exists(f"{base}/{n}.py"):
            out.add(f"{base}/{n}.py")
    if len(parts) == 1:
        for g in ("build", "harness", "emu", "hw", "verify"):
            if exists(f"tools/{g}/{module}.py"):
                out.add(f"tools/{g}/{module}.py")
    return out


def scan_deps(root=ROOT):
    """{file: set(files it imports or names by path)} over tools/**/*.py and
    scripts/*.sh; a submodule's files are not ours."""
    files = [p for p in root.glob("tools/**/*.py") if "upstream" not in p.parts]
    files += list(root.glob("scripts/*.sh"))
    rel = lambda p: p.relative_to(root).as_posix()
    known = {rel(p) for p in files}
    exists = lambda path: path in known or (root / path).is_file()
    deps = {}
    for p in files:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        d = set()
        if p.suffix == ".py":
            for m in IMPORT.finditer(text):
                if m.group(1):
                    d |= resolve_import(m.group(1), [n.strip().split(" as ")[0] for n in m.group(2).split(",")], exists)
                else:
                    d |= resolve_import(m.group(3), [], exists)
        refs = path_refs(text) if p.suffix == ".py" else {
            r for line in text.splitlines() if not line.lstrip().startswith("#") for r in PATHREF.findall(line)}
        for ref in refs:
            if exists(ref):
                d.add(ref)
        d.discard(rel(p))
        deps[rel(p)] = d
    return deps


def makefile_targets(text):
    """{target: its prerequisites + recipe text}, {variable: its line},
    {define: its body} from a Makefile's text; comments, blanks and .PHONY
    lines are not a change."""
    targets, variables, defines = {}, {}, {}
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^define\s+(\S+)", line)
        if m:
            body = []
            i += 1
            while i < len(lines) and not lines[i].startswith("endef"):
                body.append(lines[i]); i += 1
            defines[m.group(1)] = "\n".join(body)
            i += 1
            continue
        m = re.match(r"^([A-Za-z_][\w-]*)\s*[?:+]?=(.*)$", line)
        if m:
            variables[m.group(1)] = line.strip()
            i += 1
            continue
        m = re.match(r"^([A-Za-z0-9_.-]+):(?!=)(.*)$", line)
        if m and not line.startswith((".PHONY", "\t")):
            recipe = [m.group(2).split("##")[0].strip()]
            i += 1
            while i < len(lines) and lines[i].startswith("\t"):
                recipe.append(lines[i].strip()); i += 1
            targets[m.group(1)] = "\n".join(recipe)
            continue
        i += 1
    return targets, variables, defines


def makefile_changes(base_text, head_text):
    """(changed targets, changed variables or defines) between two Makefiles."""
    bt, bv, bd = makefile_targets(base_text or "")
    ht, hv, hd = makefile_targets(head_text or "")
    targets = sorted(k for k in set(bt) | set(ht) if bt.get(k) != ht.get(k))
    other = sorted(k for k in set(bv) | set(hv) if bv.get(k) != hv.get(k))
    other += sorted(k for k in set(bd) | set(hd) if bd.get(k) != hd.get(k))
    return targets, other


def recipe_scripts(make_text, target):
    m = re.search(r"^%s:([^\n]*)\n((?:\t[^\n]*\n)*)" % re.escape(target), make_text, re.M)
    if not m:
        return set()
    scripts = set(re.findall(r"tools/\S+\.py", m.group(2)))
    # Card-retention wrappers delegate to the serial implementation recipe.
    if re.search(r"\$\(MAKE\)[^\n]*\b" + re.escape(target + "-impl") + r"(?:\s|$)", m.group(2)):
        scripts |= recipe_scripts(make_text, target + "-impl")
    # An implementation recipe cut into halves lists them as prerequisites
    # (verify-shared-impl: verify-shared-rest-impl verify-shared-modules-impl).
    if target.endswith("-impl"):
        for half in re.findall(r"\b%s-[\w-]+-impl\b" % re.escape(target[:-len("-impl")]), m.group(1)):
            scripts |= recipe_scripts(make_text, half)
    return scripts


def variant_gates(m):
    """Every gate the module declares, in every build variant: a variant
    (schema.Module.variant) can name gates the unbound module does not
    carry (USB's verify_usb_post and verify_usb_align, by output combo). Until
    12 Oct 2026 a change to such a gate reached nothing. Each Apply.BUILD
    Option takes every label and a Binary 0 and 1; any other kind keeps
    its default. A combination the variant refuses (the build refuses it
    too) runs in no remix and has no gates of its own."""
    import itertools
    from remix.schema import Apply, Binary, Option
    gates = list(getattr(m, "gates", ()))
    if getattr(m, "variant", None) is None:
        return gates
    axes = []
    for st in m.settings:
        if st.apply is not Apply.BUILD:
            continue
        if isinstance(st.kind, Option):
            axes.append([(st.name, label) for label in st.kind.labels])
        elif isinstance(st.kind, Binary):
            axes.append([(st.name, 0), (st.name, 1)])
        else:
            axes.append([(st.name, st.default)])
    for combo in itertools.product(*axes):
        try:
            bound = m.bind(dict(combo))
        except ValueError:
            continue
        for g in bound.gates:
            if g not in gates:
                gates.append(g)
    return gates


class Context:
    """What the classifier needs from the registry and the tree, so tests
    can fake it."""

    def __init__(self, module_key, remixes_of, gate_owners, remixes, exists=None, deps=None,
                 shared_scripts=(), remix_scripts=(), gate_shared=None, make_base=None, make_head=None,
                 all_remixes=False, read=None, read_base=None, quick=False, test_remixes=(),
                 test_carriers=None, include_tests=True, gate_once=None, gate_remixes=None, outside=None):
        self.module_key = module_key        # module directory -> key
        self.remixes_of = remixes_of        # key -> sorted remix names carrying it
        self.gate_owners = gate_owners      # verifier path -> keys whose manifests name it
        self.remixes = remixes              # every remix
        # The floor, since nothing is the default remix: every remix with
        # --all, else the cover -- the fewest remixes that between them carry
        # every module, so every module's gates and every kind of per-remix
        # gate run at least once (28 Sep 2026; 9 of 27 that day).
        self.quick = quick
        self.test_remixes = set(test_remixes)
        self.include_tests = include_tests
        self.test_carriers = test_carriers or {}   # key -> test remixes carrying it (when they are left out)
        self.floor = list(remixes) if all_remixes else self.cover()
        if quick and not all_remixes and DEFAULT_REMIX in remixes:
            self.floor = [DEFAULT_REMIX]
        elif quick and not all_remixes and self.floor:
            # QUICK: the one cover remix carrying the most modules stands for
            # the cover (FULL=1 runs the cover)
            self.floor = [max(self.floor, key=lambda r: (self._modules_of().get(r, 0), r))]
        self.exists = exists or (lambda path: (ROOT / path).exists())
        self.deps = deps or {}              # file -> files it depends on
        self.shared_scripts = set(shared_scripts) - set(ACCEPTANCE)   # the verify-shared recipe's
        self.remix_scripts = set(remix_scripts) - set(ACCEPTANCE)     # the verify-remix recipe's
        self.gate_shared = gate_shared or {}   # manifest gate script -> True when remix_arg=False
        self.gate_once = gate_once or {}       # manifest gate script -> True when once=True
        self.gate_remixes = gate_remixes or {}   # a variant-only gate -> the remixes whose bound module carries it
        self.make_base, self.make_head = make_base, make_head
        self.read = read or (lambda path: (ROOT / path).read_text() if (ROOT / path).is_file() else None)
        self.read_base = read_base or (lambda path: None)   # the file at the base commit, or None
        # {file: text} of the Python outside the tools/ graph that may import a verifier's helper (a module's own
        # gate scripts: modules/drummer/verify.py imports tools/verify/gatekit.py); None, none
        self.outside = outside or {}
        self._outside_deps = None
        self._dependents = None

    def keys_of(self, remix):
        """The module keys `remix` carries."""
        return {k for k, names in self.remixes_of.items() if remix in names}

    def _modules_of(self):
        n = {}
        for carriers in (self.remixes_of, self.test_carriers):
            for names in carriers.values():
                for r in names:
                    n[r] = n.get(r, 0) + 1
        return n

    def carriers(self, remixes):
        """The remixes a module change checks: all of them (FULL), or
        (quick) the default remix when it carries the module, else the
        user-facing ones, else the smallest test remix."""
        if not self.quick or len(remixes) <= 1:
            return remixes
        if DEFAULT_REMIX in remixes:
            return [DEFAULT_REMIX]
        user = [r for r in remixes if r not in self.test_remixes]
        if user:
            return user
        count = self._modules_of()
        return [min(remixes, key=lambda r: (count.get(r, 0), r))]

    def selection_scope(self, name, path):
        """The sorted module keys to scope `name`'s check to when its remix.py (path) changed only by adding or
        removing modules (QUICK, a user remix other than the default), else None: the whole remix. The default
        remix carries the test load; another user remix runs its floor and the gates of what its selection
        changed, which is where it differs."""
        if not self.quick or name == DEFAULT_REMIX or name in self.test_remixes:
            return None
        if name not in self.remixes or DEFAULT_REMIX not in self.remixes:
            return None
        keys = remix_selection_change(self.read_base(path), self.read(path))
        return sorted(keys) if keys else None

    def differing(self, gates):
        """`gates` with the scoped per-remix line of each user remix other than the default cut to where that remix
        differs from it (QUICK): the named modules, and the couplings the default remix does not carry in the same
        variants (module_gates.reached). The default remix's check stands for the pairs it has. The keys are written
        `=KEY`, so the runner follows no coupling again. A line for the default remix, a test remix, a whole half or
        named gates alone is unchanged."""
        if not self.quick or DEFAULT_REMIX not in self.remixes:
            return gates
        out = []
        for kind, command in gates:
            if kind == "check-remix":
                name, (modules, scripts) = accept_remix(command), remix_scope(command)
                if modules and name != DEFAULT_REMIX and name in self.remixes and name not in self.test_remixes:
                    keys = sorted("=" + k for k in self.reached_beyond(name, modules))
                    kind, command = cmd_check_remix(name, keys or modules, scripts)
            out.append((kind, command))
        return out

    @staticmethod
    def reached_beyond(name, modules):
        """The module keys a change to `modules` reaches on remix `name` beyond the default remix's own check; none for
        a remix the registry does not know (a fixture's)."""
        sys.path.insert(0, str(ROOT / "tools"))
        import toolpath  # noqa: F401,E402
        from remix import registry  # noqa: E402
        import module_gates  # noqa: E402
        try:
            selected, default = (registry.selected(registry.remix(r)) for r in (name, DEFAULT_REMIX))
        except (KeyError, ValueError, FileNotFoundError, SystemExit):
            return set()
        return module_gates.reached(set(modules), selected, default)

    def cover(self):
        """Greedy set cover of the modules by the remixes: the remix adding
        the most uncovered modules first (ties by name), until every module
        some remix carries is covered."""
        modules_of = {}
        for key, names in self.remixes_of.items():
            for n in names:
                modules_of.setdefault(n, set()).add(key)
        left = set().union(*modules_of.values()) if modules_of else set()
        picked = []
        while left:
            name = min(modules_of, key=lambda n: (-len(modules_of[n] & left), n))
            if not modules_of[name] & left:
                break
            picked.append(name)
            left -= modules_of[name]
        return sorted(picked)

    def floor_note(self):
        return ("every remix" if len(self.floor) == len(self.remixes)
                else f"the cover ({len(self.floor)} of {len(self.remixes)} remixes)")

    def every(self):
        """The floor, both halves (plan() folds these into one check-shared
        and a check-remix each)."""
        return [cmd_check(r) for r in self.floor]

    def every_remix(self):
        return [cmd_check_remix(r) for r in self.floor]

    def identity(self):
        """`make identity` over the remixes in play (the test remixes left out
        unless TESTS=1)."""
        kind, cmd = CMD["identity"]
        if self.include_tests:
            return (kind, cmd)
        return (kind, cmd + " --remixes " + " ".join(sorted(self.remixes)))

    def build_change(self):
        """A change to the build: refhash (the flag matrix), identity (the
        remixes whose image moved, checked by --run), the shared half once
        for the floor."""
        if self.quick:
            # QUICK: refhash pins the build's flag matrix; `make identity`
            # (every remix built twice) is FULL=1's
            return [CMD["refhash"], CMD["verify-bus"], CMD["test-acceptance"], cmd_check_shared(self.floor)]
        return [CMD["refhash"], CMD["verify-bus"], self.identity(), CMD["test-acceptance"],
                cmd_check_shared(self.floor)]

    def used_outside(self, path):
        """The files outside the tools/ graph (self.outside) that import `path` or run or read it (path_refs, as
        scan_deps counts them): dependents scan_deps cannot see."""
        if self._outside_deps is None:
            self._outside_deps = {}
            for f, text in self.outside.items():
                d = set(path_refs(text))
                for m in IMPORT.finditer(text):
                    names = ([m.group(1)] + [x.strip().split(" as ")[0] for x in m.group(2).split(",")]
                             if m.group(1) else [m.group(3)])
                    d |= {n.rsplit(".", 1)[-1] for n in names}
                self._outside_deps[f] = d
        seen, todo = set(), [path]
        while todo:          # transitively: a module's helper that imports it, and what imports that helper
            p = todo.pop()
            stem = pathlib.PurePosixPath(p).stem
            for f, d in self._outside_deps.items():
                if f not in seen and (p in d or stem in d) and pathlib.PurePosixPath(f).name != "manifest.py":
                    seen.add(f); todo.append(f)
        return sorted(seen)

    def runs_outside(self, f):
        """Whether CI can run the outside file `f`: a gate script, or a file whose name another outside file (a
        manifest, a gate, a helper) spells anywhere, prose included; under a probes/ directory, one a gate names.
        A file nothing names (a one-off script) is run by hand, never by a gate."""
        if f in self.gate_owners:
            return True
        name = pathlib.PurePosixPath(f).name
        word = re.compile(rf"\b{re.escape(name[:-3])}\b")
        named = [g for g, text in self.outside.items() if g != f and (name in text or word.search(text))]
        if "probes" in pathlib.PurePosixPath(f).parts:
            # a module's probes/ (lazy-chop's) name one another; a gate is what would run one
            return any(g in self.gate_owners for g in named)
        return bool(named)

    def dependents(self, path):
        """Every file that depends on `path`, transitively."""
        if self._dependents is None:
            rev = {}
            for f, ds in self.deps.items():
                for d in ds:
                    rev.setdefault(d, set()).add(f)
            self._dependents = rev
        seen, todo = set(), [path]
        while todo:
            p = todo.pop()
            for f in self._dependents.get(p, ()):
                if f not in seen:
                    seen.add(f); todo.append(f)
        return seen

    @classmethod
    def from_registry(cls, base=None, all_remixes=False, quick=False, include_tests=False):
        from remix import registry
        mods = registry.modules()
        module_key = {m.name: m.key for m in mods.values()}
        # The remixes in play: remixes/ only, unless TESTS=1 (the one-module
        # remixes under remixes/test/ are left out of every list, 30 Sep 2026;
        # so are contributors' own under remixes/community/, 16 Nov 2026: a
        # module change would otherwise check every whole image they keep)
        tests = [n for n in registry.remix_names() if registry.is_test(n) or registry.is_community(n)]
        names = [n for n in registry.remix_names() if include_tests or n not in tests]
        remixes_of = {k: [] for k in mods}
        test_carriers = {}
        for name in registry.remix_names():
            for k in registry.remix(name).modules:
                if name in names:
                    remixes_of.setdefault(k, []).append(name)
                else:
                    test_carriers.setdefault(k, []).append(name)
        gate_owners, gate_shared, gate_once = {}, {}, {}
        plain = {g.script for m in mods.values() for g in getattr(m, "gates", ())}
        def add_gate(key, g):
            owners = gate_owners.setdefault(g.script, [])
            if key not in owners:
                owners.append(key)
            gate_shared[g.script] = (gate_shared.get(g.script, True) and not g.remix_arg
                                     and g.stage == "isolated")
            gate_once[g.script] = gate_once.get(g.script, False) or getattr(g, "once", False)

        for m in mods.values():
            for g in variant_gates(m):
                add_gate(m.key, g)
        # Both build variants and selection callbacks can add gates. Discover
        # the latter from actual bound selections, then route each optional
        # gate only to remixes that install it (including test-only clients).
        gate_remixes = {}
        test_gates = {}
        for name in registry.remix_names():
            r = registry.remix(name)
            b = registry.bound(r)
            for k in r.modules:
                for g in getattr(b[k], "gates", ()):
                    add_gate(k, g)
                    if g.script not in plain:
                        gate_remixes.setdefault(g.script, set()).add(name)
                    elif registry.is_test(name):
                        test_gates.setdefault(g.script, set()).add(name)
        # A verifier edit needs a carrier even when only test remixes install
        # the gate. Use the bound selections so a disabled gate cannot win.
        for script, carriers in test_gates.items():
            if not any(remixes_of.get(k) for k in gate_owners[script]):
                gate_remixes[script] = carriers
        make_head = (ROOT / "Makefile").read_text()
        make_base = None

        def read_base(path):
            if not base:
                return None
            r = subprocess.run(["git", "show", f"{base}:{path}"], cwd=ROOT, capture_output=True, text=True)
            return r.stdout if r.returncode == 0 else None
        make_base = read_base("Makefile")
        return cls(module_key, {k: sorted(v) for k, v in remixes_of.items()}, gate_owners,
                   names, deps=scan_deps(),
                   shared_scripts=recipe_scripts(make_head, "verify-shared"),
                   remix_scripts=recipe_scripts(make_head, "verify-remix"),
                   gate_shared=gate_shared, make_base=make_base, make_head=make_head,
                   all_remixes=all_remixes, read_base=read_base, quick=quick,
                   test_remixes=tests, test_carriers=test_carriers, include_tests=include_tests,
                   gate_once=gate_once, gate_remixes=gate_remixes, outside=outside_python())


def outside_python(root=ROOT):
    """{path: text} of the Python under modules/ and remixes/ (not a submodule's): scan_deps reads tools/ only. The
    manifests are in it for what they name (Context.runs_outside); a manifest's gate is gate_owners, not a dependent."""
    out = {}
    for top in ("modules", "remixes"):
        for p in (root / top).glob("**/*.py"):
            if "upstream" in p.parts:
                continue
            try:
                out[p.relative_to(root).as_posix()] = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
    return out


def route_tool(path, ctx):
    """A tools/ or scripts/ file: the gates that depend on it."""
    if path == "tools/remix/official.py":
        # A shared selection edit can change every official image without touching a remix.py.
        names = sorted(set(ctx.remixes) - set(ctx.test_remixes))
        return [gate for name in names for gate in (cmd_check(name), cmd_accept(name))], "shared ColdFire selection"
    if path.startswith("dsp/") or path in BUILD_ROOTS:
        return ctx.build_change(), f"the build: refhash the flag matrix, identity the remixes whose image moved (their checks follow), the shared half once for {ctx.floor_note()}"
    if path in CLASSIFIER or path.startswith("tools/verify/tests/"):
        return [CMD["test-acceptance"]], "the classifier and its tests: their own tests are the gate"
    if path in ACCEPTANCE:
        return [CMD["test-acceptance"]] + ctx.every() + [cmd_accept(r) for r in ctx.floor], f"the acceptance machinery: {ctx.floor_note()}"
    if path.startswith("tools/emu/ot_emu/"):
        return [CMD["ci-emu"], CMD["emu-cf"]] + ctx.every_remix(), f"the ColdFire port: the per-remix half of {ctx.floor_note()} (the set gates need OT_PROJECT)"
    if path.startswith("tools/harness/dsp_host/"):
        # Harness sources only: they are not linked into any remix image.
        return [CMD["ci-dsp"], CMD["verify-bus"]], ("the DSP harness (scripts/setup.sh; an isolated-tree build for "
                                                    "dsp_host changes, AGENTS.md); verify-bus")
    if path.startswith("tools/patches/") or path in ("scripts/setup.sh", "scripts/vendor.sh"):
        return [CMD["ci-dsp"], CMD["verify-bus"]] + ctx.every(), f"the DSP toolchain: rebuild it first (scripts/setup.sh; a dsp_host change in an isolated tree, AGENTS.md); {ctx.floor_note()}"
    if path == "scripts/refhash.sh":
        return [CMD["refhash"]], ""
    users = ctx.dependents(path) | {path}
    gates, notes = [], []
    if users & set(BUILD_ROOTS):
        return ctx.build_change(), f"the build depends on it: refhash, identity (the remixes whose image moved are checked), the shared half once for {ctx.floor_note()}"
    if users & set(ACCEPTANCE):
        gates += [CMD["test-acceptance"]] + ctx.every() + [cmd_accept(r) for r in ctx.floor]
        notes.append(f"the acceptance machinery depends on it: {ctx.floor_note()}")
    if users & set(CLASSIFIER):
        gates.append(CMD["test-acceptance"])
    if BUS_GATE in users:
        gates.append(CMD["verify-bus"])
        notes.append("the bus's bit-identity gate depends on it")
    if path == "tools/remix/selftest.py" and (users & ctx.shared_scripts) == {path}:
        gates.append(CMD["selftest"])
        notes.append("the registry selftest")
    elif users & ctx.shared_scripts:
        # once; REMIXES only picks the module union for the isolated gates,
        # and the floor's union is every module
        gates.append(cmd_check_shared(ctx.floor))
        notes.append("a gate of the shared half: " + ", ".join(sorted(pathlib.PurePosixPath(u).stem for u in users & ctx.shared_scripts)))
    if users & ctx.remix_scripts:
        gates += ctx.every_remix()
        notes.append(f"a gate of the per-remix half, run for {ctx.floor_note()}: " + ", ".join(sorted(pathlib.PurePosixPath(u).stem for u in users & ctx.remix_scripts)))
    # A verifier, or a helper only verifiers use: the image and every other gate are what they were on the base, so
    # the gates it reaches run alone, without the remix's floor or the rest of the shared half (19 Dec 2026; until
    # then an edit to verify_chords.py ran 73 units on octabam for its one job). Only under tools/verify/: a file
    # the build, the recipes, the runner, the port or a project generator depends on keeps the whole scope.
    # A module's own Python is outside the graph. A gate script there that imports the file (DRUMMER's gates import
    # gatekit.py) is reached like the others; a file there that something else runs (a module's helper) is a
    # dependent no plan can follow, so the gates keep their owners' scope. One nothing names (a probe) runs by hand.
    # In the tools/ graph the same holds: a dependent outside tools/verify/ that is no gate (ot_fresh.py, which makes
    # the project every project unit loads, imports verify_kits.py) keeps the scope.
    outside = {f for u in users for f in ctx.used_outside(u) if ctx.runs_outside(f)}
    alone = path.startswith("tools/verify/") and not users & (
        set(BUILD_ROOTS) | set(ACCEPTANCE) | set(CLASSIFIER) | set(RUNNER) | {BUS_GATE}
        | ctx.shared_scripts | ctx.remix_scripts) and outside <= set(ctx.gate_owners) and all(
        u.startswith("tools/verify/") or u in ctx.gate_owners for u in users)
    if alone:
        users = users | outside
    for script in sorted(users & set(ctx.gate_owners)):
        owners = ctx.gate_owners[script]
        if script in ctx.gate_remixes:
            remixes = sorted(ctx.carriers(sorted(ctx.gate_remixes[script])))
        else:
            remixes = sorted({r for k in owners for r in ctx.carriers(ctx.remixes_of.get(k, []))})
        if not remixes:
            continue
        scope = dict(gates=[script]) if alone else dict(modules=owners)
        if ctx.gate_shared.get(script) or ctx.gate_once.get(script):
            # remix_arg=False or once=True: run by the shared half
            gates.append(cmd_check_shared(remixes, owners, [script] if alone else None))
            # The shared half has no project, so a gate that needs one SKIPs there and its split unit
            # (SPLIT_EXTRA_UNITS) is where it runs: plan the remix's line too, scoped to the owners, as a
            # change to the owning module does. Until 13 Nov 2026 a change to verify_scenes.py planned only the
            # shared half, which printed the SKIP (sambanks/octabam#1091's own run).
            gates += [cmd_check_remix(r, **scope) for r in remixes
                      if any(script in command.split() for _, command in SPLIT_EXTRA_UNITS.get(r, {}).values())]
        else:
            gates += [cmd_check_remix(r, **scope) for r in remixes]
        notes.append(f"{pathlib.PurePosixPath(script).stem}, a gate of " + ", ".join(owners)
                     + (" (its jobs alone)" if alone else ""))
    if path.startswith("tools/verify/") and not gates and path.startswith("tools/verify/verify_"):
        notes.append("a verifier no recipe or manifest runs (its own make target)")
    if not gates and not notes:
        notes.append("no gate depends on it")
    return gates, "; ".join(notes)


def route_makefile(ctx):
    if ctx.make_base is None:
        return ctx.every() + [CMD["ci"]], f"the Makefile (no base to diff against): {ctx.floor_note()}"
    targets, other = makefile_changes(ctx.make_base, ctx.make_head)
    gates, notes = [], []
    # A variable or a check target can change what the build writes (a
    # flag default) or how a gate runs: identity names the moved images,
    # the floor runs the gates.
    if other:
        gates += ([] if ctx.quick else [ctx.identity()]) + ctx.every() + [CMD["ci"]]
        notes.append("variables or defines changed: " + ", ".join(other) + f": identity + {ctx.floor_note()}")
    check = [t for t in targets if t in MAKE_CHECK]
    if check:
        gates += ([] if ctx.quick else [ctx.identity()]) + ctx.every() + [CMD["ci"]]
        notes.append("the check graph: " + ", ".join(check) + f": identity + {ctx.floor_note()}")
    runner = [t for t in targets if t in MAKE_RUNNER]
    if runner:
        gates.append(CMD["test-acceptance"])
        notes.append("the runner's targets: " + ", ".join(runner))
    ci = [t for t in targets if t in MAKE_CI]
    if ci:
        gates.append(CMD["ci"])
        notes.append("ci targets: " + ", ".join(ci))
    rest = [t for t in targets if t not in MAKE_CHECK | MAKE_RUNNER | MAKE_CI]
    if rest:
        notes.append("targets outside the check graph: " + ", ".join(rest) + ": no gate")
    if not targets and not other:
        notes.append("no target, variable or define changed")
    return gates, "; ".join(notes)


DISPLAY_FIELDS = {"doc", "evidence", "proof", "proof_note", "author", "author_url", "category"}
DISPLAY_NAMES = {"Proof", "Evidence", "Level"}     # schema names only the display fields use


def manifest_display_only(base_src, head_src):
    """True when two manifests differ only in docstrings and the display
    fields (DISPLAY_FIELDS, on any call: Module, Param, ...). A new or
    unparsable manifest is a real change."""
    if base_src is None or head_src is None:
        return False

    def normal(src):
        tree = ast.parse(src)
        for node in ast.walk(tree):
            body = getattr(node, "body", None)
            if isinstance(body, list) and body and isinstance(body[0], ast.Expr) \
                    and isinstance(getattr(body[0], "value", None), ast.Constant) \
                    and isinstance(body[0].value.value, str):
                del body[0]
            if isinstance(node, ast.Call):
                node.keywords = [k for k in node.keywords if k.arg not in DISPLAY_FIELDS]
            if isinstance(node, ast.ImportFrom) and node.module == "remix.schema":
                node.names = [n for n in node.names if n.name not in DISPLAY_NAMES]
        return ast.dump(tree)
    try:
        return normal(base_src) == normal(head_src)
    except SyntaxError:
        return False


def remix_selection_change(base_src, head_src):
    """The module keys a remix.py change adds or removes, when that is all it changes: the two files' REMIX are
    the same but for `modules` and the display fields (DISPLAY_FIELDS, `family`). None for any other change, a new
    remix or one that does not load."""
    if base_src is None or head_src is None:
        return None
    import dataclasses
    import types
    tools = str(ROOT / "tools")
    if tools not in sys.path:
        sys.path.insert(0, tools)

    def load(src):
        ns = types.ModuleType("remix_sel_compare")
        exec(compile(src, "remix.py", "exec"), ns.__dict__)
        return ns.REMIX

    try:
        base, head = load(base_src), load(head_src)
    except Exception:  # noqa: BLE001  (a remix that does not load is a real change)
        return None
    if not dataclasses.is_dataclass(base) or type(base) is not type(head):
        return None
    skip = DISPLAY_FIELDS | {"family", "modules"}
    for f in dataclasses.fields(base):
        if f.name not in skip and getattr(base, f.name) != getattr(head, f.name):
            return None
    changed = set(base.modules) ^ set(head.modules)
    return changed or None


PORT_STAMP = "out/emu/.sources.sha256"      # written by `make emu-cf`: the digest of the sources it built


def port_sources(src):
    return sorted(p for p in src.rglob("*") if p.is_file()
                  and not {"build", "out"} & set(p.relative_to(src).parts))


def port_digest(src=None):
    """One digest over the port's sources (paths and contents)."""
    src = src or ROOT / "tools/emu/ot_emu"
    h = hashlib.sha256()
    for p in port_sources(src):
        h.update(str(p.relative_to(src)).encode()); h.update(b"\0"); h.update(p.read_bytes()); h.update(b"\0")
    return h.hexdigest()


def stamp_port(src=None, stamp=None):
    stamp = stamp or ROOT / PORT_STAMP
    stamp.parent.mkdir(parents=True, exist_ok=True)
    stamp.write_text(port_digest(src) + "\n")


def port_is_stale(exe=None, src=None, stamp=None):
    """The port binary was not built from these sources: a rebase brought
    emulator changes the root tree never rebuilt (28 Sep 2026: four false
    reds in one run; the shards rebuild theirs). With the stamp `make
    emu-cf` writes, by content; without one, by mtime -- which a fresh
    worktree checkout always fails, 50 s of rebuild for the same bytes
    (6 Oct 2026). A missing binary is stale: without it every port gate
    SKIPs and the run is green (a fresh worktree's reach passed without
    verify_kits, 11 Oct 2026)."""
    exe = exe or ROOT / "out/emu/ot_emu"
    src = src or ROOT / "tools/emu/ot_emu"
    stamp = stamp or exe.parent / pathlib.Path(PORT_STAMP).name     # beside the binary it describes
    if not src.is_dir():
        return False
    if not exe.is_file():
        return True
    if stamp.is_file():
        return stamp.read_text().strip() != port_digest(src)
    built = exe.stat().st_mtime
    return any(p.stat().st_mtime > built for p in port_sources(src))


# The steps that fetch, check out or patch vendor/ (scripts/vendor.sh) or build in
# it (vendor/dsp56300/build). In a worktree vendor/ is a symlink to the main
# checkout's, so running them rewrites every session's toolchain.
VENDOR_WRITERS = ("ci", "ci-dsp", "ci-emu")


def shared_vendor(root=None):
    """vendor/ here is another checkout's (a worktree)."""
    return ((root or ROOT) / "vendor").is_symlink()


def vendor_safe(kind, command, shared):
    """-> (the command to run or None, a note): what `reach --run` does with
    a step that writes vendor/ when vendor/ is shared. ci-emu becomes
    ci-emu-tree (the same build and tests into this tree's out/emu-ci, no
    fetch); ci-dsp and ci are left to CI, named in the output and the table."""
    if not shared or kind not in VENDOR_WRITERS:
        return command, None
    if kind == "ci-emu":
        return "make ci-emu-tree", ("vendor/ is shared with the main checkout: `make ci-emu` runs scripts/vendor.sh into it; "
                                    "running `make ci-emu-tree` (the same build and tests in this tree's out/emu-ci)")
    return None, (f"`{command}` is left to CI: it would fetch, patch and build in vendor/, which every worktree shares "
                  f"(run it from the main checkout if you need it here)")


PORT_KINDS = ("check", "check-shared", "check-remix", "accept")     # the shared half runs port gates too (verify_kits)


def classify(paths, ctx):
    """[(path, [(kind, command), ...], note)] for each changed path."""
    out = []
    for path in paths:
        parts = pathlib.PurePosixPath(path).parts
        gates, note = [], ""
        top = parts[0] if parts else ""
        if top == "modules" and len(parts) >= 2:
            d = parts[1]
            if d.startswith("_"):
                note = "template: skipped by the registry"
            elif parts[-1].endswith(".md"):
                # A module's README is rendered nowhere; the index reads the
                # manifest. Same as a remix's README.
                gates = [CMD["verify_docs"]]
            elif parts[-1] == "manifest.py" and d in ctx.module_key and \
                    manifest_display_only(ctx.read_base(path), ctx.read(path)):
                # Only the fields the README table and the remixer draw
                # changed (doc, evidence, author, author_url,
                # category, a docstring): the image, the gates and the
                # dearest settings are what they were.
                gates = [CMD["verify_docs"]]
                note = f"{ctx.module_key[d]}: display fields only"
            elif d in ctx.module_key:
                key = ctx.module_key[d]
                remixes = ctx.carriers(ctx.remixes_of.get(key, []))
                if remixes:
                    # the shared half for this module's own shared gates
                    # only; the other modules' are what they were on main
                    gates = ([cmd_check_shared(remixes, [key])] + [cmd_check_remix(r, [key]) for r in remixes]
                             + [cmd_accept(r) for r in remixes])
                    note = f"{key} -> " + ", ".join(remixes)
                elif ctx.test_carriers.get(key):
                    # No shipped remix carries it: its own gates run on its test remixes (the one-module remixes
                    # exist for this), not nothing -- a green run must not read as a checked module (#953).
                    remixes = ctx.carriers(sorted(ctx.test_carriers[key]))
                    gates = [cmd_check_shared(remixes, [key])] + [cmd_check_remix(r, [key]) for r in remixes]
                    note = f"{key} -> " + ", ".join(remixes) + " (carried only by test remixes)"
                else:
                    note = f"{key}: no remix carries it (the selftest refuses this)"
                    gates = [CMD["selftest"]]
                if key in bus_modules():
                    gates = gates + [CMD["verify-bus"]]
                    note += "; a module of remix bus: the bus's bit-identity gate"
            elif not ctx.exists(f"modules/{d}"):
                # A removed (or renamed) module: the registry no longer knows
                # it, and the remixes that carried it changed their remix.py
                # in the same diff (the selftest refuses an unknown module),
                # which routes their checks. Nothing more to run for the
                # directory itself.
                note = "removed module directory: its remixes' selections are in the diff"
            else:
                note = "unknown module directory"
                gates = ctx.every()
        elif top == "remixes" and len(parts) >= 2:
            # remixes/<name>/..., remixes/{test,community}/<name>/..., or a flat remixes/<name>.py
            sub = parts[1] in ("test", "community") and len(parts) >= 3
            name = parts[2] if sub else parts[1]
            name = name[:-3] if name.endswith(".py") else name
            rdir = "/".join(parts[:3] if sub else parts[:2])
            if parts[-1] == "README.md":
                gates = [CMD["verify_docs"]]
            elif not ctx.exists(rdir):
                # A removed remix: nothing to build. The selftest refuses a
                # module the deletion orphaned, and the index is re-rendered
                # (verify_docs).
                note = "removed remix: the selftest and the index"
                gates = [CMD["selftest"], CMD["verify_docs"]]
            elif parts[-1].endswith(".py") and \
                    manifest_display_only(ctx.read_base(path), ctx.read(path)):
                # Only the fields the index draws changed (doc, proof,
                # proof_note, a docstring): the selection and the image are
                # what they were.
                gates = [CMD["verify_docs"]]
                note = f"{name}: display fields only"
            elif name in ctx.test_remixes and not ctx.include_tests:
                note = "a test remix: not checked (TESTS=1 runs it)"
                gates = [CMD["selftest"], CMD["verify_docs"]]
            elif (keys := ctx.selection_scope(name, path)):
                # QUICK: a user remix other than the default gains or loses modules and nothing else of it changed.
                # The default remix carries the test load; this one runs its floor and the gates the changed
                # modules reach (MODULES, with every module coupled to them), not every gate of every module again.
                gates = [cmd_check_shared([name], keys), cmd_check_remix(name, keys), cmd_accept(name)]
                note = f"{name}: modules {', '.join(keys)} added or removed (the floor and their gates)"
            else:
                gates = [cmd_check(name), cmd_accept(name)]
        elif top in ("tools", "scripts", "dsp"):
            gates, note = route_tool(path, ctx)
        elif path == "Makefile":
            gates, note = route_makefile(ctx)
        elif path.startswith(".github/"):
            gates = [CMD["ci"]]
        elif path.endswith(".md") or path.startswith("docs/"):
            gates = [CMD["verify_docs"]]
        elif path in ("pyproject.toml", "uv.lock", "LICENSE", ".gitignore", ".gitmodules"):
            gates = ctx.every()
        else:
            gates = ctx.every()
            note = f"unclassified: {ctx.floor_note()}"
        out.append((path, ctx.differing(gates), note))
    return out


def plan(rows, accept_runs_check=True, keys_of=None):
    """The commands in run order, each once, with the paths that put it
    there. Two or more remixes to check become ONE `make check-shared`
    (the remix-independent gates, once) and a `make check-remix` each; a
    single full check alone stays `make check`. Two or more remixes to
    accept become ONE `make accept REMIXES="..."` (the runner runs the
    shared half once), and with `accept_runs_check` (STRESS_SOURCE is set,
    so the accept line will run) a remix that is accepted is not checked
    separately: accept runs both halves of its check itself. `keys_of`
    (remix -> its module keys) lets a merged shared half stay scoped: an
    unscoped line stands for every module of ITS remixes, not of all."""
    by_cmd = {}
    for path, gates, _ in rows:
        for kind, command in gates:
            by_cmd.setdefault((kind, command), []).append(path)
    accepts = {k: v for k, v in by_cmd.items() if k[0] == "accept"}
    accepted = []
    if accepts:
        accepted = sorted(accept_remix(c) for _, c in accepts)
        paths = sorted({p for v in accepts.values() for p in v})
        for k in accepts:
            del by_cmd[k]
        if len(accepted) > 1:
            by_cmd[("accept", f'make accept REMIXES="{" ".join(accepted)}" STRESS_SOURCE=${{STRESS_SOURCE}}')] = paths
        else:
            by_cmd[cmd_accept(accepted[0])] = paths
        if accept_runs_check:
            for k in [k for k in by_cmd if k[0] in ("check", "check-remix") and accept_remix(k[1]) in accepted]:
                del by_cmd[k]
            # a module's scoped shared half: accept runs the whole shared half
            for k in [k for k in by_cmd if k[0] == "check-shared" and shared_modules(k[1])
                      and set(shared_remixes(k[1])) <= set(accepted)]:
                del by_cmd[k]
    checks = {k: v for k, v in by_cmd.items() if k[0] == "check"}
    halves = [k for k in by_cmd if k[0] in ("check-shared", "check-remix")]
    if len(checks) > 1 or (checks and halves):
        # full checks beside other halves: every full check is its two halves
        for (k, c), v in checks.items():
            del by_cmd[(k, c)]
            r = accept_remix(c)
            by_cmd.setdefault(cmd_check_shared([r]), []).extend(v)
            by_cmd.setdefault(cmd_check_remix(r), []).extend(v)
    # one per-remix line per remix: the union of its scopes, or the whole
    # half when any line checks it whole
    per = {}
    for (k, c), v in list(by_cmd.items()):
        if k == "check-remix":
            per.setdefault(accept_remix(c), []).append((c, v))
    for r, entries in per.items():
        if len(entries) < 2:
            continue
        # GATES (a verifier's jobs alone) join a scoped line's MODULES; a whole line takes both
        modules, gates = merge_scopes([remix_scope(c) for c, _ in entries])
        paths = sorted({p for _, v in entries for p in v})
        for c, _ in entries:
            del by_cmd[("check-remix", c)]
        by_cmd[cmd_check_remix(r, modules, gates)] = paths
    shared = {k: v for k, v in by_cmd.items() if k[0] == "check-shared" and not shared_gates(k[1])}
    if len(shared) > 1:
        names = sorted({r for _, c in shared for r in shared_remixes(c)})
        scopes = [shared_modules(c) for _, c in shared]
        # An unscoped line is every module of its own remixes; a scoped one
        # its keys. Until 12 Oct 2026 one unscoped line (a tool change's
        # floor, octatrick) made the merged line the whole shared half of
        # every remix in it, so a tool change beside a bottleservice module
        # change ran verify_kits (739 s) though neither reached KITS.
        if all(m is None for m in scopes) or keys_of is None and any(m is None for m in scopes):
            modules = None
        else:
            modules = sorted({k for (_, c), m in zip(shared, scopes)
                              for k in (m if m is not None else
                                        {k for r in shared_remixes(c) for k in keys_of(r)})})
        paths = sorted({p for v in shared.values() for p in v})
        for k in shared:
            del by_cmd[k]
        by_cmd[cmd_check_shared(names, modules)] = paths
    # The shared lines cut to named module gates (a verifier's alone, route_tool: one script each, MODULES its
    # owners): one the whole line already runs goes into it, the rest are one line.
    whole = next((k for k in by_cmd if k[0] == "check-shared" and not shared_gates(k[1])), None)
    gated = {k: v for k, v in by_cmd.items() if k[0] == "check-shared" and shared_gates(k[1])}
    for k in list(gated):
        if whole and shared_runs(whole[1], k[1], keys_of):
            by_cmd[whole].extend(by_cmd.pop(k))
            del gated[k]
    if len(gated) > 1:
        paths = sorted({p for v in gated.values() for p in v})
        for k in gated:
            del by_cmd[k]
        line = cmd_check_shared(sorted({r for _, c in gated for r in shared_remixes(c)}),
                                sorted({k for _, c in gated for k in shared_modules(c) or ()}),
                                sorted({g for _, c in gated for g in shared_gates(c)}))
        by_cmd[line] = paths
    # Both recipes run the registry selftest unconditionally, including
    # when MODULES restricts the module gates. Preserve its path attribution.
    # A gated shared line (SHARED_PART=modules) does not run it.
    shared_check = next((k for k in by_cmd if k[0] in ("check-shared", "check") and not shared_gates(k[1])), None)
    if shared_check and CMD["selftest"] in by_cmd:
        by_cmd[shared_check].extend(by_cmd.pop(CMD["selftest"]))
    keyed = sorted(by_cmd.items(), key=lambda kv: (ORDER.index(kv[0][0]), kv[0][1]))
    return [(kind, command, sorted(set(paths))) for (kind, command), paths in keyed]


def remixes_reached(rows):
    out = set()
    for _, gates, _ in rows:
        for kind, command in gates:
            if kind in ("check", "check-remix"):
                out.add(accept_remix(command))
            elif kind == "check-shared":
                out |= set(shared_remixes(command))
    return sorted(out)


def sharded(items, jobs):
    """The check-remix lines as `check_shards.py --jobs N` lines, one per
    scope, in the first one's place: each remix's half in its own worktree,
    N at a time (the halves all write out/mainos_bus.bin, so one tree runs one).
    An accept line over several remixes gets `JOBS=N`: the runner runs
    their per-remix halves the same way."""
    items = [(k, c + f" JOBS={jobs}", p) if k == "accept" and "REMIXES=" in c and "JOBS=" not in c else (k, c, p)
             for k, c, p in items]
    # a lone `make check` is its two halves, so its per-remix half splits
    # over the shards by gate (11 Oct 2026: run whole, one remix took one
    # shard and left the rest idle)
    halves = []
    for k, c, p in items:
        if k == "check":
            r = accept_remix(c)
            halves += [(*cmd_check_shared([r]), p), (*cmd_check_remix(r), p)]
        else:
            halves.append((k, c, p))
    items = halves
    lines = [c for k, c, _ in items if k == "check-remix"]
    if not lines:
        return items
    # A line per scope: each remix keeps its own (modules, gates). check_shards takes one scope a run, and a single line
    # over scopes that differ could only take their union, or every gate when one remix is checked whole: an edit to
    # octabam's remix.py then ran every gate of octabam-bus and octabam-verbs too, whatever their own scope.
    groups = {}
    for c in lines:
        groups.setdefault(tuple(tuple(x) if x else None for x in remix_scope(c)), []).append(accept_remix(c))
    out, done = [], False
    for kind, command, paths in items:
        if kind != "check-remix":
            out.append((kind, command, paths))
        elif not done:
            for (modules, gates), remixes in groups.items():
                scope_paths = sorted({p for k, c, ps in items if k == "check-remix" and accept_remix(c) in remixes
                                      for p in ps})
                out.append(("check-remix", shards_command(jobs, remixes, modules, gates), scope_paths))
            done = True
    return out


def shards_command(jobs, remixes, modules=None, gates=None, extra=""):
    return (f"python3 tools/verify/check_shards.py --jobs {jobs} "
            + (f'--modules "{",".join(modules)}" ' if modules else "")
            + (f'--gates "{",".join(gates)}" ' if gates else "") + extra + " ".join(remixes))


def gated_sharded(items):
    """With one shard (no sharded()): the check-remix lines cut to named gates as ONE check_shards line, which is
    what runs a gate job alone (`make check-remix` has no such switch). One line: two check_shards runs at once
    would share out/shards/."""
    lines = [c for k, c, _ in items if k == "check-remix" and remix_gates(c)]
    if not lines:
        return items
    modules, gates = merge_scopes([remix_scope(c) for c in lines])
    remixes = [accept_remix(c) for c in lines]
    paths = sorted({p for k, c, ps in items if c in lines for p in ps})
    out, done = [], False
    for kind, command, ps in items:
        if command not in lines:
            out.append((kind, command, ps))
        elif not done:
            out.append(("check-remix", shards_command(1, remixes, modules, gates), paths))
            done = True
    return out


def unsharded(items):
    """The inverse of sharded(): a check_shards line back into its
    check-remix lines, an accept line without its JOBS."""
    out = []
    for kind, command, paths in items:
        if kind == "check-remix" and "check_shards.py" in command:
            remixes, modules = shards_line(command)
            for r in remixes:
                out.append((kind, cmd_check_remix(r, modules, shards_gates(command))[1], paths))
        elif kind == "accept" and " JOBS=" in command:
            out.append((kind, command.split(" JOBS=")[0], paths))
        else:
            out.append((kind, command, paths))
    return out


def replan(queue, extra, stress, jobs, keys_of=None):
    """The remaining queue plus identity's extra gates, planned again as
    one: the extra checks fold into the accept line (with STRESS_SOURCE)
    and the check-remix lines into the shards, instead of running one
    full `make check` per moved remix after the fact (28 Sep 2026: 34
    serial checks, then the same 34 inside accept)."""
    rows = []
    for kind, command, paths in unsharded(queue):
        path = paths[0] if paths else ""
        if kind == "accept" and 'REMIXES="' in command:
            rows += [(path, [cmd_accept(r)], "") for r in shared_remixes(command)]
        else:
            rows.append((path, [(kind, command)], ""))
    rows += [("image_identity", [g], "") for g in extra]
    items = plan(rows, accept_runs_check=bool(stress), keys_of=keys_of)
    return sharded(items, jobs) if jobs > 1 else gated_sharded(items)


# The commands that take seconds and share one entry; every other command
# is an entry of its own (a CI runner each, with the whole setup).
LIGHT = ("selftest",)

# Commands a CI job of its own runs for every diff that plans them, so the
# matrix has no unit for them (a local `make reach RUN=1` still runs them):
# verify_docs and test-acceptance by Docs, Site and Web Patches (always; the
# acceptance step when `acceptance` is affected), ci-dsp by DSP Toolchain, ci-emu
# by ColdFire Port Unit Tests, and ci (ci-dsp, ci-emu, test-acceptance,
# verify-docs) by those. The path prefixes (tools/verify/ci_paths.py) of
# those jobs cover every path that plans these commands: the Makefile and
# .github/ plan `ci`; tools/harness/dsp_host, tools/patches and
# scripts/{setup,vendor}.sh plan ci-dsp; tools/emu/ot_emu plans ci-emu.
DEDICATED = ("verify_docs", "test-acceptance", "ci", "ci-dsp", "ci-emu")


def entry_name(kind, command):
    if kind in ("check", "check-remix", "accept") and "REMIX=" in command:
        return f"{kind} {accept_remix(command)}"
    return kind


# CI runs one unit (a runner) per gate job: `check-remix <remix> (<job>)` is `check_shards --only-jobs <job>`, and one
# per shared module gate: `check-shared (<gate>)` is `SHARED_PART=modules MODULE_GATES_ONLY=<script>`. A name that is no
# gate job is refused by check_shards, so a rename cannot drop a gate. Runner setup before the gates: 47-94 s, and
# 248-411 s with a generated project (run 43811384156, 16 Nov 2026).
#
# The jobs that read OT_PROJECT (`Gate.project`, and PROJECT_SET's `set`) get a project made by tools/hw/ot_fresh.py in
# the plan job (255 s on a runner), once per remix, and each of those units downloads it. `image` jobs without
# `Gate.project` have none: with a project verify_brain failed and the one `image` job took 2869 s on cxosc-core
# (27 Oct 2026).
PROJECT_SET = ("octabam",)         # remixes whose `set` job runs with the generated project (the others run it without)

# A matrix holds at most 256 jobs (GitHub). Past this many units, the gate jobs of a remix share runners (entries()).
MATRIX_LIMIT = 250

FRESH = "out/fresh"                # ci.yml: tools/hw/ot_fresh.py --out out/fresh -> out/fresh/<remix>/NOPROJ

# A per-remix isolated gate cut into jobs by its own `--section` switch: script -> sections. Run 43734790095 (15 Nov
# 2026): verify_scales alone, 196 port scenarios on each of MKI and MKII, took 3630 s on octabam, 4430 s on octabam-verbs
# and 2687 s on octabam-bus. check_shards.remix_jobs makes the job `<gate>:<section>` of each in place of the gate's one job (no `--section` runs them all, as
# `make verify-remix` does). verify_scales: `mki` is the linked code and the MKI port runs, `mkii` the MKII port runs
# and scales.work.
SPLIT_GATE_SECTIONS = {"tools/verify/verify_scales.py": ("mki", "mkii"),
                       # each section builds its own images and boots its own runs; whole, they set the wall time of
                       # every run that reaches octabam (load-meter about 38 min, dlload about 30)
                       "tools/verify/verify_load_meter.py": ("open", "wrap", "calibrate", "usb"),
                       "tools/verify/verify_dlload.py": ("core", "guard", "pick", "pick-move", "pick-stuck", "runs")}

# A unit that runs one gate on its own, with a generated project: `check-remix <remix> (<name>)`
# is `check_shards --only-jobs <name>`; check_shards.remix_jobs adds the gate job from COMMAND, so the gate cache covers it
# (4 Nov 2026; until then the unit ran COMMAND directly, uncached, 24.7 min on average). It exists only when MODULE is reached. `brain`: BRAIN's
# image-stage gate, verify_brain, needs a project; the `image:` jobs cannot take one, and scoping it with --modules does
# not narrow it (that is "reached from BRAIN": 9 gates of ten modules, 4581 s, with verify_usb_post, verify_load_meter
# and verify_usb_load_meter failing on a generated project, run 40640514673), so the unit runs verify_brain alone.
# It builds its own image and reads OT_PROJECT, which ci.yml sets for a unit with a project.
# verify_brain runs as five units, one per `--section` group (4 Nov 2026: 1026 s locally in one process, about 40
# boots; `brain` keeps the name of the whole gate and runs the eight card cases; in CI the `cards` group took 782 and
# 784 s with the stock-store sections in it, the others 308-786 s).
# `scenes`: MIDI SCENES' gate, verify_scenes, SKIPs without a project; as a once=True gate it ran only in the shared
# half's module gates, which have none, so CI never ran it (12 Nov 2026). Here it reads the generated project; it
# stages its own fixture from it (the scene locks, the MIDI setup), so the project's content is not assumed.
_BRAIN = ".venv/bin/python3 tools/verify/verify_brain.py octabam --section "
SPLIT_EXTRA_UNITS = {"octabam": {"brain": ("BRAIN", _BRAIN + "cards"),
                                 "brain-stores": ("BRAIN", _BRAIN + "stores"),
                                 "brain-templates": ("BRAIN", _BRAIN + "templates"),
                                 "brain-panes": ("BRAIN", _BRAIN + "panes"),
                                 "brain-screens": ("BRAIN", _BRAIN + "screens"),
                                 "scenes": ("MIDI SCENES", ".venv/bin/python3 tools/verify/verify_scenes.py octabam")}}


# Jobs left out of one remix's project units because they fail there with a generated project though they pass on
# others (sambanks/octabam#1051): remix -> {job: issue}. They run without a project there and SKIP. Remove an entry when fixed.
PROJECT_GATE_SKIP = {}         # octabam-verbs' plocks-p2 and mode-defaults (#1127) were here until 15 Nov 2026


def project_gate_jobs(remix_name):
    """[(module key, check_shards job)] of the remix's gates that SKIP without a project (`Gate.project`), the
    per-remix ones: a `once` gate runs in the shared half, which has no project (SPLIT_EXTRA_UNITS gives it a unit).
    Empty for a name the registry does not know (a fixture's)."""
    sys.path.insert(0, str(ROOT / "tools"))
    import toolpath  # noqa: F401,E402
    from remix import registry  # noqa: E402
    import module_gates  # noqa: E402
    try:
        selected = registry.selected(registry.remix(remix_name))
    except (KeyError, ValueError, FileNotFoundError, SystemExit):
        return []
    out, left = [], PROJECT_GATE_SKIP.get(remix_name, {})
    for stage in ("isolated", "image"):
        for key, g in module_gates.collect(selected, stage, once=False):
            name = module_gates.job_name(g)
            if not g.project or name in left:
                continue
            # a gate split by SPLIT_GATE_SECTIONS is a job per section, each reading the project
            sections = SPLIT_GATE_SECTIONS.get(str(g.script), ())
            out += [(key, f"{name}:{s}") for s in sections] if sections else [(key, name)]
    return out


def remix_units(remix, modules, gates=None):
    """[(gate job, runs with a project)] of the remix's per-remix half under `modules` and `gates` (lists or None),
    in job order; None for a name the registry does not know (a fixture's)."""
    try:
        names = check_shards.job_names(remix, modules, gates)
    except (KeyError, ValueError, FileNotFoundError, SystemExit):
        return None
    project = {n for _, n in project_gate_jobs(remix)} | set(SPLIT_EXTRA_UNITS.get(remix, {}))
    if remix in PROJECT_SET:
        project.add("set")
    return [(n, n in project) for n in names]


def shared_units(remixes, modules):
    """[{"name", "key", "script", "remix", "remixes", "project"}] of the gates `module_gates --shared` runs for
    `remixes` under MODULES=`modules` (the selection of module_gates._run): the gate's job name, its module key, its
    script, the remix it runs on (the carrier of a `once` gate, else the first), and whether it runs with a project
    (`Gate.project`, without a unit of SPLIT_EXTRA_UNITS). None for a remix the registry does not know."""
    sys.path.insert(0, str(ROOT / "tools"))
    import toolpath  # noqa: F401,E402
    from remix import registry  # noqa: E402
    import module_gates  # noqa: E402
    try:
        objs = [registry.remix(r) for r in remixes]
    except (KeyError, ValueError, FileNotFoundError, SystemExit):
        return None
    mods = module_gates.union(objs)
    own = {a for units in SPLIT_EXTRA_UNITS.values() for _, command in units.values() for a in command.split()}
    gates = [(k, g, objs[0].name) for k, g in module_gates.collect(mods, "isolated", remix_arg=False)]
    for k, g in module_gates.collect(mods, "isolated", once=True):
        try:
            gates.append((k, g, module_gates.carrier(k, objs).name))
        except (ValueError, AttributeError):
            continue
    if modules is not None:
        mine = {g.script for m in mods if m.key in modules for g in getattr(m, "gates", ())}
        gates = [x for x in gates if x[1].script in mine]
    names = [module_gates.job_name(g) for _, g, _ in gates]
    # two modules' `verify.py` share a job name: the directory goes in front of it
    names = [f"{pathlib.PurePosixPath(g.script).parent.name}/{n}" if names.count(n) > 1 else n
             for n, (_, g, _) in zip(names, gates)]
    return [dict(name=n, key=k, script=g.script, remix=r, remixes=list(remixes),
                 project=bool(g.project and g.script not in own), once=g.once, remix_arg=g.remix_arg)
            for n, (k, g, r) in zip(names, gates)]


def _chunks(items, size):
    return [items[i:i + size] for i in range(0, len(items), size)]


def _entries(items, jobs, size):
    out, light = [], []
    for item in items:
        kind, command, paths = item
        if kind in DEDICATED:
            continue
        if kind in LIGHT:
            light.append(item)
        elif is_shards(item):
            remixes, modules = shards_line(command)
            gates = shards_gates(command)
            for r in remixes:
                line = lambda extra="": shards_command(jobs, [r], modules, gates, extra)
                units = remix_units(r, modules, gates)
                if units is None:
                    out.append({"name": f"check-remix {r}", "items": [(kind, line(), paths)], "remix": r, "project": False})
                    continue
                for project in (False, True):
                    for chunk in _chunks([n for n, p in units if p == project], size):
                        label = chunk[0] if len(chunk) == 1 else f"{chunk[0]} +{len(chunk) - 1}"
                        out.append({"name": f"check-remix {r} ({label})",
                                    "items": [(kind, line(f"--only-jobs {','.join(chunk)} "), paths)],
                                    "remix": r, "modules": modules, "gates": gates, "jobs": chunk, "project": project})
        elif kind == "check-shared":
            remixes, modules, gates = shared_remixes(command), shared_modules(command), shared_gates(command)
            units = shared_units(remixes, modules)
            if units is None:
                out.append({"name": "check-shared", "items": [item], "remix": remixes[0], "project": False})
                continue
            base = shared_base(command)
            if gates:
                # named module gates alone: not the rest of the half
                units = [u for u in units if str(u["script"]) in gates]
            else:
                out.append({"name": "check-shared", "items": [(kind, command + " SHARED_PART=rest", paths)],
                            "remix": remixes[0], "project": False})
            for u in units:
                out.append({"name": f"check-shared ({u['name']})",
                            "items": [(kind, base + f"{SHARED_GATES}{u['script']}", paths)],
                            "remix": u["remix"], "project": u["project"], "shared": u})
        else:
            out.append({"name": entry_name(kind, command), "items": [item], "remix": None, "project": False})
    if light:
        out.append({"name": "selftest", "items": light, "remix": None, "project": False})
    seen = {}
    for e in out:
        n = seen[e["name"]] = seen.get(e["name"], 0) + 1
        if n > 1:
            e["name"] += f" #{n}"
    return out


def entries(items, jobs, limit=MATRIX_LIMIT):
    """The plan as units that run independently, for a caller that gives each its own machine (the CI matrix):
    [{"name", "items", "remix", "project", ...}], `items` as in the plan. The quick commands (LIGHT) are one entry,
    `selftest`; DEDICATED ones are none. A check_shards line becomes one unit per gate job per remix
    (`check-remix <remix> (<job>)`, `--only-jobs <job>`), a check-shared line `check-shared` (SHARED_PART=rest) and
    one unit per shared module gate (`check-shared (<gate>)`); every other command is its own entry. `project` says
    the unit runs with the generated project (ci.yml). Past `limit` units the gate jobs of a remix share units, as few
    to a unit as fits (`check-remix <remix> (<job> +<n>)`). A unit is run alone with `--only NAME`, which plans again
    from the same diff: `jobs` must match between the two calls. `identity` still queues the checks of the remixes it
    names inside its own entry. `limit=None`: one unit per gate job however many (fit_runners packs them by time)."""
    size = 1
    while True:
        out = _entries(items, jobs, size)
        if limit is None or len(out) <= limit or size >= 64:
            return out
        size += 1


def project_dir(remix):
    return ROOT / FRESH / remix / "NOPROJ"


def cached_units(units, log):
    """The names of `units` (entries()) whose every gate job has a pass recorded for the key it would run under
    (tools/verify/gate_cache.py), after building each remix's image here. A project unit whose project is not made, a
    job whose image does not build, and a `once` gate (module_gates caches only `remix_arg=False` ones) are not cached."""
    import gate_cache  # noqa: E402
    sys.path.insert(0, str(ROOT / "tools"))
    from remix import registry  # noqa: E402
    import module_gates  # noqa: E402
    if not gate_cache.enabled():
        return {}
    deps = scan_deps(ROOT)
    registry.modules()
    hits, keys = {}, {}
    groups = {}
    for u in units:
        if "jobs" in u:
            groups.setdefault((u["remix"], tuple(u["modules"] or ()), tuple(u.get("gates") or ())), []).append(u)
    for (remix, modules, gates), us in groups.items():
        projects = {j for u in us if u["project"] for j in u["jobs"]}
        have = project_dir(remix).is_dir()
        got = check_shards.job_keys(remix, list(modules) or None,
                                    lambda job: project_dir(remix) if job in projects and have else None, deps, log,
                                    gates=list(gates) or None)
        for u in us:
            if u["project"] and not have:
                continue
            ks = [got.get(j) for j in u["jobs"]]
            found = [gate_cache.lookup(k) for k in ks]
            if ks and all(ks) and all(found):
                hits[u["name"]] = [k for k in ks]
    for u in units:
        sh = u.get("shared")
        if not sh or sh["remix_arg"]:
            continue
        objs = [registry.remix(r) for r in sh["remixes"]]
        mods = module_gates.union(objs)
        g = next(g for k, g in module_gates.collect(mods, "isolated", remix_arg=False) if g.script == sh["script"])
        env = dict(os.environ)
        env.setdefault("PYTHONUNBUFFERED", "1")
        env["BUILD"] = check_shards.makefile_build()
        # the Makefile exports OT_PROJECT, else the path in ~/.octabam_project (gate_cache.project_dir: unset in CI)
        pd = gate_cache.project_dir()
        env["OT_PROJECT"] = str(pd) if pd else ""
        if u["project"]:
            if not project_dir(sh["remix"]).is_dir():
                continue
            env["OT_PROJECT"] = str(project_dir(sh["remix"]))
        k = module_gates.shared_cache_key(mods, sh["key"], g, module_gates.command(g, sh["remix"]), env)
        if k and gate_cache.lookup(k):
            hits[u["name"]] = [k]
    return hits


def recorded_seconds(root=ROOT):
    """{(remix, job): seconds} of the passes in the gate store (gate_cache.store_dir), the median where a job has
    several (one per image it passed on). check_shards records `remix` and its job name; module_gates records a
    shared gate under its script, with no remix (""). Empty when there is no store."""
    import gate_cache  # noqa: E402
    seen = {}
    try:
        files = list(gate_cache.store_dir(root).glob("*.json"))
    except OSError:
        return {}
    for f in files:
        try:
            rec = json.loads(f.read_text())
            secs = float(rec["seconds"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        seen.setdefault((rec.get("remix") or "", str(rec.get("job", ""))), []).append(secs)
    return {k: sorted(v)[len(v) // 2] for k, v in seen.items()}


def unit_seconds(unit, times):
    """The recorded seconds of a unit (entries()): the sum of its gate jobs', or its shared gate's; None when any
    part has no record (a new or renamed gate)."""
    if "jobs" in unit:
        parts = [times.get((unit["remix"], j)) for j in unit["jobs"]]
    elif "shared" in unit:
        parts = [times.get(("", unit["shared"]["script"]))]
    else:
        parts = [None]
    return None if any(x is None for x in parts) else sum(parts)


def _job_scripts(remix):
    """{gate job: the scripts it runs} of a remix's per-remix half (check_shards.remix_jobs), without
    module_gates.py, which runs every module gate. Empty for a remix the registry does not know."""
    import check_shards  # noqa: E402
    try:
        jobs = check_shards.remix_jobs(remix, ROOT)
    except (KeyError, ValueError, FileNotFoundError, SystemExit):
        return {}
    return {name: (set(scripts) | check_shards.job_scripts(cmds)) - {"tools/verify/module_gates.py"}
            for name, cmds, _env, scripts in jobs}


def stale_times(units, times, scripts_of=_job_scripts):
    """`times` without the records of a gate whose own script the change edits: what an edited gate ran before says
    nothing of what it runs now. An edited image:wavecf-ui ran 1593 s against records of 120-250 s, and pack_small put
    it on one runner with two other gates: a 27-minute unit, the run's longest. Without a record the gate is not
    packed and longest_first starts it first, as it does a new gate. The change is every path the units carry."""
    changed = {p for u in units for _k, _c, ps in u["items"] for p in ps}
    if not changed or not times:
        return times
    out, by_remix = dict(times), {}
    for u in units:
        if "shared" in u:
            if str(u["shared"]["script"]) in changed:
                out.pop(("", str(u["shared"]["script"])), None)
        elif "jobs" in u:
            if u["remix"] not in by_remix:
                by_remix[u["remix"]] = scripts_of(u["remix"])
            for j in u["jobs"]:
                if by_remix[u["remix"]].get(j, set()) & changed:
                    out.pop((u["remix"], j), None)
    return out


def longest_first(units, times):
    """`units` with the longest recorded first, then the rest in plan order. A run reaches past the account's
    concurrent-runner limit (40) with a wide plan, and GitHub starts a matrix's jobs about in list order: at the end
    of the list the slowest units started up to 9 minutes after the first ones and set the run's wall time. A unit
    with no record (a new or renamed gate, a cold store) goes first: it may be the slow one."""
    if not times:
        return list(units)
    est = [unit_seconds(u, times) for u in units]
    order = sorted(range(len(units)), key=lambda i: (est[i] is not None, -(est[i] or 0), i))
    return [units[i] for i in order]


# Packing small units (pack_small): a unit is a runner with about 1.5 minutes of setup and an image build before its
# gate starts, so a gate of a few seconds' work cost a runner for minutes (one wide run: 35 of 68 units had under 3
# minutes of gate work, 142 runner-minutes for 36 of it), and every runner counts against the account's 40 at once.
PACK_SMALL_S = 240          # a unit whose recorded gate time is under this is packed
PACK_TARGET_S = 600         # a pack's recorded gate time stays under this
PACK_MAX = 8                # and holds at most this many units
_PACK_JOBS = re.compile(r"--only-jobs (\S+) ")
_PACK_SHARED = re.compile(r" MODULE_GATES_ONLY=(\S+)$")


def _pack_group(unit):
    """What units must share to be one pack: the same command but for the job list, and the same project flag (a
    project unit downloads the generated project; an `image:` job given one has failed). None: never packed."""
    if len(unit["items"]) != 1:
        return None
    command = unit["items"][0][1]
    if "jobs" in unit and _PACK_JOBS.search(command):
        return ("jobs", unit["remix"], unit["project"], _PACK_JOBS.sub("--only-jobs {} ", command))
    if "shared" in unit and _PACK_SHARED.search(command):
        return ("shared", unit["remix"], unit["project"], _PACK_SHARED.sub(" MODULE_GATES_ONLY={}", command))
    return None


def merge_units(members):
    """One unit that runs `members` (units of one _pack_group) together: one check_shards line with every job (its
    shards run them side by side), or one module_gates run with every script. `pack` names the members, which is how
    a unit's own job finds it again (main's --only with --pack)."""
    group = _pack_group(members[0])
    if group is None or any(_pack_group(m) != group for m in members):
        raise ValueError("merge_units: the units do not share a command")
    kind = members[0]["items"][0][0]
    paths = sorted({p for m in members for p in m["items"][0][2]})
    if group[0] == "jobs":
        names = [j for m in members for j in m["jobs"]]
        command = group[3].replace("{}", ",".join(names))
        label = members[0]["jobs"][0]
    else:
        names = [m["shared"]["script"] for m in members]
        command = group[3].replace("{}", ",".join(names))
        label = members[0]["name"][members[0]["name"].index("(") + 1:-1]
    prefix = members[0]["name"][:members[0]["name"].index(" (")] if " (" in members[0]["name"] else members[0]["name"]
    out = {"name": f"{prefix} (pack: {label} +{len(members) - 1})", "items": [(kind, command, paths)],
           "remix": members[0]["remix"], "project": members[0]["project"], "pack": [m["name"] for m in members],
           "_members": members}
    if group[0] == "jobs":
        out.update(jobs=names, modules=members[0].get("modules"), gates=members[0].get("gates"))
    return out


def pack_small(units, times):
    """`units` with the small ones (a recorded time under PACK_SMALL_S) packed, first fit by size, into units of up to
    PACK_MAX whose recorded times sum to under PACK_TARGET_S. A unit with no record is never packed (it may be slow);
    a pack of one stays the unit it was."""
    est = {u["name"]: unit_seconds(u, times) for u in units}
    groups = {}
    for u in units:
        g = _pack_group(u)
        if g is not None and est[u["name"]] is not None and est[u["name"]] < PACK_SMALL_S:
            groups.setdefault(g, []).append(u)
    packed = {}
    for members in groups.values():
        bins = []
        for u in sorted(members, key=lambda u: -est[u["name"]]):
            b = next((b for b in bins if len(b) < PACK_MAX and sum(est[x["name"]] for x in b) + est[u["name"]] < PACK_TARGET_S), None)
            if b is None:
                bins.append([u])
            else:
                b.append(u)
        for b in bins:
            if len(b) > 1:
                m = merge_units(b)
                for u in b:
                    packed[u["name"]] = m
    out, seen = [], set()
    for u in units:
        m = packed.get(u["name"], u)
        if m["name"] not in seen:
            seen.add(m["name"])
            out.append(m)
    return out


def fit_runners(units, times, limit=MATRIX_LIMIT):
    """`units` (after pack_small) packed further by recorded time: the two shortest that can share a runner (one
    _pack_group) are merged, again and again, while the pair's time stays within the plan's longest unit (or
    PACK_TARGET_S), and past that only while there are more than `limit`. A unit is a runner with minutes of setup and
    an image build, and a run's runners count against the account's 40 at once, so fewer units queue less; a pack no
    longer than the longest unit leaves the run's wall time where it was. entries() met the limit by putting a remix's
    gate jobs two to a runner in list order, blind to their times: verify_scales mki (15 min) beside another long job
    made a 29-minute unit, and octa303-ui, paste-guard and load-meter:usb units of 26-28 minutes, the runs' longest. A
    unit with no record is never merged (it may be the slow one). None when the limit cannot be met that way."""
    est = [unit_seconds(u, times) for u in units]
    known = [e for e in est if e is not None]
    ceiling = max([PACK_TARGET_S] + known)
    bins = [[u] for u in units]
    groups = [_pack_group(u) for u in units]
    alive = set(range(len(units)))
    while True:
        cand = sorted((i for i in alive if groups[i] is not None and est[i] is not None), key=lambda i: (est[i], i))
        pair = None
        for n, i in enumerate(cand):
            j = next((j for j in cand[n + 1:] if groups[j] == groups[i]), None)
            if j is not None and (pair is None or est[i] + est[j] < est[pair[0]] + est[pair[1]]):
                pair = (i, j)
            if pair is not None and est[i] * 2 >= est[pair[0]] + est[pair[1]]:
                break
        over = len(alive) > limit
        if pair is None:
            if over:
                return None
            break
        if not over and est[pair[0]] + est[pair[1]] > ceiling:
            break
        i, j = sorted(pair)
        bins[i] += bins[j]
        est[i] += est[j]
        alive.discard(j)
    out = []
    for i in sorted(alive):
        if len(bins[i]) == 1:
            out.append(bins[i][0])
        else:
            out.append(merge_units([m for u in bins[i] for m in (u.get("_members") or [u])]))
    return out


def plan_json(base, merge_base, quick, jobs, remixes, items, lookup=False, log=None):
    """The plan as data, for a caller that fans the gates out (a CI matrix): `gates`, one entry per command in run
    order with the paths that put it there, and `matrix`, the units entries() makes of them, each `{"name",
    "commands", "remix", "project"}`. `projects` is the remixes a project unit needs; `cached` the units left out
    because every gate job of them has a pass recorded (`lookup`; the matrix is then longest_first). `${STRESS_SOURCE}` and `${BASE}` are left in the
    commands as printed; --run substitutes them."""
    # the plan CI runs keys every gate job on a runner of its own, then packs by recorded time (fit_runners)
    units = entries(items, jobs, limit=None if lookup else MATRIX_LIMIT)
    hits = cached_units(units, log or sys.stderr) if lookup else {}
    live = [e for e in units if e["name"] not in hits]
    if lookup:              # the plan CI runs: small units packed, then the slowest first
        times = stale_times(live, recorded_seconds())
        fitted = fit_runners(pack_small(live, times), times)
        if fitted is None:  # too few records to pack by time: a remix's jobs share runners in list order
            done = {(u["remix"], j) for u in units if u["name"] in hits and "jobs" in u for j in u["jobs"]}
            live = pack_small([e for e in entries(items, jobs) if e["name"] not in hits
                               and not ("jobs" in e and all((e["remix"], j) in done for j in e["jobs"]))], times)
        else:
            live = fitted
        live = longest_first(live, times)
    return {"base": base, "merge_base": merge_base, "tier": "quick" if quick else "full", "jobs": jobs,
            "remixes": remixes,
            "gates": [{"kind": k, "command": c, "paths": list(ps)} for k, c, ps in items],
            "projects": sorted({e["remix"] for e in units if e["project"]}),
            "cached": {n: [k[:12] for k in ks] for n, ks in hits.items()},
            "matrix": [{"name": e["name"], "commands": [c for _, c, _ in e["items"]], "remix": e["remix"],
                        "project": e["project"], "pack": ";".join(e.get("pack", ()))} for e in live]}


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def changed_paths(base):
    mb = git("merge-base", base, "HEAD")
    if mb.returncode:
        sys.exit(f"reach: no merge-base with {base}: {mb.stderr.strip()} (git fetch origin?)")
    merge_base = mb.stdout.strip()
    if git("merge-base", "--is-ancestor", base, "HEAD").returncode:
        sys.exit(f"reach: {base} is not an ancestor of HEAD -- rebase first; gates run "
                 f"before the rebase are not a result (CONTRIBUTING.md)")
    diff = git("diff", "--name-only", merge_base).stdout.split()
    untracked = git("ls-files", "--others", "--exclude-standard").stdout.split()
    return merge_base, sorted(set(diff) | set(untracked))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--paths", nargs="*", help="classify these paths instead of the diff")
    ap.add_argument("--run", action="store_true", help="run the commands, in order, stopping at the first failure")
    ap.add_argument("--keep-going", action="store_true", help="with --run: run every command, then one table")
    ap.add_argument("--jobs", type=int, default=1,
                    help="with --run: the check-remix lines through check_shards.py, N worktrees at a time")
    ap.add_argument("--tests", action="store_true",
                    help="include the remixes under remixes/test/ and remixes/community/ (left out by default)")
    ap.add_argument("--full", action="store_true",
                    help="every gate a change reaches: the cover, identity, accept, every carrying remix, full speed "
                         "(the default is quick: see the module docstring)")
    ap.add_argument("--all", action="store_true",
                    help="the floor is every remix instead of the cover (the remixes that between them carry every module)")
    ap.add_argument("--no-cache", action="store_true",
                    help="with --run: run every gate job (check_shards' cache of passes, tools/verify/gate_cache.py)")
    ap.add_argument("--only", metavar="NAME",
                    help="plan as usual, then keep only the unit NAME of the matrix in --json (entries()); "
                         "with --run, run just that unit")
    ap.add_argument("--pack", default=os.environ.get("REACH_PACK", ""), metavar="NAMES",
                    help="with --only: the unit is a pack of these ';'-separated units (the matrix's `pack`, which "
                         "pack_small made from recorded times this plan does not read); default $REACH_PACK")
    ap.add_argument("--lookup", action="store_true",
                    help="with --json: build each remix's image here and leave out of `matrix` the units whose every gate "
                         "job has a pass recorded (tools/verify/gate_cache.py); they are listed in `cached`")
    ap.add_argument("--json", action="store_true",
                    help="print the plan as one JSON object on stdout (the report goes to stderr) and exit; not with --run")
    ap.add_argument("--stamp-port", action="store_true",
                    help=f"record the port sources' digest at {PORT_STAMP} (make emu-cf, after its build) and exit")
    a = ap.parse_args(argv)
    if a.json and a.run:
        ap.error("--json prints the plan and runs nothing: not with --run")
    if a.lookup and not a.json:
        ap.error("--lookup is for --json")
    if a.stamp_port:
        stamp_port()
        return 0
    if a.paths is not None:
        merge_base, paths = None, sorted(set(a.paths))
    else:
        merge_base, paths = changed_paths(a.base)
    quick = not a.full
    report_to = sys.stdout
    if a.json:
        sys.stdout = sys.stderr
    if quick and a.jobs == 1:
        # the machine's gate slots no other session holds now, at least two
        # (a fixed 2 until 11 Oct 2026, with 60-70% of the CPU idle while
        # one remix's half ran alone); the slots still cap what runs at once
        a.jobs = max(2, slots.count() - len(slots.holders()))
    ctx = Context.from_registry(base=merge_base or a.base, all_remixes=a.all, quick=quick, include_tests=a.tests)
    rows = classify(paths, ctx)
    if merge_base:
        print(f"reach: {len(paths)} changed path{'s' if len(paths) != 1 else ''} against {a.base} ({merge_base[:10]})")
    for path, _, note in rows:
        print(f"  {path}" + (f"   [{note}]" if note else ""))
    if not rows:
        print("  (nothing changed)")
        if a.json:
            sys.stdout = report_to
            print(json.dumps(plan_json(a.base, merge_base, quick, a.jobs, [], []), indent=2))
        return 0
    print("\nremixes reached: " + (", ".join(remixes_reached(rows)) or "none"))
    print("\ngates, in order:")
    stress = os.environ.get("STRESS_SOURCE")
    items = plan(rows, accept_runs_check=bool(stress) and not quick, keys_of=ctx.keys_of)
    if quick:
        items = [it for it in items if it[0] != "accept"]
    if a.jobs > 1:
        items = sharded(items, a.jobs)
    else:
        items = gated_sharded(items)
    if a.only is not None:
        # a pack names its members as one-job units (the CI plan, entries(limit=None)); a unit of the capped plan
        # (`<job> +<n>`) is found as itself
        by_name = {e["name"]: e for e in entries(items, a.jobs, limit=None)}
        by_name.update({e["name"]: e for e in entries(items, a.jobs)})
        members = [n for n in a.pack.split(";") if n]
        if a.only not in by_name and members:
            missing = [n for n in members if n not in by_name]
            if missing:
                sys.exit(f"reach: --pack: no such unit {', '.join(map(repr, missing))} in this plan")
            by_name[a.only] = merge_units([by_name[n] for n in members])
            if by_name[a.only]["name"] != a.only:
                sys.exit(f"reach: --pack makes {by_name[a.only]['name']!r}, not {a.only!r}")
        if a.only not in by_name:
            sys.exit(f"reach: --only {a.only!r}: no such unit; this plan has " + (", ".join(map(repr, by_name)) or "none"))
        items = by_name[a.only]["items"]
    for kind, command, from_paths in items:
        why = from_paths[0] + (f" +{len(from_paths) - 1}" if len(from_paths) > 1 else "")
        print(f"  {command:56}  # {why}")
    if not items:
        print("  (none: no gate depends on what changed)")
    if any(k == "identity" for k, _, _ in items):
        print(f"  then: make check REMIX=<r> for each remix image_identity names (--run does this; the floor is {ctx.floor_note()})")
    print(f"\n{'QUICK' if quick else 'FULL'}: " + ("the carrying remixes (user-facing first), one floor remix, no identity, "
          f"no accept, {a.jobs} shards, nice 10; FULL=1 for the lot" if quick else "every gate the change reaches"))
    if any(k == "accept" for k, _, _ in items) and not stress:
        print("\nSTRESS_SOURCE is unset: point it at a local project (never committed) for the accept line"
              " (it then runs the accepted remixes' checks itself).")
    if a.json:
        sys.stdout = report_to
        print(json.dumps(plan_json(a.base, merge_base, quick, a.jobs, remixes_reached(rows), items, a.lookup), indent=2))
        return 0
    if not a.run:
        return 0
    print()
    results = []
    queue = list(items)
    if any(k in PORT_KINDS for k, _, _ in queue) and not any(k == "emu-cf" for k, _, _ in queue) and port_is_stale():
        print("reach: out/emu/ot_emu is missing or older than tools/emu/ot_emu: the port from the store first")
        queue.insert(0, ("emu-get", CMD["emu-get"][1], ["tools/emu/ot_emu"]))
    def overlap_tree(kind):
        """A scratch worktree of this tree for a build step that runs beside another."""
        path = ROOT / "out/overlap" / kind
        (ROOT / "out/overlap").mkdir(parents=True, exist_ok=True)
        check_shards.make_shard(path, ROOT / f"out/overlap/{kind}.setup.log")
        return path

    def run_command(kind, command, cwd=None):
        """-> (the command as run, its exit code, seconds); `cwd` a scratch
        tree of this one (overlap_tree) when the step runs beside another."""
        cmd = command.replace("${STRESS_SOURCE}", stress or "").replace("${BASE}", a.base)
        print(f"reach: running {cmd}", flush=True)
        t0 = time.monotonic()
        if quick and BACKGROUND:
            cmd = f"{BACKGROUND} {cmd}"      # nice 10: the performance cores, below the desktop
        env = dict(os.environ) if cwd is None else check_shards.clean_env()
        if a.no_cache:
            env["OCTABAM_GATE_CACHE"] = "0"
        # QUICK skips what a gate marks FULL only (verify_kits --quick); FULL runs it all
        env["OCTABAM_QUICK"] = "1" if quick else "0"
        # A command run in this tree holds one of the machine's gate slots
        # (tools/verify/slots.py); check_shards and accept take theirs per
        # job, so holding one around them could leave every slot held by
        # a parent waiting on its own children.
        own_slots = "check_shards.py" in command or kind == "accept"
        with (contextlib.nullcontext(env) if own_slots else slots.slot(f"reach {command}")) as env_slot:
            env.update({k: v for k, v in env_slot.items() if k == "OCTABAM_SLOT"})
            r = subprocess.run(cmd, shell=True, cwd=cwd or ROOT, env=env)
        return cmd, r.returncode, time.monotonic() - t0

    def record(command, cmd, rc, seconds):
        results.append((command, "ok" if rc == 0 else f"FAILED ({rc})", seconds))
        if rc:
            print(f"reach: FAILED ({rc}) {cmd}")
            # module_gates and check_shards record their own gates' and jobs'
            # failures; this records the step (selftest, refhash, docs, ...)
            gate_ledger.record(f"reach:{command}", "", f"exit {rc}")

    left_to_ci = []
    while queue:
        kind, command, _ = queue.pop(0)
        safe, note = vendor_safe(kind, command, shared_vendor())
        if note:
            print(f"reach: {note}", flush=True)
            if safe is None:
                left_to_ci.append(command)
                results.append((command, "LEFT TO CI", 0.0))
                continue
            command = safe
        if kind == "accept" and not stress:
            print(f"reach: BLOCKED {command}: STRESS_SOURCE is unset")
            if not a.keep_going:
                return 2
            results.append((command, "BLOCKED", 0.0))
            continue
        # Steps that do not depend on one another run together: the unit
        # tests, refhash, the bus gate, the shared half and the shards. The
        # steps that build (refhash, the bus gate, the shared half) write
        # out/ and read their own artifacts back, so the first stays in this
        # tree and each other one runs in a scratch copy of it
        # (check_shards.make_shard, out/overlap/); the shards already work
        # in their own worktrees. identity, the checks and accept stay in
        # order.
        group = [(kind, command)]
        if kind in OVERLAP:
            # one check_shards line in a group: two at once would share out/shards/
            while queue and (queue[0][0] in OVERLAP or is_shards(queue[0]) and not any(
                    is_shards((k, c, None)) for k, c in group)):
                group.append(queue.pop(0)[:2])
        if len(group) > 1:
            # the scratch trees are made inside each step's own thread (a
            # worktree, its submodules and a port boot take about a minute
            # the first time: made first they delayed every step)
            tasks, in_root = [], False
            for k, c in group:
                scratch = k in BUILDS and in_root
                in_root = in_root or k in BUILDS
                tasks.append((k, c, scratch))
            with cf.ThreadPoolExecutor(max_workers=len(tasks)) as ex:
                futures = [(c, ex.submit(lambda k=k, c=c, sc=sc: run_command(k, c, overlap_tree(k) if sc else None)))
                           for k, c, sc in tasks]
                done = [(c, f.result()) for c, f in futures]
            for c, (cmd, rc, secs) in done:
                record(c, cmd, rc, secs)
            if any(rc for _, (_, rc, _) in done) and not a.keep_going:
                return 1
            continue
        cmd, rc, secs = run_command(kind, command)
        record(command, cmd, rc, secs)
        if rc:
            if not a.keep_going:
                return 1
        elif kind == "identity":
            # The remixes whose image moved: their full check (and accept,
            # with STRESS_SOURCE) join the queue in the floor's place.
            changed = json.loads((ROOT / "out/identity/changed.json").read_text())
            extra = [cmd_check(r) for r in changed] + ([cmd_accept(r) for r in changed] if stress else [])
            done = {c for c, _, _ in results}
            before = len(queue)
            queue = [it for it in replan(queue, extra, stress, a.jobs, ctx.keys_of) if it[1] not in done]
            print(f"reach: identity names {len(changed)} changed remix{'es' if len(changed) != 1 else ''}"
                  + (": " + ", ".join(changed) if changed else "")
                  + f" -> {len(queue) - before:+d} gate{'s' if abs(len(queue) - before) != 1 else ''} in the queue")
    if left_to_ci:
        print("\nreach: NOT RUN here, left to CI (vendor/ is shared): " + "; ".join(left_to_ci))
    if a.keep_going:
        print("\nreach: results")
        for command, status, seconds in results:
            print(f"  {status:12} {seconds:7.0f} s  {command}")
    bad = [r for r in results if r[1] not in ("ok", "LEFT TO CI")]
    if bad:
        print(f"reach: {len(bad)} of {len(results)} gates did not pass")
        return 2 if all(r[1] == "BLOCKED" for r in bad) else 1
    print("reach: every gate passed" if not left_to_ci else
          f"reach: every gate that runs here passed; {len(left_to_ci)} left to CI")
    return 0


if __name__ == "__main__":
    sys.exit(main())
