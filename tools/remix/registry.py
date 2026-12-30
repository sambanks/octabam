"""Discovery of remix modules: the index.

Every directory under `modules/` holding a `manifest.py` that exports a
`MODULE` is a contribution; there is no central list. The registry refuses
duplicate keys; FX2 ids are settled per remix (`assign_ids`). Directories
whose name starts with `_` or `.` are skipped (`modules/_template/`).

The stock FX2 effects (tools/remix/stock.py) are registered alongside under
their own keys ("FILTER", "CHORUS", ...), so a remix keeps one in the
chooser by listing it as it lists a module. They are Kind.STOCK: no code,
no clone, no words; the build writes only their chooser row.
"""

from __future__ import annotations

import os
import pathlib
import dataclasses
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401  (every tools/ dir on sys.path)

from remix import schema  # noqa: E402
from remix.schema import NO_FALLBACK, on_the_bus  # noqa: E402

REMIX_SWITCH = "REMIX SWITCH"
MEMORY = "MEMORY"
HOOKS = "HOOKS"


def hooks_needed(known, keys) -> bool:
    """Does a selection of module `keys` need HOOKS: does one of its bridges
    have two participants among them (modules/hooks)?"""
    h = known.get(HOOKS)
    if h is None or h.select is None:
        return False
    sel = h.select(frozenset(keys))
    return bool(sel["linked"] or sel["overrides"])     # a codeless bridge only overrides
MODULES_DIR = ROOT / "modules"

_cache: dict[str, object] | None = None
_defaulted: tuple[dict, dict] | None = None


def _exec(path: pathlib.Path, modname: str):
    """Execute a manifest or remix file, ALWAYS from the source on disk.

    Deliberately not importlib's file loader. That one caches bytecode and
    validates the cache on the source's size and its mtime IN WHOLE SECONDS,
    so an edit that lands in the same second and does not change the file's
    length is ignored -- and "change one hex digit in a manifest" is exactly
    that edit. The build then silently uses the previous declaration.

    Found here by flipping an fx2 id to 0x06 to test the ledger, flipping it
    back, and watching the build keep refusing. On a manifest that is not a
    stale cache, it is a firmware image that does not match its own source.
    """
    ns = types.ModuleType(modname)
    ns.__file__ = str(path)
    exec(compile(path.read_text(), str(path), "exec"), ns.__dict__)
    return ns


def _load_one(manifest: pathlib.Path):
    # Manifests say `from remix.schema import ...`, so tools/ must be
    # importable no matter who called us -- the build script, a verify tool
    # run standalone, or `python3 -m`.
    tools = str(ROOT / "tools")
    if tools not in sys.path:
        sys.path.insert(0, tools)
    mod = _exec(manifest, f"remix_manifest_{manifest.parent.name}")
    if not hasattr(mod, "MODULE"):
        raise SystemExit(f"{manifest} defines no MODULE")
    return mod.MODULE


def modules() -> dict[str, object]:
    """Every discovered module, keyed by its build key (e.g. "REVERB SERVER")."""
    global _cache
    if _cache is not None:
        return _cache
    found: dict[str, object] = {}
    seen_dirs: dict[str, str] = {}
    seen_ids: dict[int, str] = {}
    for d in sorted(MODULES_DIR.iterdir()) if MODULES_DIR.is_dir() else []:
        if not d.is_dir() or d.name.startswith(("_", ".")):
            continue
        manifest = d / "manifest.py"
        if not manifest.exists():
            continue
        m = _load_one(manifest)
        if m.name != d.name:
            raise SystemExit(f"{manifest}: declares name {m.name!r} but lives "
                             f"in modules/{d.name}/")
        if m.key in found:
            raise SystemExit(f"two modules claim the key {m.key!r}: "
                             f"{seen_dirs[m.key]} and {d.name}")
        if m.menu is not None:
            # Two modules may prefer one id; `assign_ids` settles it per remix.
            seen_ids.setdefault(m.menu.fx2_id, d.name)
        seen_dirs[m.key] = d.name
        found[m.key] = m
    from remix import stock
    for m in stock.MODULES:
        if m.key in found:
            raise SystemExit(f"module {seen_dirs[m.key]} claims the key "
                             f"{m.key!r}, which is a stock effect's")
        if m.menu.fx2_id in seen_ids:
            # A DECLARED replacement is allowed to share the id -- that is
            # what it declared. It must name THIS effect, though: replacing
            # LO-FI while sitting on PHASER's id is a typo that would
            # otherwise ship.
            other = found.get(seen_ids[m.menu.fx2_id]) or \
                next((x for x in found.values()
                      if x.menu is not None
                      and x.menu.fx2_id == m.menu.fx2_id), None)
            rep = other.menu.replaces if (other is not None
                                          and other.menu is not None) else None
            if rep != m.key:
                raise SystemExit(
                    f"module {seen_ids[m.menu.fx2_id]} claims FX2 id "
                    f"0x{m.menu.fx2_id:02x}, which is stock {m.key}'s -- the "
                    f"dispatch tables are shared with FX1, so it would hijack "
                    f"that effect on both menus"
                    + (f" (it declares replaces={rep!r}, not {m.key!r})"
                       if rep else ""))
            found[m.key] = m
            continue
        seen_ids[m.menu.fx2_id] = m.key
        found[m.key] = m
    bad = validate_keys(found)
    if bad:
        raise SystemExit("\n".join(bad))
    _cache = found
    return found


def validate_keys(mods: dict[str, object]) -> list[str]:
    """Every module key a manifest names -- in `conflicts`, `requires` or an
    Override -- must be a module's. A typo in `requires` refuses every remix
    carrying the module; one in `conflicts` would never refuse anything."""
    bad = []
    for m in mods.values():
        named = [("conflicts", k) for k, _why in getattr(m, "conflicts", ())]
        named += [("requires", k) for k in getattr(m, "requires", ())]
        named += [("overrides", o.module) for o in getattr(m, "overrides", ())]
        named += [("dsp_overrides", o.module) for o in getattr(m, "dsp_overrides", ())]
        for field, key in named:
            if key not in mods:
                bad.append(f"{m.name}: {field} names {key!r}, which no module has")
    return bad


def by_key(key: str):
    try:
        return modules()[key]
    except KeyError:
        raise SystemExit(f"no module with key {key!r} -- have "
                         f"{sorted(modules())}")


def by_name(name: str):
    for m in modules().values():
        if m.name == name:
            return m
    raise SystemExit(f"no module named {name!r}")


def asm(key_or_name: str) -> str:
    """A module's DSP source, repo-relative.

    Tools ask for this rather than spelling the path, so moving a module's
    source is a one-line change in its manifest instead of a sweep through
    every wrapper -- which is how those paths went stale before.
    """
    for m in modules().values():
        if key_or_name in (m.key, m.name):
            if m.dsp is None:
                raise SystemExit(f"module {key_or_name!r} has no DSP source")
            return m.dsp.asm
    raise SystemExit(f"no module {key_or_name!r}")


def asm_by_stem() -> dict[str, pathlib.Path]:
    """Source filename stem -> absolute path, for tools that key by filename."""
    return {pathlib.Path(m.dsp.asm).stem: ROOT / m.dsp.asm
            for m in modules().values() if m.dsp is not None}


def short_branch_stems() -> frozenset[str]:
    """Source filename stems of the sections assembled with `dsp_asm -short`
    (schema.DspSection.short_branches), for tools that key by filename."""
    return frozenset(pathlib.Path(m.dsp.asm).stem for m in modules().values()
                     if m.dsp is not None and m.dsp.short_branches)


def by_id(fx2_id: int):
    for m in modules().values():
        if m.menu is not None and m.menu.fx2_id == fx2_id:
            return m
    return None


REMIXES_DIR = ROOT / "remixes"
# Three roots. remixes/<name>/ is the project's own remix for a card;
# remixes/test/<name>/ carries one module for that module's gates (`make
# check REMIX=<name>`); remixes/community/<name>/ is a contributor's own
# selection for a card (CONTRIBUTING.md "Remixes"). A name is unique across
# all three, and every tool takes it bare.
TEST_DIR = REMIXES_DIR / "test"
COMMUNITY_DIR = REMIXES_DIR / "community"
REMIX_ROOTS = (REMIXES_DIR, TEST_DIR, COMMUNITY_DIR)
# There is no default remix. Every tool takes the selection from its
# argument or $REMIX and refuses without one (`remix(None)` below); a gate
# that needs a particular image asks for it by requirement (`fixture`).
# Until 27 Sep 2026 `make` defaulted to the rig and `tools/*.py` to `bus`.
NO_REMIX = ("no remix selected: pass REMIX=<name> (or the remix argument); "
            "`make modules` lists them")


def remix_dir(name: str) -> pathlib.Path | None:
    """The directory holding remixes/<name>/remix.py,
    remixes/test/<name>/remix.py or remixes/community/<name>/remix.py; None
    for a flat scratch file. Refuses a name present under two roots."""
    hits = [r / name for r in REMIX_ROOTS if (r / name / "remix.py").exists()]
    if len(hits) > 1:
        raise SystemExit(f"remix {name!r} exists under more than one root: "
                         + " and ".join(str(h.relative_to(ROOT)) for h in hits))
    return hits[0] if hits else None


def is_test(name: str) -> bool:
    """True for a remix under remixes/test/."""
    d = remix_dir(name)
    return d is not None and d.parent == TEST_DIR


def is_community(name: str) -> bool:
    """True for a remix under remixes/community/."""
    d = remix_dir(name)
    return d is not None and d.parent == COMMUNITY_DIR


def remix_path(name: str) -> pathlib.Path:
    """The remix.py under any root (remix_dir); or the flat
    remixes/<name>.py the TUI and the selftest write as scratch."""
    d = remix_dir(name)
    return d / "remix.py" if d is not None else REMIXES_DIR / f"{name}.py"


def declared_image_name(name: str) -> str:
    """The remix's `image_name` (schema.Remix), or "" when it declares none, read
    from its remix.py alone: no module is loaded, so brain.image_name can ask it
    while the manifests themselves are loading."""
    f = remix_path(name)
    if not f.exists():
        return ""
    mod = _exec(f, f"remix_sel_{name}")
    return getattr(getattr(mod, "REMIX", None), "image_name", "")


def remix(name: str | None):
    """Load the remix's remix.py (remix_path) and return its REMIX. None refuses."""
    if not name:
        raise SystemExit(NO_REMIX)
    f = remix_path(name)
    if not f.exists():
        raise SystemExit(f"no remix {name!r} -- have {sorted(remix_names())}")
    tools = str(ROOT / "tools")
    if tools not in sys.path:
        sys.path.insert(0, tools)
    mod = _exec(f, f"remix_sel_{name}")
    if not hasattr(mod, "REMIX"):
        raise SystemExit(f"{f} defines no REMIX")
    r = mod.REMIX
    known = modules()
    for k in r.modules:
        if k not in known:
            raise SystemExit(f"remix {name!r} selects unknown module {k!r} -- "
                             f"have {sorted(known)}")
    # ⚠️ THE FIRMWARE'S OWN NONE IS ONLY SAFE WHEN THERE IS NO BUS. An
    # unassigned track then runs nothing at all -- including the housekeeping
    # block -- and a remix with a server on one core and no participant on
    # core 0 would leave the rotation frozen and the accumulators uncleared.
    # With neither a server nor a client in the image there is no bus to
    # keep, so the question does not arise. See schema.NO_FALLBACK for the
    # whole argument and for why it cannot be settled by a local test.
    if r.fallback == NO_FALLBACK:
        on_bus = [k for k in r.modules if on_the_bus(known[k])]
        if on_bus:
            raise SystemExit(
                f"remix {name!r}: fallback {NO_FALLBACK!r} is only for a remix "
                f"with no bus participant, and this one has "
                f"{', '.join(sorted(on_bus))} -- an unassigned track would run "
                f"nothing, so nobody would flip the rotation or clear the "
                f"accumulators. Use fallback=\"SEND\".")
    # A STOCK EFFECT CANNOT BE THE FALLBACK. The build places no code for it,
    # and id 0 is also FX1 NONE, so aliasing id 0 to stock code runs that
    # effect on every empty FX1 slot (docs/contributing/FAILURE_MODES.md,
    # "Sequencer stuck at play with a stock fallback").
    if r.fallback in known and known[r.fallback].is_stock:
        raise SystemExit(
            f"remix {name!r}: fallback {r.fallback!r} is a stock effect -- use "
            f"\"NONE\", \"SEND\" or a module the remix carries.")
    # AN FX1-ONLY MODULE ON THE FX1 CHOOSER TAKES NO FX2 ROW.
    # Claims.fx1_only is the module's promise that an FX2 instance runs dry,
    # so an FX2 row for it would be a row that does nothing; the build's
    # `hidden` mechanism already removes a row while keeping the names of a
    # module that is on FX1 (schema.Remix.blanked). Derived here, once, so
    # every remix that lists a station gets it without spelling it out.
    # The claim is read from the module bound to the remix's settings: a
    # station's SLOTS = FX1+FX2 lifts fx1_only (tools/remix/stations.py).
    live = bound(r)
    auto = tuple(k for k in r.modules
                 if k in r.fx1 and k not in r.hidden
                 and live[k].claims is not None and live[k].claims.fx1_only)
    if auto:
        r = dataclasses.replace(r, hidden=r.hidden + auto)
    # REMIX SWITCH WITH EVERY BRAIN: the BRAIN pane lists the card's images in
    # /BRAIN/REMIXES/ and boots one without writing the flash (modules/remix-switch,
    # sanderlegit). Appended last, so no remix's chooser order moves; a
    # ColdFire module and a DSP park pinned in dead vectors, it takes no FX2
    # id and no region word.
    if schema.BRAIN_KEY in r.modules and REMIX_SWITCH not in r.modules and REMIX_SWITCH in known:
        r = dataclasses.replace(r, modules=r.modules + (REMIX_SWITCH,))
    # A JOINED PAIR'S BRIDGE (schema.Module.joins): a selection holding every
    # key it joins takes the bridge. Its own requires are the remix's to
    # carry, so a selection without them is refused by the ledger by name.
    for jb in known.values():
        if jb.joins and jb.key not in r.modules and set(jb.joins) <= set(r.modules):
            r = dataclasses.replace(r, modules=r.modules + (jb.key,))
    # HOOKS WITH EVERY BRIDGED PAIR: when two selected modules claim one stock
    # site that a bridge in modules/hooks joins, HOOKS owns the site and calls
    # both (schema.Override). Appended before MEMORY: its bridge is a DRAM unit.
    if HOOKS not in r.modules and HOOKS in known and hooks_needed(known, r.modules):
        r = dataclasses.replace(r, modules=r.modules + (HOOKS,))
    # MEMORY WITH EVERY DRAM UNIT: the platform's arena reserve, sized from
    # what the remix's modules claim (modules/memory). Appended last; it has
    # no code, so nothing it selects moves.
    if MEMORY not in r.modules and MEMORY in known and any(
            u.dram for k in r.modules for u in getattr(known[k], "linked", ())):
        r = dataclasses.replace(r, modules=r.modules + (MEMORY,))
    fx2_order(r, known)                 # refuses an fx2 that is not every FX2 row once
    return r


def fx2_order(r, mods) -> list[str]:
    """The FX2 chooser's rows in panel order: `Remix.fx2` when the remix sets
    it, else its menu modules in `modules` order. A hidden module has no row.
    The ONE definition the build and every verifier share; it refuses an fx2
    that leaves out a row or names a module with none."""
    hidden = getattr(r, "hidden", ())
    rows = [k for k in r.modules if mods[k].menu is not None and k not in hidden]
    fx2 = getattr(r, "fx2", ())
    if not fx2:
        return rows
    missing = [k for k in rows if k not in fx2]
    extra = [k for k in fx2 if k not in rows]
    if missing or extra:
        raise SystemExit(
            f"remix {r.name!r}: fx2 lists every FX2 row exactly once"
            + (f"; it leaves out {', '.join(missing)}" if missing else "")
            + (f"; {', '.join(extra)} has no FX2 row" if extra else ""))
    return list(fx2)


def name_tag(r) -> bool:
    """Whether names whose MenuEntry asks for it (`build_tag`) carry the build
    number: the remix's `name_tag`, or any build run with NAMETAG=1."""
    return os.environ.get("NAMETAG") == "1" or r.name_tag


def remix_names() -> list[str]:
    """Every remix under the three roots, plus the flat scratch files at the
    top level. remixes/test/ and remixes/community/ have no remix.py of their
    own, so the top-level walk skips them; a name under two roots is refused."""
    if not REMIXES_DIR.is_dir():
        return []
    names: set[str] = set()
    for root in REMIX_ROOTS:
        if not root.is_dir():
            continue
        for d in root.iterdir():
            if not d.is_dir() or d.name.startswith(("_", ".")) or not (d / "remix.py").exists():
                continue
            if d.name in names:
                remix_dir(d.name)   # raises, naming both
            names.add(d.name)
    names |= {f.stem for f in REMIXES_DIR.glob("*.py")
              if not f.name.startswith("_")}
    return sorted(names)


def defaulted() -> dict[str, object]:
    """Every module bound to its own Apply.BUILD settings' defaults (an
    Option as its label): the module a remix that sets none of them builds.
    What the compatibility matrix and the remixer judge, so a module whose
    unbound declaration is a non-default form (CX OSC's PLACE=CAVE cave)
    is not refused for a form the default build never takes.

    Memoised on the `modules()` dict it was built from, as `modules()` is;
    the remixer calls it on every redraw."""
    global _defaulted
    mods = modules()
    if _defaulted is not None and _defaulted[0] is mods:
        return _defaulted[1]
    out = {}
    for k, m in mods.items():
        vals = {}
        for st in m.settings:
            if st.apply is schema.Apply.BUILD:
                v = st.default
                if isinstance(st.kind, schema.Option) and isinstance(v, int):
                    v = st.kind.labels[v]
                vals[st.name] = v
        out[k] = m.bind(vals) if vals and m.variant is not None else m
    _defaulted = (mods, out)
    return out


def bound(r) -> dict[str, object]:
    """Every module, with each selected one bound to the remix's
    Apply.BUILD settings (schema.Module.bind). The build and every check
    that reads a selected module's code take modules from here."""
    from remix import brain
    mods = modules()
    bad = brain.check_remix(r, mods)
    if bad:
        raise SystemExit(f"remix {r.name!r}: " + "; ".join(bad))
    vals = brain.build_values(r, mods)
    knobs = brain.defaults_by_module(r, mods)
    sel = set(r.modules)
    fixed: dict[str, dict[str, object]] = {}
    for res, st in brain.resolve(r, mods):
        if not res.runtime:
            fixed.setdefault(res.module, {})[res.name] = (
                st.kind.labels[res.value] if hasattr(st.kind, "labels") else res.value)
    out = {}
    for k, m in mods.items():
        if k in vals:
            m = m.bind(vals[k])
        if k in knobs:
            m = dataclasses.replace(m, **brain.apply_defaults(m, knobs[k]))
        if m.dsp_if is not None and m.dsp is not None and k in sel:
            if not m.dsp_if(fixed.get(k, {})):
                m = dataclasses.replace(m, dsp=None)
        if m.select is not None and k in sel:
            m = schema.apply_select(m, sel)
        out[k] = m
    return assign_ids(r, out)


def assign_ids(r, mods: dict[str, object]) -> dict[str, object]:
    """Resolve each selected module's FX2 id for this remix.

    `MenuEntry.fx2_id` is the id a module prefers. Stock rows and modules
    with `replaces` carry a stock effect's id and keep it. Of the other
    selected modules, those that prefer an id nobody else here prefers keep
    it; where several prefer one id, the first by key keeps it and the rest
    take the lowest free id of the remix's id space. A remix whose modules
    all prefer distinct ids below 32 is unchanged. Modules not selected keep
    their preferred id.

    A module in `Remix.fx1` takes an id below 32 in either space: FX1's own
    id tables keep 32 entries. In a 32-id remix every module does.
    """
    pool = schema.FREE_FX2_IDS_64 if r.id_space == 64 else schema.FREE_FX2_IDS
    sel = [mods[k] for k in r.modules if mods[k].menu is not None]
    taken = {m.menu.fx2_id for m in sel if m.is_stock or m.menu.replaces}
    free = [i for i in pool if i not in taken]
    movable = sorted((m for m in sel if not (m.is_stock or m.menu.replaces)),
                     key=lambda m: m.key)
    low = set(schema.FREE_FX2_IDS)
    given: dict[str, int] = {}
    pinned = dict(getattr(r, "ids", {}) or {})
    for m in movable:
        if m.key in pinned:
            if pinned[m.key] not in free:
                raise SystemExit(f"remix {r.name!r}: ids pins {m.key!r} to 0x{pinned[m.key]:02x}, "
                                 f"which a stock effect holds or another pin took")
            free.remove(pinned[m.key])
            given[m.key] = pinned[m.key]
    for m in movable:
        if m.key in given:
            continue
        want = m.menu.fx2_id
        if want in free and (want in low or m.key not in r.fx1):
            free.remove(want)
            given[m.key] = want
    for m in movable:
        if m.key in given:
            continue
        pick = [i for i in free if i in low or m.key not in r.fx1]
        if not pick:
            raise SystemExit(
                f"remix {r.name!r}: no free FX2 id for {m.name}; the image "
                f"holds at most {len(pool)} modules that are not stock effects"
                + ("" if r.id_space == 64 else " (id_space=64 raises that)"))
        given[m.key] = pick[0]
        free.remove(pick[0])
    out = dict(mods)
    for k, i in given.items():
        if i != mods[k].menu.fx2_id:
            out[k] = dataclasses.replace(
                mods[k], menu=dataclasses.replace(mods[k].menu, fx2_id=i))
    return out


def selected(r) -> list:
    """The remix's modules, in its declared order, bound to its settings."""
    b = bound(r)
    return [b[k] for k in r.modules]


def fixture(*keys: str, grains: int | None = None) -> str:
    """The name of the smallest remix carrying every module in `keys` (fewest
    modules, then name), for a gate that needs a particular image rather
    than the selected one: the one-aux rig for the bus gates, the plain
    two-server image for the two-core gate. `grains` pins Remix.grains. Refuses, naming the requirement, when no remix fits."""
    fits = []
    for name in remix_names():
        r = remix(name)
        if not set(keys) <= set(r.modules):
            continue
        if grains is not None and r.grains != grains:
            continue
        fits.append((len(r.modules), name))
    if not fits:
        raise SystemExit(f"no remix carries {', '.join(keys)}"
                         + (f" at {grains} grains" if grains is not None else ""))
    return min(fits)[1]
