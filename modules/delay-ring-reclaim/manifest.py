"""DELAY RING RECLAIM -- reclaim tracks 1-7's 9.42 MiB ColdFire delay rings; stock DELAY then runs only on track 8.

Stock OS 1.40C allocates eight 1,411,328-byte delay rings in ColdFire SDRAM at
0x47502c10..0x47fc7410 (uncached 0x4f502c10..0x4ffc7410, 11,290,624 bytes in
all), clears all eight at boot (0x40002fb4: 705,664 x 16 B), and runs eDMA tap
reads, filter updates and eDMA ring writes across all eight tracks every frame
in 0x400031a0 (docs/firmware/COLDFIRE_DELAY.md). Even with DELAY REST, boot
still zeroes all eight rings and the first 11,025 frames (4.0 s) still DMA-read
and DMA-write every ring before rest engages.

On a bus rig whose tracks 1-7 feed the DSP bus via SEND and leave stock DELAY
(id 0x08, Echo Freeze) to track 8 (internal track 7, the master track), tracks
0..6's seven rings at 0x47502c10..0x47e6eb10
(uncached 0x4f502c10..0x4fe6eb10: 7 x 1,411,328 = 9,879,296 bytes = 9.42 MiB)
are dead SDRAM. The FX2 chooser still offers DELAY on tracks 1-7 (octabam-bus lets
any track have it): with this module a track 1-7 DELAY passes the dry sound only.

DELAY RING RECLAIM:
  1. Rewrites the boot clear at 0x40002fb4 to start at track 7's ring
     (0x4fe6eb10) for 88,208 x 16 bytes (1,411,328 B), leaving the 9,879,296
     reclaimed bytes untouched at boot and saving 9.42 MiB of uncached SDRAM
     writes during startup.
  2. Detours 0x400031a0 so tracks 0..6 unconditionally skip all eDMA tap reads,
     eDMA status polls, filter updates and eDMA ring writes from frame 0 onward,
     forcing the unity-dry non-DELAY gain path even if an unstamped Part still
     holds FX2 == 0x08 on tracks 0..6, and running only stock's bit-exact EMAC
     dry-gain ramp. Track 7 (T8) keeps full stock DELAY functionality and rests
     automatically after one silent lap (11,025 frames), matching DELAY REST.
  3. Exports `drr_reclaimed_base` (0x47502c10), `drr_reclaimed_uncached`
     (0x4f502c10) and `drr_reclaimed_bytes` (9,879,296). When STEM REC shares
     the remix, STEM REC places its 8 MiB zero-copy streaming ring inside the
     reclaimed span instead of allocating a 1,366-page DramRegion, returning
     +8.0 MiB (+1,366 pages) of audio page arena to Flex and track recorders.
"""

from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module, Poke

H = bytes.fromhex
U = "drr"

RECLAIMED_BASE = 0x47502C10
RECLAIMED_UNCACHED = 0x4F502C10
TRACK_RING_STRIDE = 1411328
RECLAIMED_TRACKS = 7
RECLAIMED_BYTES = RECLAIMED_TRACKS * TRACK_RING_STRIDE          # 9,879,296 B (0x0096bf00)
T7_RING_UNCACHED = RECLAIMED_UNCACHED + RECLAIMED_BYTES         # 0x4fe6eb10

MODULE = Module(
    name="delay-ring-reclaim",
    key="DELAY RING RECLAIM",
    kind=Kind.CF_PATCH,
    category=Category.FIXES,
    author="TWildberger",
    author_url="https://github.com/TWildberger",
    evidence=(Evidence(
        Level.EMULATOR,
        ref="verify_delay_ring_reclaim",
        note="tools/verify/verify_delay_ring_reclaim.py: boot clear isolation, 8-track ColdFire + eDMA "
             "equivalence (tracks 0..6 unity dry from frame 0, track 7 active stock DELAY + 1-lap silence "
             "rest), ot_emu --watch-mem zero-write proof over 0x47502c10..0x47e6eb10 across boot/load/play, "
             "and STEM REC +1,366-page (+8.0 MiB) sample-arena reclaim",
    ),),
    doc=("Reclaims tracks 1-7's 9.42 MiB stock ColdFire delay rings, skipping their boot clear and eDMA transfers "
         "from frame 0, and frees 8 MiB (+1,366 pages) of sample RAM when paired with STEM REC. Stock DELAY then "
         "echoes on track 8 only."),
    linked=(Linked(U, "modules/delay-ring-reclaim/reclaim.s", cpu="5475", dram=True),),
    pokes=(
        Poke(0x40002FB6, expect=H("4f502c10"), write=T7_RING_UNCACHED.to_bytes(4, "big"),
             note="delay boot clear: start at track 7's ring 0x4fe6eb10, skipping reclaimed tracks 0..6"),
        Poke(0x40002FBC, expect=H("000ac480"), write=(TRACK_RING_STRIDE // 16).to_bytes(4, "big"),
             note="delay boot clear: zero 88,208 x 16 B (track 7 only) instead of 705,664 x 16 B"),
    ),
    detours=(
        Detour(0x4000332A, H("203980005f90"), U, "drr_first",
               "prologue track 0 tap read: unconditionally skipped on reclaimed track 0"),
        Detour(0x40003502, H("206f004c71a80007"), U, "drr_fx2_guard",
               "per-track FX2 == 8 check: tracks 0..6 force unity-dry non-DELAY path; track 7 runs stock",
               pad_to=8),
        Detour(0x400035A8, H("3039fc04507e"), U, "drr_wait_and_next",
               "tap eDMA wait + next-track prefetch: skipped on tracks 0..5; track 6 prefetches track 7 only"),
        Detour(0x4000362A, H("287980006180"), U, "drr_seam",
               "filter/mix seam: tracks 0..6 run dry ramp only; track 7 runs stock DELAY with 1-lap silence rest"),
        Detour(0x4000377A, H("4aaf0070670a"), U, "drr_write",
               "ring eDMA write: tracks 0..6 never write; track 7 writes when active and skips when resting"),
    ),
    conflicts=(
        ("DELAY REST", "DELAY RING RECLAIM subsumes DELAY REST on track 8 and permanently reclaims tracks 1-7's rings"),
        ("TAPE ECHO", "TAPE ECHO replaces 0x4000361a and writes per-track delay rings inside the reclaimed 9.42 MiB span"),
    ),
    gates=(Gate("tools/verify/verify_delay_ring_reclaim.py", venv=True, stage="image"),),
)
