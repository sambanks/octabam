| BUS PARTS: a Part whose FX2 hosted a bus engine opens with SEND there, sending what it sent.
|
| Before the engines ran off the tracks, T1's FX2 held the delay's id and T5's the reverb's, and each host's first two
| knobs were its own DEL and REV sends, SEND's two knobs. Those ids are other effects in other remixes, dry here. An
| engine's page 2 always has a value (its TIME, DENS or DIFF); the effects that share its id elsewhere keep nothing on
| theirs. So an engine's id with a page 2 that is not all zero becomes SEND's.
|
| The Part (docs/firmware/PARTS.md 1, PARAM_PAGES.md 5a): FX2 id +0x08+t; FX2 page 2 +0x304+t*30.

        .include "remix.inc"                    | ID_DELAY, ID_VERB, ID_SEND
        .text
        .globl  bp_validate

| 0x40002320, the stock Part validator's body: the Part at 100(sp); displaced `movea.l 100(sp),a0 ; tst.b 16(a0)`,
| whose flags the next instruction reads. d0, d1, a0, a1 are free here.
bp_validate:
        movea.l 100(%sp),%a0
        lea     0x304(%a0),%a1                  | the track's FX2 page 2
        addq.l  #8,%a0                          | and its FX2 id
        moveq   #7,%d1
1:      mvz.b   (%a0),%d0
        cmp.l   #ID_DELAY,%d0
        beq     2f
        cmp.l   #ID_VERB,%d0
        bne     3f
2:      move.l  (%a1),%d0
        bne     4f
        mvz.w   4(%a1),%d0
        beq     3f
4:      moveq   #ID_SEND,%d0
        move.b  %d0,(%a0)
3:      addq.l  #1,%a0
        lea     30(%a1),%a1
        subq.l  #1,%d1
        bpl     1b
        movea.l 100(%sp),%a0
        tst.b   16(%a0)
        jmp     0x40002328
