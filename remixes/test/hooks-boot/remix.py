"""HOOKS's boot bridge: BOOT TRACE beside STORE (with LFO PHASE SMOOTH, a native Part client) and the stock effects.

Both take the boot's call after the platform loader (0x40000512); the registry appends HOOKS,
which sends BOOT TRACE's note 3 and then runs STORE's activation (modules/hooks, boot).
"""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="hooks-boot",
    family="mods", evidence=(Evidence(Level.EMULATOR, ref="verify_hooks",
        note="verify_hooks: the boot chain under Unicorn and in this image"),),
    doc="BOOT TRACE beside STORE and LFO PHASE SMOOTH: HOOKS runs both at the boot's post-loader call.",
    modules=("STORE", "PAGES", "LFO PHASE SMOOTH", "BOOT TRACE",
             *stock.EFFECTS),
    fallback="NONE",
)
