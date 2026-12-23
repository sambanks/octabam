# `bus-parts` — BUS PARTS

<!-- no-screen: Changes an effect id as a Part is loaded; the FX2 page then shows SEND. -->

Bus projects made before the engines moved off the tracks hosted the delay on T1's FX2 and the reverb on T5's, and
each host's first two knobs were its own DEL and REV sends. With AUX FRAME the engines' ids are dry on a track. This
module turns such a host into [SEND](../send/README.md), whose two knobs are the same two, so the track sends what it
sent. In [`octabam-bus`](../../remixes/octabam-bus/README.md).

A detour at the body of the stock Part validator (`0x40002320`), which every Part of a bank passes as it is loaded and
KITS puts every Kit through, looks at each track's FX2 id (`+0x08 + t`). Another remix can give the engines' ids to
another effect (`octabam-verbs` has TRANSIENT on the delay's), so the id alone is not the sign: an engine's page 2
(`+0x304 + t·30`) always has a value on it, and TRANSIENT's is empty. An engine's id with an empty page 2 is left as it
is, dry.
