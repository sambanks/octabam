| MODULATION -- the stop kill reaches MODULATION as it reaches the stock reverbs.
|
| Stock 0x40004d04, in the frame's DSP-record pass (0x40004bd4): the test of the
| track's bit in the kill mask (stack +50, from 0x8000184b: all eight from
| stop-and-rewind, 0x400a10fc; one cleared when its track triggers again). A
| track in the mask goes on to 0x40004d0c, which zeroes the stock reverbs'
| slots; one out of it to 0x40004d2e. This detour replays the test and, for a
| track in the mask whose FX1 id (record +54) is MODULATION's, sets MODE's knob
| field (FX1 slot 6, record +36: x:(r6+$c) bits 16-23) to 127, a value MODE
| (five values) never has; the FX2 id (+56) the same, on FX2 slot 6 (+48), for
| an image whose MODULATION runs on FX2 too. modulation.asm goes dry and clears
| its lines while it reads 127. The record is rewritten every frame before this
| pass, so the mark holds exactly while the mask bit does.
|
| BBD and VERBERATION detour 0x40004d0c, the instruction after this span: this
| detour ends by jumping there, so either can share a remix with it.

        .include "remix.inc"                    | MOD_ID
        .text
        .globl  mo_kill

mo_kill:
        move.l  50(%sp),%d2                     | displaced: the kill mask
        btst    %d4,%d2                         | displaced: this track's bit
        beq.s   9f
        moveq   #MOD_ID,%d1                     | the id this remix gave MODULATION
        mvz.w   54(%a2),%d0                     | the track's FX1 id
        cmp.l   %d1,%d0
        bne.s   1f
        moveq   #0x7f,%d0
        move.b  %d0,36(%a2)                     | FX1 MODE = 127: the kill's mark
1:      mvz.w   56(%a2),%d0                     | the track's FX2 id
        cmp.l   %d1,%d0
        bne.s   2f
        moveq   #0x7f,%d0
        move.b  %d0,48(%a2)                     | FX2 MODE = 127
2:      jmp     0x40004d0c                      | stock: the reverbs' test (d0, d1 reloaded there)
9:      jmp     0x40004d2e                      | displaced: beq.s, a track out of the mask
