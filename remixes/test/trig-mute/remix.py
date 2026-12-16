"""stock effects with TRIG MUTE, plus PLOCKS P2 (with SCENES P2, STORE and EVENTS)
to prove [TRIG] + [FUNC] + knob turn still removes page-2 parameter locks."""

from remix.schema import Proof, Remix
from remix import stock

REMIX = Remix(
    name="trig-mute",
    family="mods", proof=Proof.CHECK, proof_note="",
    doc="stock effects with TRIG MUTE: mute a single trig without deleting it.",
    modules=("TRIG MUTE", "SCENES P2", "STORE", "EVENTS", "PLOCKS P2",
             *stock.EFFECTS),
    fallback="NONE",
)
