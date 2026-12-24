# AUX FRAME

<!-- no-screen: The module runs the bus engines once per DSP frame and adds no controls or screens. -->

Delay and reverb run once per 16-sample block, even when T1 and T5
play no trigs or have different effects. Use SEND in FX2 on any of T1–T7
to feed the buses. A track using FILTER instead has no send. T8 cannot
send the master mix back into the effects.

The engines start with the knob defaults from their manifests. Only the
per-track send levels have panel controls in this fixture. The engines' own
ids, and the ids of effects the remix lacks, run the null stub: a track that
holds one is dry. [BUS PARTS](../bus-parts/README.md) turns an older bus
project's engine hosts into SEND.
Other saved host settings and scene locks do not control the new engines.

## Frame processing

After the four track calls and the record swap, core A calls the reverb
and core B calls the delay. The build links the two private entry points
before redirecting the track dispatch entries. Each hook replays the
displaced record-copy setup when it returns.

Core A clears the shared memory at boot. The reverb uses word address
0x36500 as its base and the delay uses 0x36600.

| Offset | Contents |
|---|---|
| 0x00–0x83 | Engine state |
| 0xa0–0xb3 | Parameter record with tempo from word 31 of the current stock record |
| 0xc0–0xdf | Silent stereo input |
| 0xff | Initialization flag |

The engine's own DEL and REV stay zero so it never counts as a sender.
Core A's rotation numbers the blocks for both cores. Core B works out this
block's number once a frame, between its two handshakes with core A, where
core A can't be changing it. The delay and core B's SEND calls use that
number, so tracks 1–4 and tracks 5–7 reach the engines in the same block
on every boot. The reverb always reads the
delay feed at its DLY setting because both engines run continuously.

[AUX RETURNS](../aux-returns/README.md) mixes the stereo rings. With
AUX FRAME the mixer reads three blocks behind the last rotation to allow
for skew between cores. The stock mixer runs before the next engine calls.
