**DELAY PINGPONG** is the stock DELAY with extended behavior of the X parameter on the setup page. On the stock unit X is an OFF/ON switch for ping-pong; here it is a knob from −64 to +63. At 0 and 1 it is stock OFF and ON exactly. Above 1 it moves the delay's input to one side so a mono source ping-pongs. Below 0 it sets how much the repeats cross between the two sides. It replaces DELAY in place: aside from the X parameter the delay sounds and works as stock DELAY.

## Access

Select a track and open FX2 SETUP with [FUNC] + [FX2]. Choose **DELAY** from the list on the left; it keeps the stock name and position. X is the first knob on the setup page. This module is not in the official remixes; build the `delay-pingpong` remix to use it.

![FX2 SETUP with DELAY PINGPONG, X at −32: X, TAPE, DIR, SYNC, LOCK, PASS.](../../img/delay-pingpong/setup.png)

## Operation

- **Mono sources:** Set X between 2 and 63 and leave the track's BAL parameter centred on the AMP page. Lower values bounce less; 63 bounces hard left and right. See **Stereo/Panned sources** below for the repeat's panning behavior if BAL is not centered.

    ![Where a mono source's first four repeats land: centred at X −64, −32, 0 and 1; leaning left, right, left, right at 32; hard left, right, left, right at 63.](../../img/delay-pingpong/repeats.svg)

- **Stereo/Panned sources:** Below 0, X blends each side's repeats into the other. Just below 0 the blend is slight. At −32 the repeats are mono. At −64 the sides are almost fully swapped, as at 1 but with a trace of each side left in place. Each repeat goes through the blend again, so below 0 every repeat is narrower than the one before. A mono source sounds the same anywhere from −64 to 1. Above 1 a stereo source's repeats narrow towards one side and alternate sides; at 63 both sides are summed and bounce like a mono source.

    ![Where a stereo source's first four repeats land: full width at X 0; full width with the sides swapping each repeat at 1, and nearly so at −64; narrowing quickly with each repeat at −36 and −28, crossed over at −36; summed in the centre at −32; narrowing towards one side and alternating at 16 and 48; summed and bouncing hard left, right, left, right at 63.](../../img/delay-pingpong/repeats-stereo.svg)

- **Snapping X to useful values:** hold [FUNC] while turning X to step through −64, −42, −36, −32, −28, −22, 0, 1, 16, 32, 48 and 63, one value per click of the knob.

- **Turning X while repeats play:** from −64 to 1 a change applies at once to the repeats already in the delay, because the sides cross as the delay is read. Above 1 a change applies only to what enters the delay from then on; the repeats already in it fade out as they were. (Note that this means if X was set to −32 when the signal was sent to the delay, the repeats of that audio will remain mono even if X is set above 1 while the repeats are running.)

!!! warning "Stock firmware keeps X only as OFF or ON"
    - A stock project opens here with X at 0 or 1, stock OFF or ON, and sounds as it did on stock.
    - A stock OS, or an octabam image without DELAY PINGPONG, reads X 0 as OFF and any other value as ON: a slide (2–63) or a blend (−1 to −64) opens there as ping-pong.
    - Saving the project there writes X back as 0 or 1, and the value you set here is lost. Before taking a project to stock, keep a separate project backup if you want to keep X.

## Parameters

| Page | Knob | Range | Default | What it does |
|---|---|---|---|---|
| 1 | TIME | 1–128 | 48 | delay length; with SYNC on, in 256th notes (64 is one beat) |
| 1 | FB | 0–127 | 0 | feedback |
| 1 | VOL | 0–127 | 127 | level of the repeats |
| 1 | BASE | 0–127 | 0 | high-pass on the feedback loop |
| 1 | WDTH | 0–127 | 127 | low-pass on the feedback loop, relative to BASE |
| 1 | SEND | 0–127 | 0 | how much of the track goes into the delay |
| SETUP | X | −64–63 | 0 | 0 no cross-panning (stock OFF), 1 full ping-pong (stock ON), 2–63 full ping-pong and the input is moved to one side so mono sources bounce, −1 to −64 the repeats blended between the sides: mono at −32, nearly swapped at −64. [FUNC] + turn snaps to set values |
| SETUP | TAPE | OFF / ON | ON | pitch glide when TIME changes |
| SETUP | DIR | 0–127 | 127 | dry level |
| SETUP | SYNC | OFF / ON | ON | TIME follows the tempo |
| SETUP | LOCK | OFF / ON | OFF | repeater: holds what is in the delay |
| SETUP | PASS | OFF / ON | OFF | lets the dry signal through while LOCK is on |

## Delay Architecture

![DELAY PINGPONG: the dry path through DIR to the output; the delay path through X SLIDE, SEND and the rings, read back through BASE/WDTH and X CROSS to the output (VOL) and the feedback (FB).](../../img/delay-pingpong/path.svg)
![X CROSS blends from almost fully swapped at −64 through mono at −32 to almost none at −1, none at 0, and full from 1 up; X SLIDE is none up to 1 and turns up to full at 63.](../../img/delay-pingpong/x.svg)

X sets two stages. **X CROSS** swaps or blends the repeats between the sides as the delay is read back, so it acts on the repeats and on the feedback. The blending behavior when X<0 is placed on a curve to give more X values that don't coalesce to mono too quickly with successive repeats. **X SLIDE** moves what goes into the delay towards the right side. The dry signal goes around both. 
