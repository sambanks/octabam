"""PICKUP XFADE -- seamless loop-point and overdub punch crossfades for Pickup
Machines (`machine == 4`).

Stock OS 1.40C Pickup Machines click at the loop wrap (`END -> 0`) and on
overdub transitions for four separate reasons inside `0x400068e4`:
  1. `FIN` and `FOUT` default to `0`, and at 1:1 playback rate (`0x4000823e`)
     the voice renderer copies sample `END - 1` straight into sample `0` with
     no crossfade across the loop boundary.
  2. When an initial take ends mid-frame (`1 <= END - write_pos < 16`, such as
     `82,687` samples at 128 BPM), `0x40006f90` skips the `END` clamp on
     Pickup tracks and clears `fp@(12)` before `0x400073b4` computes the
     frame's input gain, writing zeros to the last `1..15` samples before `END`.
  3. When `write_pos` wraps `END -> 0`, `0x40007050` and `0x400070a0` force
     the existing-buffer keep gain `fp@(64) = 0xe0000000` (unity) immediately,
     defeating `0x40007486`'s S-curve keep-gain ramp so `buf[0]` snaps on at
     full level during an initial-take -> overdub transition (`REC1 -> REC1`).
  4. Overdub punch-in and punch-out with `FIN = 0, FOUT = 0` step input gain
     between `0` and `1` in zero samples.

PICKUP XFADE hooks six Pickup-guarded sites in `0x400068e4` to crossfade up to
256 stereo frames (`5.8 ms` at 44.1 kHz) of live post-roll continuation across
`END -> 0` on initial takes, clamp mid-frame initial-take `END`, ramp keep gain
across initial-take -> overdub wrap, taper overdub punch-in and punch-out with
complementary raised-cosine weights (`alpha_k + (1 - alpha_k) == 1`, zero gain
accumulation across repeated passes), and backstop residual discontinuities
with an idempotent curvature-compensated C^2 quintic seam guard. Non-Pickup
machines (`STATIC`, `FLEX`, `THRU`, `NEIGHBOR`) take none of the paths.
"""

from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module

H = bytes.fromhex

ARM_SITE = 0x400069B6
ARM_STOCK = H("23c2400d6430")              # movel %d2,0x400d6430

IDLE_SITE = 0x40006B98
IDLE_STOCK = H("70ff60000db8")             # moveq #-1,%d0 ; braw 0x40007954

CLAMP_SITE = 0x40006F90
CLAMP_STOCK = H("4aaf0080661a")            # tstl %sp@(128) ; bnes 0x40006fb0

ODUB_WRAP_SITE = 0x400070DA
ODUB_WRAP_STOCK = H("74021d42000b")        # moveq #2,%d2 ; moveb %d2,%fp@(11)

FRAME_SITE = 0x400078C4
FRAME_STOCK = H("226f00804a89")            # moveal %sp@(128),%a1 ; tstl %a1

END_SITE = 0x40007918
END_STOCK = H("4ebae52e4fef0010")          # jsr %pc@(0x40005e48) ; lea %sp@(16),%sp

_ARENA = (("ARENA_BASE", 0x40A955E0),)

MODULE = Module(
    name="pickup-xfade",
    key="PICKUP XFADE",
    kind=Kind.CF_PATCH,
    category=Category.FIXES,
    author="TWildberger",
    author_url="https://github.com/TWildberger",
    evidence=(
        Evidence(
            Level.EMULATOR,
            ref="tools/verify/verify_pickup_xfade.py",
            note="Unicorn unit matrix (16/24-bit, multi-page, periodic identity, 20-pass overdub unity gain, non-Pickup isolation) + full firmware Pickup take and overdub A/B seam measurements",
        ),
    ),
    doc="Crossfades the Pickup Machine loop seam (`END -> 0`) and overdub punches so Pickup loops play and overdub without boundary clicks.",
    linked=(
        Linked(
            "pxf",
            "modules/pickup-xfade/pickup_xfade_unit.s",
            cpu="5475",
            dram=True,
            defsyms=_ARENA,
        ),
    ),
    detours=(
        Detour(ARM_SITE, ARM_STOCK, "pxf", "pxf_arm_stub",
               "0x400068e4 Pickup recording start: latch take/overdub source routing and punch-in taper"),
        Detour(IDLE_SITE, IDLE_STOCK, "pxf", "pxf_idle_stub",
               "0x400068e4 idle exit: stream remaining 16-sample post-roll crossfade blocks"),
        Detour(CLAMP_SITE, CLAMP_STOCK, "pxf", "pxf_clamp_stub",
               "0x400068e4 Pickup initial-take END clamp: keep tail samples non-zero on non-multiple-of-16 lengths"),
        Detour(ODUB_WRAP_SITE, ODUB_WRAP_STOCK, "pxf", "pxf_odub_wrap_stub",
               "0x400068e4 Pickup initial-take -> overdub wrap: raised-cosine fade-in on existing head samples"),
        Detour(FRAME_SITE, FRAME_STOCK, "pxf", "pxf_frame_stub",
               "0x400068e4 Pickup pack tail: 256-sample raised-cosine punch-in taper on overdub start"),
        Detour(END_SITE, END_STOCK, "pxf", "pxf_end_stub",
               "0x400068e4 Pickup recording stop: crossfade post-roll across END -> 0 and run C^2 seam guard",
               pad_to=8),
    ),
    gates=(
        Gate("tools/verify/verify_pickup_xfade.py", venv=True, stage="image"),
        Gate("tools/verify/verify_c_units.py", remix_arg=False),
    ),
)
