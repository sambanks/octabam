| VERB PARTS and STOCK VERB PARTS: a Part saved with the other remix's reverb opens on this one's, the most similar
| one at the nearest settings. VERB PARTS (VP_BACK 0) turns PLATE, SPRING and DARK REV into VERBERATION in PLATE,
| ROOM and HALL mode; STOCK VERB PARTS (VP_BACK 1) turns VERBERATION into the stock reverb of its mode.
|
| Every Part passes the stock Part validator 0x40002318(part) when its bank is loaded, working and saved copy, and
| KITS puts every Kit of kits.work through it: the conversion is there, before the validator reads a byte. The two
| routines that apply a Part to the engine, 0x40009094(bank, p) (a Part apply: Part paste, reload, the current
| pattern's Part) and 0x40009e00(bank, p) (the pattern-change apply), convert the working Part (bank, p) as well,
| for a Part that reached RAM some other way.
|
| For each track whose FX2 id is one of the other remix's, the id becomes this one's and the six page-1 and six
| page-2 bytes are the matching reverb's: its defaults, with the knobs convert.py's tables carry over. No chooser
| offers those ids in a remix with this module, so a Part that holds one was saved under the other remix.
|
| The Part (docs/firmware/PARTS.md 1, PARAM_PAGES.md 5a): working Part = 0x400e21e0 + bank*0x9b340 + 0x8ed80
| + p*0x18b2; FX2 id +0x08+t; FX2 page 1 +0x12c+t*24; FX2 page 2 +0x304+t*30.

        .include "remix.inc"                    | VP_BACK, VB_ID and the tables
        .text
        .globl  vp_apply
        .globl  vp_patapply
        .globl  vp_validate

| 0x40002320, the validator's body (every machine's own validator ends by jumping here): the Part at 100(sp);
| displaced `movea.l 100(sp),a0 ; tst.b 16(a0)`, whose flags the next instruction reads.
vp_validate:
        movea.l 100(%sp),%a0
        bsr     vp_part
        movea.l 100(%sp),%a0
        tst.b   16(%a0)
        jmp     0x40002328

| Both sites are a few instructions in, after the stock routine has its arguments in registers and before it
| reads the Part: the routines' entries are VARISPEED's (rp_apply1, rp_apply2), whose stubs replay the prologue
| and come back here.
| 0x400090aa in 0x40009094: a5 = bank, a6 = p; displaced `move.b %d0,0x80001828` (d0 = bank)
vp_apply:
        lea     -28(%sp),%sp
        movem.l %d0-%d3/%a0-%a2,(%sp)
        move.l  %a5,%d0
        move.l  %a6,%d1
        bsr     vp_convert
        movem.l (%sp),%d0-%d3/%a0-%a2
        lea     28(%sp),%sp
        move.b  %d0,0x80001828                  | displaced
        jmp     0x400090b0

| 0x40009e10 in 0x40009e00: d6 = bank, d5 = p; displaced `move.b %d6,0x80001828`
vp_patapply:
        lea     -28(%sp),%sp
        movem.l %d0-%d3/%a0-%a2,(%sp)
        move.l  %d6,%d0
        move.l  %d5,%d1
        bsr     vp_convert
        movem.l (%sp),%d0-%d3/%a0-%a2
        lea     28(%sp),%sp
        move.b  %d6,0x80001828                  | displaced
        jmp     0x40009e16

| d0 = bank, d1 = part; clobbers d0-d3, a0-a2 (the callers save them)
vp_convert:
        cmp.l   #15,%d0
        bhi     vp_done
        cmp.l   #3,%d1
        bhi     vp_done
        move.l  #0x9b340,%d2
        muls.l  %d0,%d2
        move.l  #0x18b2,%d3
        muls.l  %d1,%d3
        add.l   %d3,%d2
        add.l   #0x40170f60,%d2                 | 0x400e21e0 + 0x8ed80
        movea.l %d2,%a0                         | the working Part
        bra     vp_part
vp_done:
        rts

| a0 = a Part: every track's FX2 converted. Clobbers d0-d1, a0-a1.
vp_part:
        lea     -36(%sp),%sp
        movem.l %d2-%d7/%a2-%a4,(%sp)
        moveq   #0,%d3                          | track
vp_track:
        mvz.b   8(%a0,%d3.l),%d0                | its FX2 id
        .if     VP_BACK
        cmp.l   #VB_ID,%d0
        bne     vp_next
        .else
        sub.l   #0x14,%d0
        cmp.l   #2,%d0
        bhi     vp_next                         | not one of the three
        .endif
        move.l  %d3,%d1
        moveq   #24,%d2
        muls.l  %d2,%d1
        lea     0x12c(%a0),%a3
        adda.l  %d1,%a3                         | its FX2 page 1
        move.l  %d3,%d1
        moveq   #30,%d2
        muls.l  %d2,%d1
        lea     0x304(%a0),%a4
        adda.l  %d1,%a4                         | its FX2 page 2
        .if     VP_BACK
        bsr     vp_back
        .else
        bsr     vp_forward
        .endif
        move.b  %d1,8(%a0,%d3.l)                | the new id
        lea     vp_new,%a1
        moveq   #5,%d2
vp_out: move.b  0(%a1,%d2.l),%d1
        move.b  %d1,0(%a3,%d2.l)
        move.b  6(%a1,%d2.l),%d1
        move.b  %d1,0(%a4,%d2.l)
        subq.l  #1,%d2
        bpl     vp_out
vp_next:
        addq.l  #1,%d3
        cmp.l   #8,%d3
        blt     vp_track
        movem.l (%sp),%d2-%d7/%a2-%a4
        lea     36(%sp),%sp
        rts

| d0 = a row of twelve default bytes in vp_tab: into vp_new. Clobbers d1, d2, a1, a2.
vp_defaults:
        lea     vp_tab,%a2
        moveq   #12,%d2
        muls.l  %d0,%d2
        adda.l  %d2,%a2
        lea     vp_new,%a1
        moveq   #11,%d2
1:      move.b  0(%a2,%d2.l),%d1
        move.b  %d1,0(%a1,%d2.l)
        subq.l  #1,%d2
        bpl     1b
        rts

| \table's byte for the knob at \knob, in the row of 128 at offset d4, into vp_new+\slot. A knob byte is 0-127.
        .macro  CARRY table, knob, slot
        mvz.b   \knob,%d1
        and.l   #127,%d1
        add.l   %d4,%d1
        lea     \table,%a2
        move.b  0(%a2,%d1.l),%d1
        move.b  %d1,\slot(%a1)
        .endm

        .if     !VP_BACK
| d0 = the kind (0 PLATE, 1 SPRING, 2 DARK), a3 and a4 = its pages: vp_new, and d1 = VERBERATION's id.
| convert.py's `forward`. Clobbers d2, d4, a1, a2.
vp_forward:
        bsr     vp_defaults
        move.l  %d0,%d4
        lsl.l   #7,%d4
        CARRY   vp_time, 0(%a3), 0
        CARRY   vp_size, 0(%a3), 7
        CARRY   vp_hp, 3(%a3), 3
        CARRY   vp_lp, 4(%a3), 4
        mvz.b   5(%a3),%d1                      | MIX
        cmp.l   #1,%d0
        beq     1f                              | SPRING REV has no MIXF
        tst.b   5(%a4)
        beq     1f
        lsr.l   #1,%d1
1:      move.b  %d1,5(%a1)
        moveq   #0,%d4
        tst.l   %d0
        bne     2f
        CARRY   vp_gate, 2(%a3), 2              | PLATE REV: GATE, and LP the darker of its LP and DAMP
        mvz.b   4(%a1),%d2
        CARRY   vp_damp, 1(%a3), 4
        mvz.b   4(%a1),%d1
        cmp.l   %d2,%d1
        bls     3f
        move.b  %d2,4(%a1)
        bra     3f
2:      cmp.l   #2,%d0
        bne     3f
        CARRY   vp_pre, 0(%a4), 8               | DARK REV: PRE
3:      moveq   #VB_ID,%d1
        rts
        .else
| a3 and a4 = VERBERATION's pages: vp_new, and d1 = the stock reverb's id. convert.py's `back`. Clobbers d0, d2,
| d4-d7, a1, a2.
vp_back:
        mvz.b   0(%a4),%d5                      | TYPE
        cmp.l   #3,%d5
        bls     1f
        moveq   #3,%d5
1:      lea     vp_kind,%a2
        mvz.b   0(%a2,%d5.l),%d0                | the stock kind
        bsr     vp_defaults
        move.l  %d5,%d4
        lsl.l   #7,%d4                          | TYPE's row
        mvz.b   0(%a3),%d1                      | the decay: TIME's, and SIZE's against the mode's own
        and.l   #127,%d1
        add.l   %d4,%d1
        lea     vp_verb,%a2
        mvs.w   0(%a2,%d1.l*2),%d6
        mvz.b   1(%a4),%d1
        and.l   #127,%d1
        add.l   %d4,%d1
        lea     vp_sizes,%a2
        mvs.w   0(%a2,%d1.l*2),%d1
        add.l   %d1,%d6
        move.l  %d0,%d1                         | the stock TIME nearest to it
        lsl.l   #8,%d1
        lea     vp_stock,%a2
        adda.l  %d1,%a2
        move.l  #0x7fffffff,%d7
        moveq   #0,%d2
2:      mvs.w   (%a2)+,%d1
        sub.l   %d6,%d1
        bpl     3f
        neg.l   %d1
3:      cmp.l   %d7,%d1
        bge     4f
        move.l  %d1,%d7
        move.b  %d2,0(%a1)
4:      addq.l  #1,%d2
        cmp.l   #128,%d2
        blt     2b
        CARRY   vp_hp, 3(%a3), 3
        move.b  5(%a3),%d1                      | MIX
        move.b  %d1,5(%a1)
        tst.l   %d0
        beq     5f
        CARRY   vp_lp, 4(%a3), 4
        cmp.l   #2,%d0
        bne     6f
        moveq   #0,%d4
        CARRY   vp_pre, 2(%a4), 6               | DARK REV: PRE
        bra     6f
5:      CARRY   vp_damp, 4(%a3), 1              | PLATE REV: LP is its DAMP
        moveq   #0,%d4
        CARRY   vp_gate, 2(%a3), 2
6:      moveq   #0x14,%d1
        add.l   %d0,%d1
        rts
        .endif

        .data
vp_new: .space  12, 0
