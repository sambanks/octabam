| Granular source hooks; GNU as -mcpu=5475.
        .text
        .align  4
        .global gr_page, gr_pool_read, gr_render

| Fast-path FLEX renderer entry (0x400d6438): gr_render(track, ping, start, end).
| Unlatched non-START calls tail-jump straight to stock (0x40004008) with no
| register frame and no path scan; only latched tracks or a frame's second call
| (end == 16) with the START bit (0x10) enter gr_render_track.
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
        jmp     gr_render_track
.Lgr_stock:
        jmp     0x40004008

| The stock page resolver's table load (d0 = machine, a0 = table, d3 = track,
| d1 = part, a1 = bank) has already been asserted by the manifest.
gr_page:
        move.l  0(%a0,%d0.l*4),%d0
        move.l  %d3,-(%sp)
        move.l  %d1,-(%sp)
        move.l  %a1,-(%sp)
        move.l  %d0,-(%sp)
        jsr     gr_resolve_page
        lea     16(%sp),%sp
        jmp     0x40031ed6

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
