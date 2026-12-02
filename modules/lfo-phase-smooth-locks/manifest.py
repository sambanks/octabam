"""LFO PHASE SMOOTH LOCKS -- step locks and scene locks for LFO PHASE SMOOTH's PHS and SMT, on the audio tracks.

The locks are PAGES' (pages/locks.c). With this module in the remix PAGES
links its locks unit for LFO PHASE SMOOTH's page (pages/manifest.py LOCKS
and LOCKS_WITH), and LFO PHASE SMOOTH is built to call it (its LP_LOCKS).
What this module adds is the steps: one detour at the entry of stock's step
builder 0x4009d1e8, which tells LFO PHASE SMOOTH each step a track builds.

PAGES' locks hold stock sites that PLOCKS P2 and SCENES P2 hold too, so this
module does not share a remix with either. LFO PHASE SMOOTH alone does.
"""

from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module

MODULE = Module(
    name="lfo-phase-smooth-locks",
    key="LFO PHASE SMOOTH LOCKS",
    kind=Kind.CF_PATCH,
    category=Category.MACHINES, author="SkinyMonkey", author_url="https://github.com/SkinyMonkey",
    evidence=(Evidence(Level.EMULATOR),),
    doc="Step locks and scene locks for LFO PHASE SMOOTH's PHS and SMT on the audio tracks, through PAGES' locks.",
    linked=(Linked("lfo_phase_smooth_locks", "modules/lfo-phase-smooth-locks/step.s", cpu="5475", dram=True),),
    detours=(
        # lea %sp@(-104),%sp; moveml %d2-%d7/%a2-%fp,%sp@
        Detour(0x4009D1E8, bytes.fromhex("4fefff98" "48d77cfc"), "lfo_phase_smooth_locks", "lpl_built",
               "the step builder's entry: the step a track builds, one ahead of the step that starts", kind="jmp"),
    ),
    requires=("LFO PHASE SMOOTH", "PAGES", "EVENTS", "STORE"),
    gates=(Gate("tools/verify/verify_lfo_phase_smooth_locks.py", venv=True, stage="image", project=True),),
)
