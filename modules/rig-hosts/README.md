# `rig-hosts` — RIG HOSTS

A ColdFire patch that sets the FX2 effects a new Part starts with. In `octabam-bus`, whose
engines run off the tracks ([AUX FRAME](../aux-frame/README.md)), that is SEND on T1 to T7 and the stock DELAY
on T8. In a remix without AUX FRAME (`remixes/test/bus`) T1 gets BusDelay and T5 gets
BusVerb, and the new Part hosts the bus.

The part-defaults
initialiser (`0x40005638`, the routine that gives a new part FX1 = FILTER
and FX2 = DELAY on every track) is detoured three times: the FX2 default
load jumps to `righosts.s`, which writes FX1 = NONE and the FX2 id by
track (with hosted engines, BusDelay on T1 and BusVerb on T5; the stock DELAY, Echo Freeze, for
its beat repeat, on T8 the master, SEND on every other track); and each
track's FX2 page-1 and page-2 defaults come from that track's own
descriptor through the id table instead of the stock DELAY's. The ids
come from the manifests at build time.

In a hosted remix the engines are hidden from the FX2 chooser and locked to their host
slot, so this is what makes a new project host the bus. An older project keeps its stored ids: host it with `python3 tools/hw/ot_project.py host <project>`.
