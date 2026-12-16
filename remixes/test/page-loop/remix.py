"""stock effects with PAGE LOOP: loop one page of one track, in time; TRACK PATTERNS and
DIRECT_JUMP_KYOTI (with BATCH_BUGFIXES, which it requires) for verify_page_loop's tp_other,
tp_self, tp_short, tp_partial and dj scenarios."""

from remix.schema import Proof, Remix
from remix import stock

REMIX = Remix(
    name="page-loop",
    family="mods", proof=Proof.CHECK, proof_note="",
    doc="stock effects with PAGE LOOP: loop one page of one track, in time.",
    modules=("PAGE LOOP", "TRACK PATTERNS", "DIRECT_JUMP_KYOTI", "BATCH_BUGFIXES",
             *stock.EFFECTS),
    fallback="NONE",
)
