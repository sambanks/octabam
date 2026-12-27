# AUX RETURNS

<!-- no-screen: The module mixes the bus engines into MAIN and adds no controls or screens. -->

Delay and reverb feed the stereo mixer directly. T1 and T5 are
ordinary tracks. Each engine's WET controls its own return.

With MASTER TRACK off, the returns enter MAIN before recorder packing.
With it on, they enter the stereo input of the master before T8 processing.
The mixer never takes a send from T8.

The SEND effect taps audio before the track fader. Taking the track level down
can leave a live send. Turn DEL and REV down to stop feeding the effects
while their tails decay.

## Signal path

[AUX FRAME](../aux-frame/README.md) runs the engines once per block. Without it (`remixes/test/aux-returns`), the
T1 and T5 FX2 calls run them and only the wet stores move. Each server uses the block rotation and
the starting sample of the current call to address a stereo ring. A split
call continues at its sample offset.

| Shared DSP words | Use |
|---|---|
| 0x36200–0x362ff | Delay from core B |
| 0x36300–0x363ff | Reverb from core A |
| 0x36400–0x36401 | Delay and reverb write pointers |

Each ring holds eight blocks of 16 stereo samples. Core A mixes before
the next rotation. It reads one block behind the last rotation, then
clears the consumed samples. The master path divides the sum by four
before the stock gain stage. The normal path adds it to lanes 2 and 3 of
the output ring.

The mixer loops execute 20 instructions per stereo sample on the normal
path and 22 on the master path. These exclude setup and memory waits.
