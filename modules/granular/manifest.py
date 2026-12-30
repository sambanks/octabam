"""Four-grain sample machine and FLEX source engine using the stock sample pool."""
import pathlib
import runpy

from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module, SymbolRef

SIGNATURE = b"GR\x01"                    # its own row on MACHINES (modules/machines CLIENTS)
_ARENA = (("ARENA_BASE", 0x40A955E0),)
_HOOKS_MANIFEST = pathlib.Path(__file__).resolve().parents[1] / "hooks" / "manifest.py"


def granular_inc(modules, remix=None):
    """remix.inc for hooks.s: HOOKS's FLEX renderer / PLAYBACK page chains, and every other machine's
    signature in this remix, so GRANULAR never claims a signed machine track whose sample begins GRAN*."""
    from remix import hooks_flags
    keys = set(modules) if modules is not None else set()
    sigs = [s for s in runpy.run_path(str(_HOOKS_MANIFEST))["all_machine_sigs"](keys) if s != SIGNATURE]
    out = [hooks_flags.inc("GRANULAR", keys).rstrip("\n"),
           f".set GR_GUARD, {int(bool(sigs))}"]
    if sigs:
        out.append(".macro gr_machine_sigs")
        out += [f"    .long 0x{int.from_bytes(sig + bytes(1), 'big'):08x}" for sig in sigs]
        out += ["    .long 0", ".endm"]
    return "\n".join(out) + "\n"

MODULE = Module(
    name="granular",
    key="GRANULAR",
    kind=Kind.CF_PATCH,
    requires=("MEMORY",),
    category=Category.MACHINES,
    author="TWildberger",
    author_url="https://github.com/TWildberger",
    doc=(
        "Four-grain sample machine (with MACHINES, on any FLEX slot or R1-R8 recorder buffer) "
        "and GRAN* FLEX source engine: 24-bit Hann grain clouds, circular/ping-pong scan loops, "
        "slice windowing, octave shimmer, reverse grain/scan, and stereo spread."
    ),
    evidence=(
        Evidence(
            Level.UNIT,
            unit="MKII",
            who="TWildberger",
            image="OCTABAMG1",
            date="2026-11-28",
            ref="#982",
            commit="34eae0d9cb09d52f95d2965001a7d1c6c58eecbe",
            note=(
                "Flashed OCTATRACK_OCTABAMG1.bin "
                "(SHA-256 b4da81bb27aa561f62246c8686d70d97f41bb5de9459952fbea900c44b2c9cb9) "
                "on the author's MKII: GRAN* FLEX playback page and four-grain engine confirmed on the unit."
            ),
        ),
        Evidence(
            Level.EMULATOR,
            ref="tools/verify/verify_granular_port.py",
            note=(
                "Linked ABI/arithmetic, fast-path, sample-lock, pool-invalidation, Hann-window and "
                "24-bit gates (verify_granular.py), actual DRAM boot, and 48-case generated-project "
                "firmware audio, live-recorder, loop/slice/shimmer/reverse/spread, and frame-profile "
                "verification under the ColdFire port."
            ),
        ),
    ),
    linked=(
        Linked(
            "gr_engine",
            "modules/granular/granular.s",
            dram=True,
            defsyms=_ARENA,
            boot_mutable=(
                ("gr_state", 8 * 256),
                ("gr_slot_cache", 136 * 4),
                ("gr_page_descriptor", 0x192),
                ("gr_page_ready", 4),
            ),
        ),
        Linked("gr_hooks", "modules/granular/hooks.s", dram=True, include=granular_inc),
    ),
    symbol_refs=(
        SymbolRef(
            0x400D6438,
            0x40004008,
            "gr_hooks",
            "gr_render",
            note="FLEX source renderer: signed GRANULAR machine tracks and GRAN*-named samples use the granular engine",
        ),
    ),
    detours=(
        Detour(
            0x40031ECE,
            bytes.fromhex("20300c006002"),
            "gr_hooks",
            "gr_page",
            "FLEX playback page resolver: clone and relabel the controls for GRAN* samples on unsigned FLEX tracks",
            kind="jmp",
        ),
    ),
    conflicts=(
        ("SYNTH MACHINE", "both replace the FLEX renderer and playback-page resolver"),
        ("BLACKPYRAMIDS_303", "both render from the FLEX renderer entry 0x400d6438, which BLACKPYRAMIDS_303 takes alone"),
    ),
    gates=(
        Gate("tools/verify/verify_granular.py", remix_arg=False, venv=True),
        Gate("tools/verify/verify_granular_port.py", stage="image", venv=True),
    ),
)
