"""Firmware-free DSP56300 Tape Echo hot-loop bench. Steady presets only."""

import math
import re
from pathlib import Path

import numpy as np

from bench import render
from study import here

src = (Path(__file__).resolve().parents[3] / "modules/tapeecho/cpu_tables.h").read_text()


def arr(name):
    return [
        int(i)
        for i in re.findall(
            r"-?\d+", src.split(" " + name + "[")[1].split("=")[1].split(";")[0]
        )
    ]


def q(f):
    return min(8388607, max(-8388608, round(f * 8388608))) & 0xFFFFFF


def word(f):
    return f"${q(f):06x}"


def flutter_targets():
    # The published rate changes only on a flutter wrap. Bake a repeatable
    # list of rates, independently of audio, using the reference PRNG sequence.
    phase, rate, rng = 751934170, 973915, 0x6D2B79F5
    target = rate
    for _ in range(128):
        while True:
            rate += int((target - rate) / 16)
            phase += 16 * rate
            wrap = phase >= 2**32
            if wrap:
                phase -= 2**32
                rng ^= (rng << 13) & 0xFFFFFFFF
                rng ^= rng >> 17
                rng ^= (rng << 5) & 0xFFFFFFFF
                target = 779132 + (rng & 0x3FFFF)
            for _ in range(16):
                rng = (1664525 * rng + 1013904223) & 0xFFFFFFFF
            if wrap:
                break
        yield target


def build(par):
    time, fb, wow, sync, mix, age, bpm24, _lane = par
    assert 720 <= bpm24 <= 7200 and sync in (0, 1)
    assert all(0 <= knob <= 127 for knob in par[:6])
    ticks = [3, 4, 6, 8, 12, 16, 18, 24, 32, 36, 48, 72]
    target = (
        (1323000 * ticks[time * 12 // 128] * 256 // bpm24) / 256
        if sync
        else 2048 + 64 * time
    )
    idx = (min(8, max(1, 17640 / int(target))) - 1) * 8
    tone = np.reshape(arr("te_tone"), (128, 57, 3)) / 2**31
    coeff = tone[age, math.floor(idx)] * (1 - idx % 1) + tone[age, math.ceil(idx)] * (
        idx % 1
    )
    g, h1, h2 = map(word, np.array(arr("te_hp")) / 2**31)
    gl, l1, l2 = map(word, coeff)
    feed = word(arr("te_feedback")[fb] / 2**31)
    drive = word(arr("te_record_gain")[0] / 2**31)
    # cpu.c gain() and tape_block() crossfade linearly across the whole knob.
    blend = (mix * 16909320) / 2**31
    dry, wet = word(1 - blend), word(blend)
    factor = math.ceil((target + 200) / 15744)
    assert 1 <= factor <= 9
    order = 0 if factor == 1 else min(62, 10 * factor + 2)
    fir = np.sinc(np.arange(-order // 2, order // 2 + 1) / factor) * np.kaiser(
        order + 1, 6
    )
    fir /= fir.sum()
    table = [
        q(math.tanh(1.7 * i / 64 / (1 + 0.4 * i / 64)) / 1.7 / 4) for i in range(257)
    ]
    table += list(map(q, fir))
    for k in range(factor):
        rel = (k + order // 2 - target) / factor
        table.extend([-math.floor(rel), q(rel % 1)])
    # X state 00..01 cursor, valid. 02..09 filter memories and carries.
    # 0a..0d FIR, decimator cursor and phase. 0f hiss. 10..1a oscillators,
    # motion ramp, sub-word phase carries and rate index. 1b..1f spare.
    # The wet path carries quarter scale, restored in the stereo output.
    hiss = round(arr("te_hiss")[age] / 32)
    filters = f"""
; HP and LP. Q3.21 samples, Q1.23 coefficients. Carry low bits on both sections.
move a,x1
move x:(r7+$04),a
move x:(r7+$08),a0
move #>{g},y1
move x1,x0
mac x0,y1,a
move x:(r7+$02),x0
mac -x0,y1,a
mac -x0,y1,a
move x:(r7+$03),x0
mac x0,y1,a
move x:(r7+$02),x0
move x0,x:(r7+$03)
move x1,x:(r7+$02)
move x:(r7+$04),x0
move #>{h1},y1
mac x0,y1,a
move x:(r7+$05),x0
move #>{h2},y1
mac x0,y1,a
move a0,x:(r7+$08)
move a,x1
move x:(r7+$06),b
move x:(r7+$09),b0
move #>{gl},y1
move x1,x0
mac x0,y1,b
move x:(r7+$05),x0
mac x0,y1,b
move x:(r7+$04),x0
mac x0,y1,b
mac x0,y1,b
move x0,x:(r7+$05)
move x1,x:(r7+$04)
move x:(r7+$06),x0
move #>{l1},y1
mac x0,y1,b
move x:(r7+$07),x0
move #>{l2},y1
mac x0,y1,b
move x:(r7+$06),x0
move x0,x:(r7+$07)
move b0,x:(r7+$09)
move b,x:(r7+$06)
; Mono drive and feedback
move b,x0
move #>{feed},y1
mpy x0,y1,a
mac x0,y1,a
; 24-bit noise inside the feedback loop.
move x:(r7+$0f),x0
move #>1664525,y1
mpy x0,y1,b
asr b
move b0,b
add #>$6ef35f,b
move b1,x:(r7+$0f)
move b1,x0
move #>{hiss},y1
mac x0,y1,a
move #>{drive},y1
move x:(r0),x0
mac x0,y1,a
move x:(r0+n0),x0
mac x0,y1,a
; Record FIR [1,6,1]/8 and interpolated odd-symmetric transfer curve
move a,x1
move x1,a
move x:(r7+$0b),x0
add x0,a
move x:(r7+$0a),x0
sub x0,a
sub x0,a
asr #3,a,a
add x0,a
move x0,x:(r7+$0b)
move x1,x:(r7+$0a)
move a,x1
abs a
move a,x0
move x0,a
move x0,b
lsr #15,a
add #>$3000,a
move a1,r1
and #>$7fff,b
lsl #8,b
move b1,y1
move p:(r1)+,a
move p:(r1),b
sub a,b
move b,x0
mac x0,y1,a
move x1,b
tst b
bpl pluscur
neg a
pluscur:
"""
    output = (
        f"""
move x:(r7+$06),x0
move #>{wet},y1
mpy x0,y1,a
mpy x0,y1,b
asl #2,a,a
asl #2,b,b
move #>{dry},y1
move x:(r0),x0
mac x0,y1,a
move a,x:(r0)+
move x:(r0),x0
mac x0,y1,b
move b,x:(r0)+
"""
        if mix
        else """
move (r0)+
move (r0)+
"""
    )
    init = """
init:
move #>$ffffff,m5
move #>$ffffff,m4
move r7,r5
clr a
do #32,>izdone
move a,x:(r5)+
izdone:
nop
move x:>$213,r4
nop
move x:(r4),a
move a1,x:(r7+$00)
add #>15744,a
move a1,x:(r7+$0c)
move a1,r5
clr a
do #64,>coldend
move a,y:(r5)+
coldend:
nop
rts
proc:
move #>$ffffff,m1
move #>$3d7f,m4
move #>$3d7f,m5
move #>$3f,m3
move x:(r7+$00),r4
move x:(r7+$0c),r3
move #>$1,n0
"""
    inc = """
move x:(r7+$01),a
add #>1,a
move #>15744,x0
cmp x0,a
tgt x0,a
move a1,x:(r7+$01)
"""
    if factor == 1 and int(target) == target:
        read = f"""
move #>{(-int(target)) & 0xFFFFFF},n5
move r4,r5
nop
move (r5)+n5
nop
do n7,>lapend
move x:(r7+$01),a
move #>{int(target)},x0
cmp x0,a
blt nocell
move y:(r5)+,a
bra fetched
nocell:
move (r5)+
clr a
fetched:
"""
        write = "move a,y:(r4)+\n" + inc
    else:
        read = f"""
do n7,>lapend
move x:(r7+$0d),a
lsl a
add #>{0x3000 + len(table) - 2 * factor},a
move a1,r1
move r4,r5
nop
move p:(r1)+,a
move a1,x0
neg a
move a1,n5
move x:(r7+$01),a
cmp x0,a
blt nocell
move (r5)+n5
move p:(r1),y1
move y:(r5)+,a
move y:(r5),b
sub a,b
move b,x0
mac x0,y1,a
bra fetched
nocell:
clr a
fetched:
"""
        write = (
            f"""
; Parallel antialias FIR at the write rate, 64-word aligned Y history.
move a,y:(r3)
move x:(r7+$0d),a
tst a
bne skipfir
move #>$3101,r1
clr a
move y:(r3)-,x0
do #{order},>firend
move p:(r1)+,y1
mac x0,y1,a y:(r3)-,x0
firend:
nop
move p:(r1)+,y1
mac x0,y1,a
; A stride of 64 would jump to the next buffer on the longest preset.
move #>{(order + 2) % 64},n3
nop
move (r3)+n3
nop
move a,y:(r4)
bra advphas
skipfir:
move (r3)+
advphas:
move x:(r7+$0d),a
add #>1,a
move #>{factor},x0
cmp x0,a
blt nextphs
move (r4)+
"""
            + inc
            + """
clr a
nextphs:
move a1,x:(r7+$0d)
"""
            if factor > 1
            else "move a,y:(r4)+\n" + inc
        )
    tail = """
nop
lapend:
nop
move r4,x:(r7+$00)
move r3,x:(r7+$0c)
move #>$ffffff,m3
move #>$ffffff,m4
move #>$ffffff,m5
rts
"""
    if wow:
        offsets = 0x3000 + len(table) - 2 * factor
        sbase = 0x3000 + len(table)
        table.extend(q(math.sin(2 * math.pi * i / 256)) for i in range(257))
        fbase = 0x3000 + len(table)
        table.extend(flutter_targets())

        def sine(slot, amplitude):
            return f"""
move x:(r7+${slot:02x}),a
move a1,b
lsr #16,a
add #>{sbase},a
move a1,r1
and #>$ffff,b
lsl #7,b
move b1,y1
move p:(r1)+,a
move p:(r1),b
sub a,b
move b,x0
mac x0,y1,a
move a,x0
move #>{round(int(amplitude * 256 * wow * 16909320 / 2**31) * 128 / factor)},y1
mpy x0,y1,a
"""

        init = init.replace(
            "coldend:\nnop",
            """coldend:
nop
move #>2937242,x0
move x0,x:(r7+$11)
move #>13,x0
move x0,x:(r7+$19)
move #>973915,x0
move x0,x:(r7+$12)
move x0,x:(r7+$13)
""",
        )
        motion = f"""
do n7,>lapend
; Oscillators at 1/16, linearly interpolated position ramp at audio rate.
move x:(r7+$14),a
tst a
bne skipmod
move x:(r7+$18),a
add #>77913,a
move a1,x0
and #>$f,a
move a1,x:(r7+$18)
move x0,a
lsr #4,a
move x:(r7+$10),x0
add x0,a
move a1,x:(r7+$10)
move x:(r7+$13),a
move x:(r7+$12),x0
sub x0,a
tst a
bge ratepos
add #>15,a
ratepos:
asr #4,a,a
add x0,a
move a1,x:(r7+$12)
move a1,x0
move x:(r7+$19),a
add x0,a
move a1,x0
and #>$f,a
move a1,x:(r7+$19)
move x0,a
lsr #4,a
move a1,y0
move x:(r7+$11),x0
add x0,a
move a1,x:(r7+$11)
lsr a
move a1,x0
move x0,a
move y0,b
lsr b
move b1,x0
cmp x0,a
bge noflut
move x:(r7+$1a),a
add #>{fbase},a
move a1,r1
move x:(r7+$1a),a
add #>1,a
and #>$7f,a
move a1,x:(r7+$1a)
move p:(r1),x0
move x0,x:(r7+$13)
noflut:
{sine(16, 159)}
move a,x:(r7+$15)
{sine(17, 1 + age / 32)}
move x:(r7+$15),x0
add x0,a
move x:(r7+$16),x0
sub x0,a
asr #4,a,a
move x:(r7+$17),b
add #>{round(64 / factor)},b
move b1,x0
cmp x0,a
tgt x0,a
sub #>{2 * round(64 / factor)},b
move b1,x0
cmp x0,a
tlt x0,a
move a1,x:(r7+$17)
skipmod:
move x:(r7+$14),a
add #>1,a
and #>$f,a
move a1,x:(r7+$14)
move x:(r7+$16),a
move x:(r7+$17),x0
add x0,a
move a1,x:(r7+$16)
move a1,x1
move x:(r7+$0d),a
lsl a
add #>{offsets},a
move a1,r1
move r4,r5
nop
move p:(r1)+,b
move p:(r1),a
lsr #8,a
sub x1,a
move a1,x0
and #>$7fff,a
lsl #8,a
move a1,y1
move x0,a
asr #15,a,a
move a1,x0
sub x0,b
move b1,x0
neg b
move b1,n5
move x:(r7+$01),a
cmp x0,a
blt nocell
move (r5)+n5
nop
move y:(r5)+,a
move y:(r5),b
sub a,b
move b,x0
mac x0,y1,a
bra fetched
nocell:
clr a
fetched:
"""
        read = motion
    text = init + read + filters + write + output + tail
    return (
        "\n".join(l if l.endswith(":") else "        " + l for l in text.splitlines())
        + "\n",
        table,
        factor,
    )


def simulate(p, x, split=None, dirty=0x5A, dual=False):
    code, table, stride = build(p)
    y, meta = render(code, table, x, split, dirty, dual)
    return y, dict(stride=stride, **meta)
