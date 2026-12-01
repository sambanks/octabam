**DELAY PINGPONG** is the stock DELAY with extended behavior of the X parameter on the setup page. On the stock unit X is an OFF/ON switch for ping-pong; here it is a knob that sets how much the repeats cross between the two sides, and above the stock ON point it moves the delay's input to one side so a mono source ping-pongs. It replaces DELAY in place: the delay sounds and works as stock DELAY, with X at 0 and 64 being stock OFF and ON exactly.

## Access

Select a track and open FX2 SETUP with [FUNC] + [FX2]. Choose **DELAY** from the list on the left; it keeps the stock name and position. X is the first knob on the setup page. This module is not in the official remixes; build the `delay-pingpong` remix to use it.

![FX2 SETUP with DELAY PINGPONG, X at 96: X, TAPE, DIR, SYNC, LOCK, PASS.](../../img/delay-pingpong/setup.png)

## Operation

- **Mono sources:** Set X between 65 and 127 and leave the track's BAL parameter centred on the AMP page. Lower values bounce less; 127 bounces hard left and right. See **Stereo/Panned sources** below for the repeat's panning behavior if BAL is not centered.

    ![Where a mono source's first four repeats land: centred at X 0, 32 and 64; leaning left, right, left, right at 96; hard left, right, left, right at 127.](../../img/delay-pingpong/repeats.svg)

- **Stereo/Panned sources:** Below 64, X narrows a stereo source's repeats towards mono at 32, then crosses them over towards 64. Each repeat goes through the blend again, so between 0 and 64 every repeat is narrower than the one before. A mono source sounds the same anywhere from 0 to 64. Above 64 a stereo source's repeats narrow towards one side and alternate sides; at 127 both sides are summed and bounce like a mono source.

    ![Where a stereo source's first four repeats land: full width at X 0; narrowing with each repeat at 16 and 48, crossed over at 48; summed in the centre at 32; full width with the sides swapping each repeat at 64; narrowing towards one side and alternating at 85 and 107; summed and bouncing hard left, right, left, right at 127.](../../img/delay-pingpong/repeats-stereo.svg)

- **Turning X while repeats play:** from 0 to 64 a change applies at once to the repeats already in the delay, because the sides cross as the delay is read. Above 64 a change applies only to what enters the delay from then on; the repeats already in it fade out as they were. (Note that this means if X was set to 32 when the signal was sent to the delay, the repeats of that audio will remain mono even if X is set above 64 while the repeats are running.)

!!! warning "Stock firmware keeps X only as OFF or ON"
    - A stock project saved with X ON opens here with X at 1, a very slight blend that sounds close to straight feedback. Set X to 64 for stock ping-pong.
    - A stock OS, or an octabam image without DELAY PINGPONG, reads X 0 as OFF and any other value as ON: a blend (1–63) opens as ping-pong.
    - Saving the project there writes X back as 0 or 1, and the value you set here is lost. Opened here again, a ping-pong X saved that way comes back as 1. Before taking a project to stock, set X to 0 or 64, the two values stock keeps exactly, or keep a separate project backup.

## Parameters

| Page | Knob | Range | Default | What it does |
|---|---|---|---|---|
| 1 | TIME | 0–127 | 47 | delay length; with SYNC on, in 256th notes (64 is one beat) |
| 1 | FB | 0–127 | 0 | feedback |
| 1 | VOL | 0–127 | 127 | level of the repeats |
| 1 | BASE | 0–127 | 0 | high-pass on the feedback loop |
| 1 | WDTH | 0–127 | 127 | low-pass on the feedback loop, relative to BASE |
| 1 | SEND | 0–127 | 0 | how much of the track goes into the delay |
| SETUP | X | 0–127 | 0 | 0 no cross-panning (stock OFF), 1–31 no cross panning and progressively blended to mono, 32 mono repeats, 33–63 same as 1–31 but with cross panning, 64 full ping-pong (stock ON), 65–127 full ping-pong and the input is moved to one side so mono sources bounce |
| SETUP | TAPE | OFF / ON | ON | pitch glide when TIME changes |
| SETUP | DIR | 0–127 | 127 | dry level |
| SETUP | SYNC | OFF / ON | ON | TIME follows the tempo |
| SETUP | LOCK | OFF / ON | OFF | repeater: holds what is in the delay |
| SETUP | PASS | OFF / ON | OFF | lets the dry signal through while LOCK is on |

## Delay Architecture

![DELAY PINGPONG: the dry path through DIR to the output; the delay path through X SLIDE, SEND and the rings, read back through BASE/WDTH and X CROSS to the output (VOL) and the feedback (FB).](../../img/delay-pingpong/path.svg)
![X turns up the cross from none at 0 to full at 64; above 64 the cross stays full and the slide turns up to full at 127.](../../img/delay-pingpong/x.svg)

X sets two stages. **X CROSS** swaps the repeats between the sides as the delay is read back, so it acts on the repeats and on the feedback. **X SLIDE** moves what goes into the delay towards the right side. The dry signal goes around both.
