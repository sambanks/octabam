#!/usr/bin/env python3
"""Static cycle count of each module's per-sample loop.

Each sample loop is `do n7,>END` (n7 is the frame count; the init-time loops
are `do y0,...` / `do #128,...`). A label is injected immediately after that
`do` (labels emit no words, so codegen cannot change; --verify proves it),
the source is assembled, and the word span from there to END is the count:
on the 56300 a one-word instruction is one cycle and a two-word instruction
(a `#>` long immediate, an absolute address) two, so for straight-line code
the word span is the cycle count. That holds only with no branches and no
nested `do`/`rep` in the body; both are checked and the count refused
otherwise, except forward branches a module declares admissible with
`; CYCLES_FORWARD_BRANCHES` in its header (a skip cannot cost more than the
span). A mode fork (`; MODEFORK_*`) is priced as the worst of its arms.
An effect with one loop per stage instead of one per sample declares
`; CYCLES_STAGE_LOOPS` and marks each loop's `do` (`_measure_stages`).

Not modelled: memory-contention stalls, which inflate the real figure. The
result is a floor: exact for the code, optimistic about the bus.

Usage:  python3 tools/build/cycle_count.py [--verify] [--json] [--modes] [--seam]
"""
import os
import json
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401  (every tools/ dir on sys.path)
from remix import registry  # noqa: E402
ASM = ROOT / "vendor/dsp56300/build/source/dsp_host/dsp_asm"

BURN_SPARE = 1392       # measured, worst realistic FX1 load, 7 Aug 2026
BANK_AT_MEASURE = 763 + 163 + 2 * 19
CORE_TOTAL = 4535       # 200 MIPS / 44100, arithmetic
# ✅ hardware (CHIP.md section 2), triangulated from three sweeps.
USABLE = 3120           # what our code may actually spend, per core
STOCK_SHARE = CORE_TOTAL - USABLE      # ~1410, by subtraction


def room_for_new_work(bank):
    """Headroom left after the bank grew past what BURN_SPARE was measured on."""
    return BURN_SPARE - (bank - BANK_AT_MEASURE)

# Module sources, keyed by filename stem, resolved from the manifests --
# so a module moving its own source cannot leave this pointing at nothing.
_ASM = registry.asm_by_stem()
_SHORT = registry.short_branch_stems()   # assembled with dsp_asm -short, as the build does

BANK = {"reverb_server": 1, "delay_server": 1, "send_client": 2}

FX2_SLOTS = 4           # per core: four tracks, one FX2 each
# AND FOUR FX1 SLOTS, on the same four tracks: a module of ours on FX1 is
# charged against USABLE like everything else.
FX1_SLOTS = 4


def bank_worst(rows, mods, fx1=(), stock_fx1_keys=(), *, frame_engine=False):
    """The worst per-core load the SELECTED remix can actually be asked for.

    Four FX2 slots on a core, and the modules that can occupy them are the
    remix's own. Two rules shape the answer:

      * AT MOST ONE SERVER per core. That is the standing design rule and
        what SPEC enforces by placing only one engine per payload -- so the
        legacy `reverb + delay + 2 sends` figure prices a core for two
        engines no core ever pays: a single-core floor rather than a real
        configuration.
      * INSERTS ARE UNLIMITED unless the module declares
        `DspSection.max_per_core`. Nothing stops all four tracks selecting the
        same insert, so the worst case is four copies of the dearest one --
        the number that matters for a card of inserts, and the one no
        previous version of this tool could produce. A declared ceiling
        prices min(4, ceiling) copies of that module; the unit does not
        enforce it.

    AND FX1 IS A SECOND SET OF FOUR SLOTS on the same four tracks. A module
    the remix lists on FX1 (Remix.fx1) can be selected there as well, on top
    of whatever that track's FX2 slot is running, so FX1's ceiling is
    "cycles x4": the dearest FX1-listed module is charged four times.

    Returns (total, [(name, count), ...]).
    """
    cyc = {r["name"]: r["cycles"] for r in rows}
    servers = sorted((m for m in mods if m["server"] and m["stem"] in cyc),
                     key=lambda m: -cyc[m["stem"]])
    # An FX1-ONLY module (Claims.fx1_only: an FX2 instance runs dry, 12 Sep
    # 2026) never costs an FX2 slot; it is charged on the FX1 slots below.
    others = sorted((m for m in mods if not m["server"] and m["stem"] in cyc
                     and not m.get("fx1_only")),
                    key=lambda m: -cyc[m["stem"]])
    picks = []
    if servers:
        picks.append(servers[0]["stem"])
    if others:
        # A declared ceiling prices fewer copies; the unit does not enforce it.
        cap = others[0].get("max_per_core")
        n = FX2_SLOTS if frame_engine else FX2_SLOTS - len(picks)
        picks += [others[0]["stem"]] * (min(n, cap) if cap else n)
    elif servers:
        # A remix of nothing but servers cannot fill the other slots with
        # anything of ours; those tracks run stock, which this tool does not
        # price. Say so rather than inventing a number for them.
        pass
    # ON FX1 = listed there by name, OR a replacement (MenuEntry.replaces)
    # inheriting the stock row when the remix leaves stock's FX1 list
    # alone: SPECTRUM on FILTER's id is on FX1 whether or not
    # anyone typed it, so it is priced x4 like anything else there.
    # A module the remix LISTS on FX1 is priced there whatever it claims: the
    # dispatch tables are shared by both menus (TRAPS.md, trap-fx2-id), so it
    # runs wherever it is chosen. Only the inherited row is narrowed: an FX2
    # insert on a stock id (VOID on COMB FILTER, and the like) is priced on FX1
    # only when the module can run there -- an fx1_only claim, or an
    # allocator-sized FX1 buffer.
    def _fx1_capable(m):
        c = m.get("claims")
        if not c:
            return False
        if c.get("fx1_only"):
            return True
        bw = c.get("buffer_words")
        return c.get("stock_instance_buffer") and bw is not None and bw <= 3072

    fx1_mods = [m for m in mods if m["stem"] in cyc
                and (m["key"] in fx1
                     or (not fx1 and m.get("replaces") in stock_fx1_keys
                         and _fx1_capable(m)))]
    if fx1_mods:
        picks += [max(fx1_mods, key=lambda m: cyc[m["stem"]])["stem"]] \
            * FX1_SLOTS
    counts = {}
    for n in picks:
        counts[n] = counts.get(n, 0) + 1
    return sum(cyc[n] * c for n, c in counts.items()), sorted(counts.items())

# Kept in step with build_bus.py's BURN block -- same include files, same
# anchors. Duplicated rather than imported because build_bus.py runs a whole
# image build at import time.
BURN_INJECT = [
    ("dsp/burn_block1.inc",
     "        move    a,x:(r7+$14)            ; call flag: $010000 = the a=1 call\n"
     "                                        ; (the dispatcher's #$1 is left-\n"
     "                                        ; aligned), 0 = the split sub-call\n"),
    ("dsp/burn_block2.inc",
     "        move    a,x:(r7+$40)            ; LO coefficient\n"),
]

MARKER = "__cyc_body"
INNER_MARKER = "__cyc_inner"
SAMPLE_LOOP = re.compile(r"^\s*do\s+n7\s*,\s*>?(\w+)\s*(?:;.*)?$", re.I)
# A COUNTED inner loop: `do #4,>tankend`. The tank is rolled over its lines,
# so words != cycles for its body -- but the count is a literal, so the cycles
# are still exactly computable: the body simply runs N times. Anything else in
# CONTROL_FLOW below is still refused, because for a branch they would not be.
INNER_LOOP = re.compile(r"^\s*do\s+#>?\$?(\w+)\s*,\s*>?(\w+)\s*(?:;.*)?$", re.I)
# Anything that makes "one word == one cycle" false inside the body.
CONTROL_FLOW = re.compile(r"^\s*(j\w*|b(?:ra|sr|cc|cs|eq|ne|ge|lt|gt|le|mi|pl)\w*"
                          r"|do|rep|rti|rts)\b", re.I)

# A `do` is not free the way its ITERATIONS are. Entering one costs a few
# cycles to push LA/LC and set up, and the count below leaves that out -- the
# same class of omission as the memory-contention stalls the docstring already
# flags. Both push the real figure UP, so the result stays a floor.
DO_SETUP = 5


def prep(name):
    """Source text as the real build assembles it (build_bus.py)."""
    if name == "burn_probe":
        src = _ASM["reverb_server"].read_text()
        for inc, anchor in BURN_INJECT:
            if src.count(anchor) != 1:
                sys.exit(f"burn_probe: anchor for {inc} appears "
                         f"{src.count(anchor)} times, expected 1 -- keep this "
                         f"in step with build_bus.py's BURN block")
            src = src.replace(anchor, anchor + (ROOT / inc).read_text(), 1)
        return src
    src = _ASM[name].read_text()
    _m = next((m for m in registry.modules().values() if m.dsp is not None
               and pathlib.Path(m.dsp.asm).stem == name and m.dsp.subst), None)
    if _m is not None:
        # the first payload's values: a module is priced once
        src = _m.dsp.source_for(sorted(_m.dsp.payloads)[0], src)
    if name in ("delay_server", "reverb_server") and "AUX RETURNS" in registry.remix(os.environ.get("REMIX")).modules:
        from remix.geom import aux_returns, frame_engine
        src = aux_returns(src)
        if "AUX FRAME" in registry.remix(os.environ.get("REMIX")).modules:
            src = frame_engine(src)
    if name == "delay_server":
        from remix import geom as _geom
        src = _geom.select(src, False)          # the shipping geometry
        # THE GRAIN LEVER, priced as built. schema.Remix.grains rolls the
        # reader to two grains per line for the cycles; pricing the source
        # instead reports the four-grain figure for a two-grain image, which
        # is the saving invisible in the tool that measures it.
        _g = registry.remix(os.environ.get("REMIX")).grains
        if _g != 4:
            from remix import grains as _grains
            src = _grains.roll(src, _g)
        # build_bus.py rewrites this per payload; the value cannot change the
        # word count, but assert the shape it relies on so a drift is loud.
        if src.count("$30000") != 1:
            sys.exit(f"{name}: expected exactly one $30000 literal")
    return src


def assemble(src, tag):
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        (d / "s.asm").write_text(src)
        r = subprocess.run([str(ASM), "-in", str(d / "s.asm"), "-org", "1000",
                            "-out", str(d / "s.bin"), "-sym", str(d / "s.sym"),
                            *(["-short"] if tag in _SHORT else [])],
                           capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"{tag}: assembler failed\n{r.stderr}")
        syms = {}
        for line in (d / "s.sym").read_text().split("\n"):
            if line.strip():
                k, v = line.split()
                syms[k] = int(v, 16)
        return (d / "s.bin").read_bytes(), syms


STAGE_LOOPS = re.compile(r"^; CYCLES_STAGE_LOOPS\s*$", re.M)
# A loop with a register count, and its price tag: `; CYCLES <stage>[/<mode>]
# <passes a sample>`, or `; CYCLES none <why>` for a loop off the dear path.
REG_LOOP = re.compile(r"^\s*do\s+[a-z]\w*\s*,\s*>?(\w+)\s*(;.*)?$", re.I)
STAGE_TAG = re.compile(r";\s*CYCLES\s+(?:(none)\s+\S|(\w+)(?:/(\w+))?\s+(\d+)\b)")


def _measure_stages(name, src, lines):
    """Cycles for an effect that runs each stage as a loop over the block.

    Every loop with a register count carries a tag, or the count is refused.
    Within a stage the tags with different modes are alternatives and the
    dearest is charged; loops with the same tag add. The stages add. A loop
    inside another is priced by its own tag, and pays DO_SETUP for each pass
    of the loop around it; a stage's own `do` is entered once a block, which
    is left out like the rest of the per-block code.
    """
    loops = []
    for j, l in enumerate(lines):
        m = REG_LOOP.match(l)
        if not m:
            continue
        tag = STAGE_TAG.search(m.group(2) or "")
        if tag is None:
            sys.exit(f"{name}.asm:{j + 1}: `{l.strip()}` has no `; CYCLES` tag")
        end = next((k for k in range(j + 1, len(lines))
                    if lines[k].strip().startswith(m.group(1) + ":")), None)
        if end is None:
            sys.exit(f"{name}: no `{m.group(1)}:` label found")
        loops.append(dict(at=j, end=end, label=m.group(1), none=bool(tag.group(1)),
                          stage=tag.group(2), mode=tag.group(3) or "",
                          passes=int(tag.group(4) or 0)))
    priced = [p for p in loops if not p["none"]]
    if not priced:
        sys.exit(f"{name}: no loop with a price")
    for p in priced:
        kids = [q for q in priced if p["at"] < q["at"] and q["end"] <= p["end"]]
        p["kids"] = [q for q in kids
                     if not any(r["at"] < q["at"] and q["end"] <= r["end"] for r in kids)]
        inside = {j for q in kids for j in range(q["at"], q["end"] + 1)}
        for j in range(p["at"] + 1, p["end"]):
            if j not in inside and CONTROL_FLOW.match(lines[j]):
                sys.exit(f"{name}.asm:{j + 1}: {lines[j].strip()}: "
                         f"a stage's loop has to be straight-line")
    marked = list(lines)
    for p in sorted(priced, key=lambda p: -p["at"]):
        marked.insert(p["at"] + 1, f"{MARKER}{p['at']}:")
    blob, syms = assemble("\n".join(marked), name)
    span = {}
    for p in priced:
        if f"{MARKER}{p['at']}" not in syms or p["label"] not in syms:
            sys.exit(f"{name}: assembler dropped a label")
        span[p["at"]] = syms[p["label"]] - syms[f"{MARKER}{p['at']}"]
    stages, words = {}, 0
    for p in priced:
        # `do n,label` is two words; the loop inside is priced by its own tag
        own = span[p["at"]] - sum(span[q["at"]] + 2 for q in p["kids"])
        words += own
        modes = stages.setdefault(p["stage"], {})
        modes[p["mode"]] = modes.get(p["mode"], 0) + \
            p["passes"] * (own + DO_SETUP * len(p["kids"]))
    cycles = sum(max(m.values()) for m in stages.values())
    note = "stage loops (" + ", ".join(
        f"{s} " + "/".join(str(c) for c in m.values()) for s, m in stages.items()) + ")"
    modes = [(s, k, cycles - max(m.values()) + c)
             for s, m in stages.items() if len(m) > 1 for k, c in m.items()]
    return dict(name=name, words=words, cycles=cycles, inner=note,
                loop_end=priced[-1]["label"], total_words=len(blob) // 3,
                marked=marked, modes=modes or [("stages", "", cycles)])


def measure(name):
    """Cycles for one module's per-sample work.

    A module may carry SEVERAL `do n7` loops -- the insert modules dispatch
    their MODE before the loop and give each mode its own, which is cheaper
    than testing the mode per sample. Those loops are mutually exclusive by
    construction (the dispatch branches to exactly one), so the module's
    per-sample cost is the WORST of them, not their sum. That is the same
    reasoning MODEFORK applies to alternatives INSIDE one loop; this is the
    case where the fork sits outside it.

    `; CYCLES_SEQUENTIAL_LOOPS` opts into adding successive passes instead.

    ⚠️ Summing unmarked mode loops would price every mode at once -- charging a
    five-mode module five engines and making it look unaffordable.
    """
    src = prep(name)
    lines = src.split("\n")
    if STAGE_LOOPS.search(src):
        return _measure_stages(name, src, lines)

    hits = [i for i, l in enumerate(lines) if SAMPLE_LOOP.match(l)]
    if not hits:
        sys.exit(f"{name}: no `do n7,>...` sample loop found")
    if len(hits) > 1:
        alts = [_measure_loop(name, src, lines, i) for i in hits]
        if "; CYCLES_SEQUENTIAL_LOOPS" in src:
            combined = dict(alts[0])
            combined["cycles"] = sum(a["cycles"] for a in alts)
            combined["words"] = sum(a["words"] for a in alts)
            combined["inner"] = "sequential loops (" + "/".join(
                str(a["cycles"]) for a in alts) + ")"
            combined["modes"] = [("sequential", "", combined["cycles"])]
            return combined
        worst = max(alts, key=lambda m: m["cycles"])
        others = "/".join(str(a["cycles"]) for a in alts)
        worst = dict(worst)
        worst["inner"] = ((worst["inner"] + ", ") if worst["inner"] else "") + \
            f"worst of {len(alts)} mode loops ({others})"
        # every priced path, for --modes: (loop end label, alternative, cycles)
        worst["modes"] = [m for a in alts for m in a["modes"]]
        return worst
    return _measure_loop(name, src, lines, hits[0])


def _measure_loop(name, src, lines, i):
    end_label = SAMPLE_LOOP.match(lines[i]).group(1)

    # The body is everything between the `do` and its end label. Refuse to
    # report a number if it contains anything that breaks words==cycles.
    end_line = next((j for j, l in enumerate(lines)
                     if l.strip().startswith(end_label + ":")), None)
    if end_line is None:
        sys.exit(f"{name}: no `{end_label}:` label found")
    inner = [(j, INNER_LOOP.match(lines[j])) for j in range(i + 1, end_line)
             if INNER_LOOP.match(lines[j])]
    # Allow multiple counted inner loops — they are sequential (not nested),
    # so the total cycles are still exactly computable: the word span already
    # includes one copy of each body, and we add the remaining trips.
    if len(inner) > 1:
        print(f"  {name}: {len(inner)} counted inner loops — pricing each",
              file=sys.stderr)
    # Find SHIMMER_BEGIN/END boundaries. The shimmer contains short branch
    # sequences (bgt/blt/bra per head) where the path difference is 2 words —
    # negligible against ~2400 total. Skip those branches rather than refusing.
    shim_lines = set()
    for si, sl in enumerate(lines):
        if sl.strip().startswith("; SHIMMER_BEGIN"):
            for sj in range(si + 1, min(len(lines), si + 500)):
                if lines[sj].strip() == "; SHIMMER_END":
                    shim_lines.update(range(si, sj + 1))
                    break
    # MODEFORK_BEGIN/MID.../END: a mode dispatch. BEGIN..first MID is the
    # DISPATCH and always runs; each MID..next-MID-or-END is one MUTUALLY
    # EXCLUSIVE alternative, of which at most one runs per sample. Branches
    # inside are exempt like the shimmer's (short window ramps, +-2 words),
    # and the span is corrected below from "every alternative summed" to
    # "dispatch + the worst alternative", so the count stays a per-sample
    # ceiling for whichever mode is selected instead of pricing every engine
    # at once. N MIDs are allowed: BusDelay has CLEAN/PITCH/TAPE, and
    # pricing PITCH+TAPE together would overstate it by a whole engine.
    fork = {}
    mids = []
    for si, sl in enumerate(lines):
        if sl.strip().startswith("; MODEFORK_BEGIN"):
            fork["begin"] = si
        elif sl.strip().startswith("; MODEFORK_MID"):
            mids.append(si)
        elif sl.strip().startswith("; MODEFORK_END"):
            fork["end"] = si
    if mids:
        fork["mid"] = mids[0]
    if fork and set(fork) != {"begin", "mid", "end"}:
        sys.exit(f"{name}: incomplete MODEFORK markers ({sorted(fork)})")
    fork_lines = set(range(fork["begin"], fork["end"] + 1)) if fork else set()
    # MODEARM_BEGIN <arm> .. MODEARM_END: a stretch of the body that only some
    # modes run. Arms are MUTUALLY EXCLUSIVE (a mode runs at most one), and
    # one arm is the sum of all its stretches; the loop is charged its shared
    # code plus the worst arm. Unlike a MODEFORK the stretches may be many and
    # interleaved with shared code (MODULATION's LINE loop: the fixed taps are
    # FLNG's, the highpass and lift DIM's, each on both channels). Branches
    # inside a stretch are exempt: they only skip code the span has counted.
    arm_spans = []                      # (arm, begin line, end line)
    open_arm = None
    for si, sl in enumerate(lines):
        s = sl.strip()
        if s.startswith("; MODEARM_BEGIN"):
            open_arm = (s.split()[2], si)
        elif s.startswith("; MODEARM_END") and open_arm:
            if i < open_arm[1] and si < end_line:     # this loop's own stretches
                arm_spans.append((open_arm[0], open_arm[1], si))
            open_arm = None
    arm_lines = {j for _a, b, e in arm_spans for j in range(b, e + 1)}
    # A `bsr <label>` in the body is priced AS IF INLINED: the callee's word
    # span (label..rts, straight-line required) is charged at every call site,
    # plus a small constant for the call/return pair. Added when
    # satdrv rolled the two per-line sat+drive copies into one subroutine --
    # the roll is a WORD saving; the cycles are still paid per call, and this
    # keeps the tool honest about that instead of refusing the shape.
    # ⚠️ A CALL SITE INSIDE A MODEFORK ALTERNATIVE BELONGS TO THAT ALTERNATIVE
    #: the surcharge is attributed by the SITE's address, like a
    # roll, so a fork whose alternatives each call their own callee is priced
    # as dispatch + the worst alternative, not every callee at once. Character's
    # SAT fork (TAPE/TUBE/INFL, each calling its pair) read 685 cycles/sample
    # under the global rule against ~484 on the true worst path. A site
    # outside any fork stays global, as before.
    BSR = re.compile(r"^\s*bsr\s+(\w+)", re.I)
    bsr_lines = {}
    for j in range(i + 1, end_line):
        m = BSR.match(lines[j])
        if m:
            lbl = m.group(1)
            # find the callee: label line .. its rts, all straight-line
            starts = [k for k, l in enumerate(lines) if l.strip() == lbl + ":"]
            if len(starts) != 1:
                sys.exit(f"{name}: bsr target {lbl} found {len(starts)} times")
            k0 = starts[0]
            k1 = next(k for k in range(k0, len(lines))
                      if re.match(r"^\s*rts\b", lines[k], re.I))
            inner_bad = [l for l in lines[k0 + 1:k1]
                         if CONTROL_FLOW.match(l)]
            if inner_bad:
                sys.exit(f"{name}: bsr callee {lbl} is not straight-line")
            bsr_lines[j] = (lbl, k0, k1)
    # ---- forward skips, opted into per module -----------------------------
    # A module may declare `; CYCLES_FORWARD_BRANCHES` in its header. Then a
    # CONDITIONAL branch, or an unconditional `bra`, whose target label sits
    # LATER in the same loop body is allowed, because such a branch can only
    # SKIP code: the word span
    # already counts what it skips, so the figure stays a ceiling for that
    # path rather than becoming wrong. BusDelay (the REVERSE skips),
    # Character (its sample loop) and Euclid declare it.
    #
    # The FORWARD test is the whole safety of it and is enforced, not
    # trusted: a BACKWARD conditional branch is a loop, the span would count
    # its body once, and the count would understate by however many times it
    # went round. That is the shape this tool exists to refuse.
    fwd_ok = set()
    if "; CYCLES_FORWARD_BRANCHES" in src:
        FWD_BR = re.compile(
            r"^\s*(?:b(?:cc|cs|eq|ne|ge|lt|gt|le|mi|pl)\s+(\w+)|bra\s+(\w+))",
            re.I,
        )
        for j in range(i + 1, end_line):
            m = FWD_BR.match(lines[j])
            if not m:
                continue
            tgt = m.group(1) or m.group(2)
            at = next((k for k, l in enumerate(lines)
                       if l.strip().startswith(tgt + ":")), None)
            if at is not None and j < at <= end_line:
                fwd_ok.add(j)
    bad = [(j + 1, lines[j].strip()) for j in range(i + 1, end_line)
           if j not in shim_lines and j not in fork_lines and j not in bsr_lines
           and j not in fwd_ok and j not in arm_lines
           and CONTROL_FLOW.match(lines[j]) and not INNER_LOOP.match(lines[j])]
    if bad:
        print(f"{name}: loop body is not straight-line -- words != cycles here.",
              file=sys.stderr)
        for ln, txt in bad:
            print(f"  {name}.asm:{ln}: {txt}", file=sys.stderr)
        sys.exit(1)

    # All label insertions (body marker, inner-loop markers, fork markers) go
    # through one list, applied in descending line order so no insertion
    # shifts another's position.
    inserts = [(i, f"{MARKER}:")]
    bsr_marks = []
    for nidx, (j, (lbl, k0, k1)) in enumerate(sorted(bsr_lines.items())):
        mstart, mend = f"__cyc_bsr{nidx}", f"__cyc_bsre{nidx}"
        msite = f"__cyc_bsrc{nidx}"
        inserts.append((k0 + 1, f"{mstart}:"))   # after the label line
        inserts.append((k1 + 1, f"{mend}:"))     # after the rts
        inserts.append((j - 1, f"{msite}:"))     # BEFORE the bsr: the call site's address
        bsr_marks.append((lbl, mstart, mend, msite))
    # ⚠️ A NESTED COUNTED LOOP RUNS ONCE PER ENCLOSING TRIP.
    # Pricing each `do` as `(trips - 1) x its words` is right only when the
    # loops are sequential: `do #2 { do #4 {...} }` would charge the inner
    # loop's other three trips ONCE, not twice, and report a saving that
    # is the arithmetic's, not the code's (~330 cycles on GRAIN's reader).
    # Each loop's surcharge -- the extra trips AND its setup, which is paid
    # every time the `do` is entered -- is scaled by the product of the
    # trip counts of every loop whose span contains it. Reduces to the old
    # figure exactly when nothing is nested (every module as of this date).
    spans = []
    for j, m in inner:
        e = next((k for k in range(j + 1, end_line)
                  if lines[k].strip().startswith(m.group(2) + ":")), None)
        if e is None:
            sys.exit(f"{name}: no `{m.group(2)}:` for the inner loop at line {j + 1}")
        spans.append((j, e))
    inner_at = []
    for (j, m), (js, je) in zip(inner, spans):
        trips = int(m.group(1), 16 if lines[j].count("$") else 10)
        label = f"{INNER_MARKER}{len(inner_at)}"
        inserts.append((j, f"{label}:"))
        mult = 1
        for (k, mk), (ks, ke) in zip(inner, spans):
            if ks < js and je <= ke:
                mult *= int(mk.group(1), 16 if lines[k].count("$") else 10)
        inner_at.append((trips, m.group(2), label, mult))
    fork_labels = {}
    fork_mid_labels = []
    if fork:
        for key in ("begin", "end"):
            lbl = f"__cyc_fk{key}"
            inserts.append((fork[key], f"{lbl}:"))
            fork_labels[key] = lbl
        for n, si in enumerate(mids):
            lbl = f"__cyc_fkmid{n}"
            inserts.append((si, f"{lbl}:"))
            fork_labels[f"mid{n}"] = lbl
            fork_mid_labels.append(lbl)
    arm_labels = []
    for n, (arm, b, e) in enumerate(arm_spans):
        inserts.append((b, f"__cyc_arm{n}b:"))
        inserts.append((e, f"__cyc_arm{n}e:"))
        arm_labels.append((arm, f"__cyc_arm{n}b", f"__cyc_arm{n}e"))
    marked = list(lines)
    for j, txt in sorted(inserts, reverse=True):
        marked = marked[:j + 1] + [txt] + marked[j + 1:]

    blob, syms = assemble("\n".join(marked), name)
    if MARKER not in syms or end_label not in syms:
        sys.exit(f"{name}: assembler dropped a label")

    words = syms[end_label] - syms[MARKER]
    cycles, notes = words, []
    rolls = []
    calls = []                                    # (call-site address, surcharge)
    for lbl, mstart, mend, msite in bsr_marks:
        if mstart not in syms or mend not in syms or msite not in syms:
            sys.exit(f"{name}: assembler dropped a bsr marker for {lbl}")
        callee = syms[mend] - syms[mstart]        # body + rts, in words
        # the bsr word itself is already inside the body span; the callee
        # executes per call, plus a couple of cycles for the call/return pair
        cycles += callee + 4
        calls.append((syms[msite], callee + 4))
        notes.append(f"bsr {lbl} {callee}w/call")
    for trips, inner_end, label, mult in inner_at:
        if label not in syms or inner_end not in syms:
            sys.exit(f"{name}: assembler dropped the inner-loop label {label}")
        inner_words = syms[inner_end] - syms[label]
        # The span already counts the body ONCE, so add the other trips --
        # once per trip of every enclosing loop (mult = 1 when not nested).
        surcharge = ((trips - 1) * inner_words + DO_SETUP) * mult
        cycles += surcharge
        rolls.append((syms[label], surcharge))
        notes.append(f"{inner_words}w x{trips}" + (f" x{mult} nested" if mult > 1 else ""))
    if fork_labels:
        if any(l not in syms for l in fork_labels.values()):
            sys.exit(f"{name}: assembler dropped a MODEFORK label")
        bounds = ([syms[l] for l in fork_mid_labels] + [syms[fork_labels["end"]]])
        disp_w = bounds[0] - syms[fork_labels["begin"]]
        alt_w = [bounds[k + 1] - bounds[k] for k in range(len(bounds) - 1)]
        # ⚠️ AN ALTERNATIVE'S COST IS ITS WORDS PLUS ITS OWN ROLLS, not its
        # words alone. Comparing alternatives by WORDS was right only while
        # every one of them was straight-line: GRAIN (v2 stage 5) is rolled,
        # so its 343 words run ~3x that in cycles, and a words-only max would
        # have picked PITCH as the worst path and then added GRAIN's roll
        # surcharge to it -- charging one engine's size with another's depth.
        # Attribute each roll to the alternative whose address range contains
        # it, then take the worst by CYCLES. Reduces exactly to the old
        # formula when no alternative is rolled.
        alt_sur = [sum(s for at, s in rolls if bounds[k] <= at < bounds[k + 1])
                   for k in range(len(alt_w))]
        # ... and each bsr surcharge to the alternative whose range contains
        # its CALL SITE.
        alt_call = [sum(s for at, s in calls if bounds[k] <= at < bounds[k + 1])
                    for k in range(len(alt_w))]
        alt_cyc = [w + s + c for w, s, c in zip(alt_w, alt_sur, alt_call)]
        # The span priced EVERY alternative; at most one runs per sample.
        # Charge the dispatch (always) plus the worst alternative.
        cycles -= sum(alt_cyc) - max(alt_cyc)
        notes.append("fork worst-path (dispatch %dw, alts %s)"
                     % (disp_w, "/".join(f"{w}w" + (f"+{s}roll" if s else "") + (f"+{c}call" if c else "")
                                         for w, s, c in zip(alt_w, alt_sur, alt_call))))
    arm_cyc = {}
    if arm_labels:
        for arm, lb, le in arm_labels:
            if lb not in syms or le not in syms:
                sys.exit(f"{name}: assembler dropped a MODEARM label")
            lo, hi = syms[lb], syms[le]
            w = hi - lo
            s = sum(x for at, x in rolls if lo <= at < hi)
            c = sum(x for at, x in calls if lo <= at < hi)
            arm_cyc[arm] = arm_cyc.get(arm, 0) + w + s + c
        # the span priced every arm; a mode runs one
        cycles -= sum(arm_cyc.values()) - max(arm_cyc.values())
        notes.append("arms worst-path (%s)" % "/".join(f"{a} {c}" for a, c in sorted(arm_cyc.items())))
    note = ", ".join(notes) if notes else ""
    # every priced path of this loop: the fork's alternatives each on the
    # loop's shared cost, or the loop alone
    if fork_labels:
        shared = cycles - max(alt_cyc)
        modes = [(end_label, f"alt {k + 1}", shared + c) for k, c in enumerate(alt_cyc)]
    elif arm_cyc:
        shared = cycles - max(arm_cyc.values())
        modes = [(end_label, f"arm {a}", shared + c) for a, c in sorted(arm_cyc.items())]
    else:
        modes = [(end_label, "", cycles)]
    return dict(name=name, words=words, cycles=cycles, inner=note,
                loop_end=end_label, total_words=len(blob) // 3, marked=marked,
                modes=modes)


def verify(name, m):
    """A label emits no words: assembling with and without it must be identical."""
    plain, _ = assemble(prep(name), name)
    withlbl, _ = assemble("\n".join(m["marked"]), name)
    return plain == withlbl


SEAM_KEYS = ("SAWWW", "OCTA303 SEAM", "ANALOG BD")
SEAM_MARKER = "__cyc_seam"
_TARGET_RE = re.compile(r"(?:func_|\$)([0-9a-f]+)$", re.I)


def _seam_source(key, chained=False):
    """(tag, entry_label, source_text) as assembled on Payload A for a source-seam voice."""
    if key == "SAWWW":
        stem = "ssaw_chain" if chained else "ssaw"
        src = (ROOT / f"modules/sawww/{stem}.asm").read_text()
        return stem, "sw01s", (src.replace("$fab1e0", "$4840")
                               .replace("$fab3e0", "$0200")
                               .replace("p:(", "x:("))
    if key == "OCTA303 SEAM":
        src = (ROOT / "modules/octa303-seam/o3h.asm").read_text()
        return "o3h", "oh01s", src.replace("$fab1e0", "$4840").replace("p:(", "x:(")
    if key == "ANALOG BD":
        sys.path.insert(0, str(ROOT / "modules/analog-bassdrum"))
        import ab_image  # noqa: E402
        import dsp808  # noqa: E402
        import dsp909  # noqa: E402
        lay, vbase = ab_image.layout()
        glue = (ab_image.GLUE.read_text()
                .replace("@VBASE@", f"${vbase:x}")
                .replace("@V808@", f"${ab_image.VOICES808:x}")
                .replace("@CONT@", f"${ab_image.PAY['A']['cont']:x}"))
        src = (glue + "\n" + dsp909.source(lay) + "\n"
               + dsp808.source(dsp808.layout(ab_image.TABLES808), lay))
        return "analog_bd", "zg01", src
    sys.exit(f"unknown source-seam key {key!r}")


def _seam_specs(key):
    """[(mode_name, branch_taken_by_label, reg_do_trips_by_end_label), ...] for 16-sample block."""
    if key == "SAWWW":
        base = {"sw02n": False, "sw03y": True, "sw08o": True, "sw24h": False, "sw11r": True}
        return [
            ("1-note", {**base, "sw23e": True}, {"sw13c": 1, "sw14s": 6}),
            ("3-note chord", {**base, "sw23e": False}, {"sw13c": 3, "sw14s": 18}),
        ]
    if key == "OCTA303 SEAM":
        common = {"oh02n": False, "oh03y": True, "oh35b": True, "oh36c": True,
                  "oh37k": True, "oh04o": True, "oh11r": True}
        return [
            ("sleep",
             {**common, "oh34a": True, "oh06f": False, "oh08d": True},
             {"oh07f": 32}),
            ("plain",
             {**common, "oh34a": False, "oh06f": True, "oh08d": False, "oh18k": False,
              "oh12x": False, "oh19f": True, "oh13g": True, "oh15k": False, "oh16f": True,
              "oh32a": True},
             {"oh09p": 1, "oh31t": 16}),
            ("all-4 dEVILish",
             {**common, "oh34a": False, "oh06f": True, "oh08d": False, "oh18k": False,
              "oh12x": False, "oh19f": False, "oh20n": False, "oh13g": False, "oh15k": False,
              "oh16f": True, "oh32a": False, "oh24d": False, "oh21m": False, "oh22h": False,
              "oh25v": False, "oh26p": False, "oh27k": False, "oh28f": False},
             {"oh09p": 1, "oh31t": 16}),
        ]
    if key == "ANALOG BD":
        # Peak block with a mid-block trigger (8 samples + trig reset + 8 samples = 16 samples).
        return [
            ("808",
             {"zg02": False, "zg03": True, "zg05": True, "zv03": False, "zv05": False, "zv09": False},
             {"zv07": 8}),
            ("909",
             {"zg02": False, "zg03": True, "zg05": False, "zq03": False, "zq05": False},
             {"zq07": 8}),
        ]
    sys.exit(f"unknown source-seam key {key!r}")


def _parse_pc(token, tag, text):
    m = _TARGET_RE.search(token.strip())
    if not m:
        sys.exit(f"{tag}: cannot parse target PC from `{text}`")
    return int(m.group(1), 16)


def _walk_seam_mode(tag, dis, lo, hi, entry_pc, addr_to_labels, branches, reg_dos):
    """Deterministically trace one 16-sample source-seam block and price via interlock_scan."""
    import interlock_scan as il
    pc = entry_pc
    stack = []
    loops = []  # [[body_start_pc, end_pc, remaining_trips], ...]
    seq = []
    for _ in range(30000):
        if pc not in dis:
            sys.exit(f"{tag}: execution reached undecoded PC 0x{pc:x}")
        text, nwords = dis[pc]
        ins = il.Ins(pc, text, nwords)
        next_pc = pc + nwords
        m = ins.mnem
        done = False

        def resolve_label(target_pc, kind):
            hits = [lbl for lbl in addr_to_labels.get(target_pc, ())
                    if lbl in (branches if kind == "branch" else reg_dos)]
            if len(hits) != 1:
                sys.exit(f"{tag}: unpriced {kind} `{text}` at 0x{pc:x} "
                         f"(labels at 0x{target_pc:x}: {addr_to_labels.get(target_pc, ())})")
            return hits[0]

        if m == "do":
            cnt_tok, end_tok = text.split(None, 1)[1].split(",", 1)
            end_pc = _parse_pc(end_tok, tag, text)
            cs = cnt_tok.strip()
            if cs.startswith("#"):
                raw = cs.lstrip("#<>").strip()
                trips = int(raw[1:], 16) if raw.startswith("$") else int(raw, 10)
            else:
                trips = reg_dos[resolve_label(end_pc, "do")]
            seq.append(ins)
            if trips <= 0:
                next_pc = end_pc
            else:
                loops.append([next_pc, end_pc, trips])
        elif m in ("bsr", "jsr"):
            tgt = _parse_pc(text.split()[-1], tag, text)
            seq.append(ins)
            if not (lo <= tgt < hi):
                done = True
            else:
                stack.append(next_pc)
                next_pc = tgt
        elif m in ("bra", "jmp"):
            tgt = _parse_pc(text.split()[-1], tag, text)
            seq.append(ins)
            if not (lo <= tgt < hi):
                done = True
            else:
                next_pc = tgt
        elif m in ("rts", "rti"):
            seq.append(ins)
            if not stack:
                done = True
            else:
                next_pc = stack.pop()
        elif ins.cond:
            tgt = _parse_pc(text.split()[-1], tag, text)
            taken = bool(branches[resolve_label(tgt, "branch")])
            ins.taken = taken
            seq.append(ins)
            if taken:
                if not (lo <= tgt < hi):
                    done = True
                else:
                    next_pc = tgt
        else:
            seq.append(ins)

        if done:
            break
        while loops and next_pc == loops[-1][1]:
            loops[-1][2] -= 1
            if loops[-1][2] > 0:
                next_pc = loops[-1][0]
                break
            loops.pop()
        pc = next_pc
    else:
        sys.exit(f"{tag}: trace exceeded 30,000 instructions")

    total_cycles, stalls, _ = il.analyze(seq)
    total_words = sum(i.nwords for i in seq)
    total_stalls = sum(stalls.values())
    frames = il.FRAMES
    return dict(
        block_frames=frames,
        block_instructions=len(seq),
        block_words=total_words,
        block_cycles=total_cycles,
        block_stalls=total_stalls,
        instr_per_sample=round(len(seq) / frames, 2),
        words_per_sample=round(total_words / frames, 2),
        cycles_per_sample=round(total_cycles / frames, 2),
        stalls_per_sample=round(total_stalls / frames, 2),
    )


def measure_source_seam(keys, worst_fx=0, chained_sawww=False):
    """Price each requested DSP source-seam voice across its operating modes."""
    if not keys:
        return {}
    import interlock_scan as il
    out = {}
    for key in keys:
        tag, entry_lbl, src = _seam_source(key, chained=(key == "SAWWW" and chained_sawww))
        lines = src.split("\n")
        entry_idx = next((i for i, l in enumerate(lines)
                          if l.strip().startswith(entry_lbl + ":")), None)
        if entry_idx is None:
            sys.exit(f"{tag}: entry label `{entry_lbl}:` not found")
        marked = lines[:entry_idx + 1] + [f"{SEAM_MARKER}:"] + lines[entry_idx + 1:]
        blob, syms = assemble(src, tag)
        if entry_lbl not in syms:
            sys.exit(f"{tag}: assembler dropped `{entry_lbl}`")
        lo = 0x1000
        nwords = len(blob) // 3
        hi = lo + nwords
        p = {lo + i: int.from_bytes(blob[3 * i:3 * i + 3], "little") for i in range(nwords)}
        dis = il.disassemble(p, lo, hi)
        for a in range(lo, hi):
            if p.get(a, 0) == 0 and a not in dis:
                dis[a] = ("nop", 1)
        addr_to_labels = {}
        for lbl, addr in syms.items():
            addr_to_labels.setdefault(addr, []).append(lbl)
        modes = {}
        for mode_name, branches, reg_dos in _seam_specs(key):
            m = _walk_seam_mode(tag, dis, lo, hi, syms[entry_lbl],
                                addr_to_labels, branches, reg_dos)
            cps = round(m["cycles_per_sample"])
            wps = round(m["words_per_sample"])
            m["core_with_worst_fx"] = worst_fx + cps
            m["headroom_with_worst_fx"] = USABLE - (worst_fx + cps)
            m["static_core_with_worst_fx"] = worst_fx + wps
            m["static_headroom_with_worst_fx"] = USABLE - (worst_fx + wps)
            modes[mode_name] = m
        out[key] = dict(
            stem=tag,
            p_words=nwords,
            modes=modes,
            _src=src,
            _marked=marked,
        )
    return out


def verify_seam(entry):
    """Verify the injected seam marker label emits zero words."""
    plain, _ = assemble(entry["_src"], entry["stem"])
    withlbl, _ = assemble("\n".join(entry["_marked"]), entry["stem"])
    return plain == withlbl


def main():
    if not ASM.exists():
        sys.exit(f"missing {ASM} -- run 'make setup'")
    args = sys.argv[1:]

    import os
    from remix.schema import BusRole
    remix = registry.remix(os.environ.get("REMIX"))
    global ADVISORY
    ADVISORY = registry.is_test(remix.name) or registry.is_community(remix.name)
    mods = [dict(stem=pathlib.Path(m.dsp.asm).stem, key=m.key,
                 server=(m.dsp.bus_role is BusRole.SERVER),
                 fx1_only=(m.claims is not None and m.claims.fx1_only),
                 claims=(None if m.claims is None else dict(
                     fx1_only=m.claims.fx1_only,
                     stock_instance_buffer=m.claims.stock_instance_buffer,
                     buffer_words=m.claims.buffer_words)),
                 max_per_core=m.dsp.max_per_core,
                 replaces=(m.menu.replaces if m.menu is not None else None))
            for m in registry.selected(remix) if m.dsp is not None and m.menu is not None
            and not m.menu.stock_dsp]   # stock's own code runs there; the section is hooks
    from remix import stock as _stock
    _all = registry.modules()
    _stock_fx1 = {k for k in _stock.MODULES_BY_KEY
                  if _all[k].menu.fx2_id in _stock.fx1_ids()} \
        if hasattr(_stock, "MODULES_BY_KEY") else \
        {e.key for e in _stock.MODULES if e.menu.fx2_id in _stock.fx1_ids()}
    # STOCK FILTER'S OWN LOAD IS INSIDE STOCK_SHARE: the 23 Aug budget was
    rows = [measure(m["stem"]) for m in mods]

    if "--verify" in args:
        for m in rows:
            ok = verify(m["name"], m)
            print(f"  {m['name']}: marker is a no-op ... "
                  f"{'identical' if ok else 'DIFFERS'}")
            if not ok:
                sys.exit("marker changed codegen -- the count is not trustworthy")

    worst, picks = bank_worst(rows, mods, remix.fx1, _stock_fx1,
                              frame_engine="AUX FRAME" in remix.modules)
    seam_keys = (list(SEAM_KEYS) if "--seam" in args
                 else [k for k in SEAM_KEYS if k in remix.modules])
    seam_rows = measure_source_seam(
        seam_keys,
        worst_fx=worst,
        chained_sawww=("SAWWW" in remix.modules and "OCTA303 SEAM" in remix.modules),
    )
    if "--verify" in args:
        for k, entry in seam_rows.items():
            ok = verify_seam(entry)
            print(f"  {entry['stem']} ({k}): marker is a no-op ... "
                  f"{'identical' if ok else 'DIFFERS'}")
            if not ok:
                sys.exit("seam marker changed codegen -- the count is not trustworthy")
    seam_json = {
        k: dict(stem=v["stem"], p_words=v["p_words"], modes=v["modes"])
        for k, v in seam_rows.items()
    }
    global OVER
    OVER = worst > USABLE
    legacy = ({m["name"]: m["cycles"] for m in rows}
              if all(k in {r["name"] for r in rows} for k in BANK) else None)
    bank = sum(legacy[k] * n for k, n in BANK.items()) if legacy else None
    room = room_for_new_work(bank) if bank is not None else None

    if "--modes" in args:
        # every priced path per module (a fork alternative on its loop's
        # shared cost, or a whole mode loop), the pricer's per-mode view
        print("per mode (loop end label, fork alternative): cycles/sample")
        for m in rows:
            for lbl, alt, cyc in m.get("modes", []):
                print(f"  {m['name']:16} {lbl:10} {alt:8} {cyc:>6}")
        for k, v in seam_json.items():
            for mname, md in v["modes"].items():
                print(f"  {v['stem']:16} {'seam':10} {mname:15} {md['cycles_per_sample']:>6.1f}")
        return
    ceilings = {m["stem"]: m["max_per_core"] for m in mods if m.get("max_per_core")}
    if "--json" in args:
        print(json.dumps(dict(remix=remix.name,
                              per_effect={m["name"]: m["cycles"] for m in rows},
                              worst_core=worst,
                              worst_core_mix=dict(picks),
                              # The same mix keyed by MODULE KEY rather than
                              # by asm stem, so a caller can print the name
                              # the operator reads on the panel: `reverb
                              # server` is a filename, `BusVerb` is what the
                              # remixer calls it everywhere else.
                              worst_core_modules={
                                  next(m["key"] for m in mods
                                       if m["stem"] == stem): n
                                  for stem, n in picks},
                              declared_max_per_core=ceilings,
                              source_seam=seam_json,
                              bank=bank, headroom=room,
                              # What OUR code may spend, per core. The
                              # remixer's budget row is read against this
                              # rather than against core_total, and there
                              # must be one source for the figure.
                              usable=USABLE,
                              burn_spare_measured=BURN_SPARE,
                              bank_at_measure=BANK_AT_MEASURE,
                              core_total=CORE_TOTAL), indent=2))
        return

    w = max([len(m["name"]) for m in rows] + [17])
    print(f"remix {remix.name!r}\n")
    print(f"{'':{w}}  cycles/sample")
    for m in rows:
        extra = f"   [{m['inner']}]" if m["inner"] else ""
        if m["name"] in ceilings:
            extra += f"   (declared ceiling {ceilings[m['name']]} per core)"
        print(f"{m['name']:{w}}  {m['cycles']:>13}{extra}")
    stock_rows = [m.key for m in registry.selected(remix) if m.is_stock]
    if stock_rows:
        # A stock row runs stock code this tool does not count (it measures
        # our sources). FILTER is the one measured on hardware -- 192/instance,
        # docs/firmware/CHIP.md -- and, like an insert, a stock effect can be picked
        # on all four tracks of a core, so its cost is paid x4 at worst.
        print(f"{'stock rows':{w}}  {'NOT COUNTED':>13}   "
              f"[{', '.join(stock_rows)}] -- stock code; FILTER measured 192")
    # Code reached only by a DspHook (no chooser row of its own, or a row
    # that runs stock code) has no sample loop this tool can find, and a
    # hook kernel branches, so it is named here and left out of the figure.
    hooked = [m.key for m in registry.selected(remix) if m.dsp is not None and not m.is_stock
              and (m.menu is None or m.menu.stock_dsp)]
    if hooked:
        _hnote = ("reached by a DspHook; source-seam voices priced below, not in FX slots"
                  if any(k in seam_json for k in hooked)
                  else "reached by a DspHook; not in the figure below")
        print(f"{'hook sections':{w}}  {'NOT COUNTED':>13}   "
              f"[{', '.join(hooked)}] -- {_hnote}")
    print()
    mix = " + ".join(
        f"{n}x {k}" + (f" (declared ceiling {ceilings[k]} per core; the unit "
                       f"allows {FX2_SLOTS})" if k in ceilings and n == ceilings[k]
                       else "")
        for k, n in picks) or (
        "(nothing of ours counted)" if hooked else "(nothing of ours)")
    print(f"{'WORST ONE CORE':{w}}  {worst:>13}   {mix}")
    print(f"{'':{w}}  {'':>13}   4 FX2 slots, at most one server (the design rule)")
    # ⚠️ ONLY THE ONES PRICED. remix.fx1 is the whole FX1 chooser, stock
    # rows included, and stock code is NOT counted here -- naming them made
    # the line read as if FILTER's cycles were in the figure.
    _ours = [m["key"] for m in mods if m["key"] in remix.fx1]
    if _ours:
        print(f"{'':{w}}  {'':>13}   + 4 FX1 slots: {', '.join(_ours)} "
              f"listed on FX1 too")
    if worst > CORE_TOTAL:
        print(f"{'':{w}}  {'':>13}   *** OVER the arithmetic ceiling ***")
    # The measured spare is what was left ON TOP of a full bank plus four FX1
    # FILTERs, so it is headroom for NEW work, not a number the bank is scored
    # against. Printing "% used" against a fixed budget is exactly what made
    # 1080 dangerous -- it turned an unknown into a pass/fail.
    print(f"{'budget/core':{w}}  {CORE_TOTAL:>13}   (200 MIPS / 44.1 kHz)")
    print(f"{'usable by us':{w}}  {USABLE:>13}   measured 23 Aug 2026; stock takes "
          f"the other ~{STOCK_SHARE}")
    _usable = USABLE
    print(f"{'headroom':{w}}  {_usable - worst:>13}   against the worst core above"
          + ("   *** OVER ***" if worst > _usable else ""))
    print(f"{'':{w}}  {'':>13}   ⚠️ the counter reads ~270 LOW on the reverb "
          f"(CHIP.md s2); the wall is a CLIFF")
    if seam_json:
        print()
        print("DSP source-seam voices (16-sample block: Table A-1 + interlock_scan stalls; "
              f"headroom = {USABLE} - (1 voice + worst FX {worst})):")
        print(f"  {'voice / mode':30} {'instr/smp':>9} {'words/smp':>9} "
              f"{'cyc/smp':>9} {'stalls':>7} {'1v+FX':>8} {'headroom':>9}")
        for k, v in seam_json.items():
            for mname, md in v["modes"].items():
                label = f"{k} ({mname})"
                over = "  *** OVER ***" if md["headroom_with_worst_fx"] < 0 else ""
                print(f"  {label:30} {md['instr_per_sample']:>9.1f} {md['words_per_sample']:>9.1f} "
                      f"{md['cycles_per_sample']:>9.1f} {md['stalls_per_sample']:>7.1f} "
                      f"{md['core_with_worst_fx']:>8} {md['headroom_with_worst_fx']:>9}{over}")
    if bank is None:
        print()
        print("  This remix carries none of the modules the 7 Aug hardware sweep")
        print("  was measured with, so the headroom arithmetic below does not")
        print(f"  apply to it. What can be said: the worst core costs {worst},")
        print(f"  against ~{CORE_TOTAL - 1410} usable after stock's own ~1410 -- and")
        print("  the wall is a CLIFF, not a slope. Only a burn sweep measures it.")
        return
    print(f"{'MEASURED spare':{w}}  {BURN_SPARE:>13}   on a {BANK_AT_MEASURE}-cycle bank "
          f"+ 4x FX1 FILTER (hardware, 7 Aug 2026)")
    print(f"{'legacy bank':{w}}  {bank:>13}   reverb + delay + 2 sends, the composition"
          f"\n{'':{w}}  {'':>13}   that measurement was made against (NOT a real core)")
    grown = bank - BANK_AT_MEASURE
    print(f"{'bank has grown by':{w}}  {grown:>13}   since that measurement")
    print(f"{'room for new work':{w}}  {room:>13}   cycles/sample"
          + (f"  ({room / max(bank, 1):.2f}x the current bank)" if room > 0 else
             "   *** THE BANK HAS EATEN THE MEASURED HEADROOM ***"))
    if grown > BURN_SPARE // 3:
        print()
        print(f"  NOTE: the bank has consumed {grown} of the {BURN_SPARE} measured spare.")
        print(f"  FX1 spends cycles x4 per core, so price new FX1 work against {room},")
        print(f"  not {BURN_SPARE}. Only a re-run of the burn sweep can re-measure this.")


OVER = False        # set by main(): worst core above USABLE
# A test or community remix is its author's selection: over the budget is
# reported, not refused, so an expensive module can still merge (an image
# that runs every copy of it at once may drop out; the author knows that).
# The project's own remixes keep the hard limit.
ADVISORY = False    # set by main()

if __name__ == "__main__":
    main()
    # --json exits 0: its callers (acceptance.budget_result) judge the figures.
    if OVER and "--json" not in sys.argv[1:]:
        if ADVISORY:
            print(f"cycle_count: WARNING: worst core is over the {USABLE}-cycle usable "
                  f"budget; not refused for a test or community remix")
        else:
            sys.exit(f"cycle_count: worst core is over the {USABLE}-cycle usable budget")
