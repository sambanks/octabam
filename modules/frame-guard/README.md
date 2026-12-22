# FRAME GUARD

A frame interrupt that enters 110 to 190 µs late waits until it is 190 µs
late; one that enters 190 to 330 µs late waits until it is 330 µs late.
ColdFire only; no DSP code or state, nothing on the panel.
Author: Sam Banks. On hardware (Sam's MKII, 12 Nov 2026).

## The observed failure

The DSP raises the frame interrupt once a frame (362.8 µs) and the
ColdFire answers by sending it the next frame. At START and at a program
change one frame interrupt runs 475 to 585 µs (every image measured, with
and without USB), so the next one enters late.

Measured on Sam's MKII, 12 Nov 2026, `octabam`, first START after boot,
with a log of the last frame interrupts read over USB (33 logged STARTs
without the guard, on images without added delay or within 10 s of START):

| the next frame interrupt enters | what follows | STARTs | stalls |
|---|---|---|---|
| 128 to 149 µs late | one back-to-back frame interrupt, then the 362.8 µs grid | 8 | 0 |
| 149 and 155 µs late | two back-to-back frame interrupts, the second before its grid time, then none | 2 | 2 |
| 155 to 223 µs late | one frame skipped, then the grid | 23 | 0 |

After a stall the sequencer holds step 1, LOAD METER's DSP count is
constant, and the panel and USB answer; a power-cycle clears it. Rates
without the guard on that unit: 5 of 8 first STARTs (`octabam` without
SHATTER, 4-channel USB capture), 1 of 8 (20-channel capture, stock
crossbar priorities), 1 of 16 (4-channel capture, with the frame log), 0
of 8 with no capture (START frame 473 to 481 µs) and 0 of 8 with 60 µs
added to every frame interrupt and no capture (the next entry 163 to 180
µs late). A USB capture adds 25 to 30 µs to the START frame, which is what
moved it onto the boundary.

Outside the window, and not covered by this module: on a test image with
60 µs added to every frame interrupt and a 20-channel capture (the frame
interrupt at 91 % of the ColdFire), 1 of 16 first STARTs stalled with the
next entry 209 µs late and one skipped frame, and 7 of 16 froze the whole
unit (panel and USB) 8.2 s after START, at the pattern's wrap. Neither has
been seen on an image without the added delay.

Inferred, not measured: at that lateness the ColdFire's transfer chain is
still sending when the DSP starts its next frame, and the exchange loses
step. A core A log (the 513-word block reported from a STALL PROBE build,
Nov 2026) fits it. What would falsify the window as the whole cause on a
shipping image: a stall there with an entry lateness outside 110 to 190 µs
in the frame log.

## The change

One detour at the frame interrupt's entry `0x4000aad0`. `fg_in` keeps each
entry's lateness against the DSP's frame grid (the previous lateness plus
the interval between entries less a frame, floored at 0, modulo a frame;
DMA timer 3 at 132 MHz). An entry more than 110 and less than 190 µs late (or 190 to 330 µs late: see "The second band" below)
spins until it is 190 µs late, then the stock handler runs. The DSP then
skips one frame, as it does without the guard for an entry that late.
`fg_waits` counts the waits. After the skipped frame the next entry is on
time: a lateness within 20 µs of a whole frame counts as that frame.

Until 13 Nov 2026 (PR #1093 as merged) that reduction was at exactly one
grid frame, the lateness after a skip stayed at 362.7 µs, decayed 0.5 µs a
frame into the window about 0.12 s later, and about 150 on-time entries in
a row waited up to 80 µs each. A never-freezing frame log caught a stall
inside such a run of waits (`octabam`, program-change bursts, 20-channel
capture, 353 s into `kits-identity`); `kits-identity` stalled in 3 of 4
runs on images with that arithmetic. The unit results in this file were
taken with it.

Beside LOAD METER or BOOT TRACE, HOOKS owns the site and calls `fg_in`
before LOAD METER's entry, so LOAD METER's frame time leaves the wait out
and the demand loader's pump runs after it.

With the guard, same unit and day, 20-channel USB capture: 32 first STARTs
and 192 program changes without a stall (16 and 96 as test code inside
LOAD METER's entry, 16 and 96 as this module); every guarded entry was
followed by one skipped frame.

Not measured: what the skipped frame does to audio that is sounding at
that moment; an MKI; a remix other than `octabam`.

## The grid's length

The module's frame (`TGRID`) is 47,904 timer counts, 0.1 µs over the nominal
47,891.2, so that an error in the lateness fades. A measured unit's frame is
47,892.4 counts. Only an entry that is on time clears the lateness, so in a
run of late entries the excess adds up. At 0.5 µs over, 40 late entries in a
row read about 20 µs low. An entry 124 µs late then went through, the next
one was held at 212 µs instead of 190, and the exchange stopped. It took a
ColdFire at 98 %, with a heavy project and a USB recording. At 0.1 µs the
same run reads about 4 µs low.

`TGRID` has to stay above the real frame of every unit. Below it, on-time
entries would add up to a lateness and be held.

## The second band: 190 to 330 µs

With OCTA-303 or CX OSC on a track playing at START, `octabam-verbs`'s START frame interrupt
runs 570 to 615 µs, so the next entry is 210 to 250 µs late, past the first band. Two stalls
were logged that way (CX OSC with a USB capture, OCTA-303 without one): a START frame of
588 and 593 µs, the next entry 229 and 234 µs late, three entries on the grid, then none.
The panel answered and the sequencer held. On `octabam` the same machines' START frames ran
517 to 568 µs and entries 189 and 209 µs late ran on, but the frame-log section above has a
stall at 209 µs on a loaded image, and FAILURE_MODES.md one at 205 µs.

An entry 190 to 330 µs late now waits until it is 330 µs late (`LHI2`, `FG_LHI2` overrides
it, in timer counts). Every entry the second band held was followed by the one skipped frame
and the grid, and none of those STARTs stalled. 330 µs stays clear of `TNEAR` (342.8 µs),
where an entry counts as a whole frame late and on time. `FG_LHI` moves the first band's
edge the same way.

Not measured: how many STARTs the second band survives in a row (five were run); the audio
through the skipped frame; `octabam-bus`.

## The lower edge: 110 µs, not 140 (26 to 27 Nov 2026)

#1255 moved the edge to 140 µs (`FG_LLO`) because on an MKI with 8 recorders and 8 voices each bar
start's next entry is 127 to 134 µs late and, at 110 µs, the guard waited on it: an audible click
(#1173). It was reverted the next day.

Read over USB from a stalled MKII (27 Nov 2026, `octabam` at main `01dfe53c` with
`tools/hw/framelog.patch`, USB capture open, a program change or START from the host): the frame
interrupt count stopped, and the last entries were a 494 µs frame interrupt (the START frame), the
next entry 498.4 µs after it (135.6 µs late), then entries 293.4 and 269.8 µs after the previous
one, then none. Below the 140 µs edge, so the guard did not act. In the same log a 471.8 µs START
frame was followed by an entry 113.6 µs late, one 290 µs gap, and the unit ran on. The frame
interrupts in those images run 270 to 300 µs of the 362.8 µs period.

The MKI's harmless bar starts (up to 134 µs late) and the MKII's stall (135.6 µs late) are 1.6 µs
apart, so no single edge separates them on these two measurements. `FG_LLO` (timer counts, 132 a µs; 110 µs is 14,520) is a build-time override for testing other
edges: `FG_LLO=18480 make rmx REMIX=octabam BUILD=<tag>` builds the 140 µs edge; unset, the image is the
110 µs one. Not measured: the 110 µs edge on the image that stalled, over enough START and
program-change cycles to count.
