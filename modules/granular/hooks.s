| Granular source hooks; GNU as -mcpu=5475.
        .include "remix.inc"
        .set    GR_NEXT_RENDER, 0x40004008
        .if     HK_FLEX_RENDER
        .if     HK_HAS_NEXT_FLEX
        .set    GR_NEXT_RENDER, HK_NEXT_FLEX_RENDER
        .endif
        .endif

        .text
        .align  4
        .global gr_page, gr_pool_read, gr_render

| Fast-path FLEX renderer entry (0x400d6438): gr_render(track, ping, start, end).
| Unlatched non-START calls tail-jump straight to stock (or the next FLEX
| renderer) with no register frame and no path scan; only latched tracks or a
| frame's second call (end == 16) with the START bit (0x10) enter gr_render_track.
gr_render:
        move.l  4(%sp),%d0
        moveq   #7,%d1
        cmp.l   %d1,%d0
        bhi     .Lgr_stock
        move.l  %d0,%d1
        lsl.l   #8,%d1
        lea     gr_state,%a0
        adda.l  %d1,%a0
        moveq   #16,%d1
        tst.l   (%a0)
        bne     .Lgr_active
        cmp.l   16(%sp),%d1
        bne     .Lgr_stock
        lea     0x46104d0c,%a1
        adda.l  %d0,%a1
        btst    #4,(%a1)
        beq     .Lgr_stock
.Lgr_active:
        .if     GR_GUARD
        move.l  %a0,-(%sp)
        movea.l (0x46c82456).l,%a0
        mvz.b   (0x100b14cf).l,%d1
        bsr     .Lgr_signed
        movea.l (%sp)+,%a0
        tst.l   %d0
        beq.s   .Lgr_go
        clr.l   (%a0)
        bra.s   .Lgr_stock
.Lgr_go:
        .endif
        jmp     gr_render_track
.Lgr_stock:
        jmp     GR_NEXT_RENDER

| The stock page resolver's table load (d0 = machine, a0 = table, d3 = track,
| d1 = part, a1 = bank) has already been asserted by the manifest.
gr_page:
        .if     HK_PB_PAGE
        .if     HK_HAS_NEXT_PAGE
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        .endif
        .endif
        move.l  0(%a0,%d0.l*4),%d0
        .if     GR_GUARD
        cmpi.l  #0x400d31ae,%d0
        bne.s   .Lgr_page_not
        move.l  %d1,-(%sp)
        move.l  %a1,-(%sp)
        movea.l %a1,%a0
        move.l  %d3,%d0
        bsr     .Lgr_signed
        movea.l (%sp)+,%a1
        move.l  (%sp)+,%d1
        tst.l   %d0
        beq.s   .Lgr_page_try
        move.l  #0x400d31ae,%d0
        bra.s   .Lgr_page_not
.Lgr_page_try:
        move.l  #0x400d31ae,%d0
        .endif
        move.l  %d3,-(%sp)
        move.l  %d1,-(%sp)
        move.l  %a1,-(%sp)
        move.l  %d0,-(%sp)
        jsr     gr_resolve_page
        lea     16(%sp),%sp
        .if     HK_PB_PAGE
        .if     HK_HAS_NEXT_PAGE
        cmpi.l  #0x400d31ae,%d0
        beq.s   .Lgr_page_next
        lea     16(%sp),%sp
        jmp     0x40031ed6
.Lgr_page_not:
.Lgr_page_next:
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        jmp     HK_NEXT_PAGE
        .else
.Lgr_page_not:
        jmp     0x40031ed6
        .endif
        .else
        .if     GR_GUARD
.Lgr_page_not:
        .endif
        jmp     0x40031ed6
        .endif

        .if     GR_GUARD
| .Lgr_signed: a0 = bank, d1 = part, d0 = track -> d0 = 1 when the track is FLEX and signed by a
| machine present in this remix (NEIGHBOR's PLAYBACK column, Part' + 0x3c + 30*track), else 0.
| Clobbers d0, d1, a0, a1.
.Lgr_signed:
        cmpi.l  #4,%d1
        bcc.s   .Lgs_no
        cmpi.l  #8,%d0
        bcc.s   .Lgs_no
        move.l  %a0,%a1
        muls.w  #6322,%d1
        adda.l  %d1,%a0
        move.l  %a1,%d1
        cmpi.l  #0x40000000,%d1
        bcs.s   .Lgs_no
        cmpi.l  #0x48000000,%d1
        bcc.s   .Lgs_no
        adda.l  #0x8ed80,%a0
        mvz.b   0x22(%a0,%d0.l),%d1
        subq.l  #1,%d1
        bne.s   .Lgs_no
        muls.w  #30,%d0
        adda.l  %d0,%a0
        mvz.b   0x3c(%a0),%d0
        lsl.l   #8,%d0
        mvz.b   0x3d(%a0),%d1
        or.l    %d1,%d0
        lsl.l   #8,%d0
        mvz.b   0x3e(%a0),%d1
        or.l    %d1,%d0
        lsl.l   #8,%d0
        lea     .Lgr_sigs(%pc),%a1
1:      move.l  (%a1)+,%d1
        beq.s   .Lgs_no
        cmp.l   %d1,%d0
        bne.s   1b
        moveq   #1,%d0
        rts
.Lgs_no:
        moveq   #0,%d0
        rts
        .balign 4
.Lgr_sigs:
        gr_machine_sigs
        .endif

| Adapt the stock page-aware pool walker, which returns data in d0 and the
| contiguous frame count in d1, to the C out-parameter convention.
gr_pool_read:
        lea     -12(%sp),%sp
        movem.l %d2/%a2-%a3,(%sp)
        move.l  16(%sp),%d2
        move.l  20(%sp),%d0
        movea.l 24(%sp),%a2
        movea.l 28(%sp),%a3
        move.l  #1,-(%sp)
        move.l  %d0,-(%sp)
        move.l  %d2,-(%sp)
        jsr     0x4009499c
        lea     12(%sp),%sp
        move.l  %d0,(%a2)
        move.l  %d1,(%a3)
        movem.l (%sp),%d2/%a2-%a3
        lea     12(%sp),%sp
        rts
