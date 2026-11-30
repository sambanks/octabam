| VOID panel icons. The feedback bitmap and widget calling convention are
| the same as SHATTER; the KEY switch is the sidechain nine-position switch.
        .text
        .global void_wid_hpf, void_wid_fdbk, fmt_key, void_key_widget
        .set STOCK_WIDGET, 0x400479b4
        .set BLIT, 0x400128a8
        .set SPRINTF, 0x40013a08

fmt_key:
        movel   %sp@(8),%d0
        cmpil   #9,%d0
        blo     fmt_key_ok
        moveq   #0,%d0
fmt_key_ok:
        lea     fmt_key_tab(%pc),%a0
        movew   %a0@(0,%d0:l:2),%d1
        andil   #0xffff,%d1
        addal   %d1,%a0
        movel   %a0,%sp@(8)
        jmp     SPRINTF

void_key_widget:
        jmp     sw9_widget

void_wid_hpf:
        moveq   #0,%d0
        bra     wid
void_wid_fdbk:
        moveq   #1,%d0
        bra     wid

| widget(x, y, slot, value, flags, fmt, window)
wid:
        lea     %sp@(-44),%sp
        moveml  %d2-%d7/%a2-%a6,%sp@
        movel   %d0,%d7
        movel   %sp@(64),%d5
        movel   %d5,%d0
        btst    #1,%d5
        bne     wid_stock
        bset    #1,%d0
        movel   %d0,%sp@(64)
wid_stock:
        movel   %sp@(72),%sp@-
        movel   %sp@(72),%sp@-
        movel   %sp@(72),%sp@-
        movel   %sp@(72),%sp@-
        movel   %sp@(72),%sp@-
        movel   %sp@(72),%sp@-
        movel   %sp@(72),%sp@-
        jsr     STOCK_WIDGET
        lea     %sp@(28),%sp
        movel   %d5,%sp@(64)
        btst    #1,%d5
        bne     wid_out
        movel   %sp@(60),%d6
        tstl    %d7
        beq     ic_hpf

| Same CX/SHATTER box and conditional feedback loop.
ic_fdbk:
        lea     img_fdbk(%pc),%a0
        bsr     copy
        tstl    %d6
        beq     ic_fdbk_n
        lea     img_loop(%pc),%a0
        bsr     orimg
ic_fdbk_n:
        lea     data(%pc),%a0
        moveq   #16,%d0
ic_fdbk_lsl:
        movel   %a0@,%d1
        lsll    #1,%d1
        andil   #0xfff80000,%d1
        movel   %d1,%a0@+
        subql   #1,%d0
        bge     ic_fdbk_lsl
        bra     blit

| High-pass response: low left, high right. Bit 31 is the bottom row.
| The knee moves right with cutoff and rises almost vertically.
ic_hpf:
        bsr     ic_clr
        movel   %d6,%d7
        moveq   #14,%d0
        mulul   %d0,%d7
        moveq   #127,%d0
        divul   %d0,%d7
        moveq   #0,%d0
        moveq   #2,%d1
        movel   %d7,%d2
        bsr     hline
        movel   %d7,%d0
        moveq   #2,%d1
        moveq   #9,%d2
        bsr     vline
        movel   %d7,%d0
        moveq   #9,%d1
        movel   %d7,%d2
        addql   #1,%d2
        bsr     hline
        movel   %d7,%d0
        addql   #1,%d0
        moveq   #9,%d1
        moveq   #11,%d2
        bsr     vline
        movel   %d7,%d0
        addql   #1,%d0
        moveq   #11,%d1
        moveq   #16,%d2
        bsr     hline

blit:
        movel   %sp@(64),%d0
        btst    #0,%d0
        beq     blit1
        lea     data(%pc),%a0
        moveq   #16,%d0
blit_inv:
        movel   %a0@,%d1
        eoril   #0xfff00000,%d1
        movel   %d1,%a0@+
        subql   #1,%d0
        bge     blit_inv
blit1:
        movel   %sp@(52),%d0
        addql   #7,%d0
        movel   %d0,%sp@-
        movel   %sp@(52),%d0
        addql   #1,%d0
        movel   %d0,%sp@-
        movel   %sp@(80),%sp@-
        pea     bmp(%pc)
        jsr     BLIT
        lea     %sp@(16),%sp
wid_out:
        moveml  %sp@,%d2-%d7/%a2-%a6
        lea     %sp@(44),%sp
        rts

ic_clr:
        lea     data(%pc),%a0
        moveq   #16,%d0
ic_clr1:
        clrl    %a0@+
        subql   #1,%d0
        bge     ic_clr1
        rts
copy:
        lea     data(%pc),%a1
        moveq   #16,%d0
copy1:
        movel   %a0@+,%a1@+
        subql   #1,%d0
        bge     copy1
        rts
orimg:
        lea     data(%pc),%a1
        moveq   #16,%d0
orimg1:
        movel   %a0@+,%d1
        orl     %d1,%a1@+
        subql   #1,%d0
        bge     orimg1
        rts
| vline(x=d0, row0=d1, row1=d2) inclusive
vline:
        cmpil   #16,%d0
        bgt     vline_out
        lea     data(%pc),%a0
        lea     %a0@(0,%d0:l:4),%a0
        movel   #0x80000000,%d3
        lsrl    %d1,%d3
vline1:
        orl     %d3,%a0@
        lsrl    #1,%d3
        addql   #1,%d1
        cmpl    %d1,%d2
        bge     vline1
vline_out:
        rts
| hline(x0=d0, row=d1, x1=d2) inclusive
hline:
        lea     data(%pc),%a0
        movel   #0x80000000,%d3
        lsrl    %d1,%d3
hline1:
        cmpil   #16,%d0
        bgt     hline_out
        lea     %a0@(0,%d0:l:4),%a1
        orl     %d3,%a1@
        addql   #1,%d0
        cmpl    %d0,%d2
        bge     hline1
hline_out:
        rts

fmt_key_tab:
        .word   fmt_key_self-fmt_key_tab, fmt_key_t1-fmt_key_tab
        .word   fmt_key_t2-fmt_key_tab, fmt_key_t3-fmt_key_tab
        .word   fmt_key_t4-fmt_key_tab, fmt_key_t5-fmt_key_tab
        .word   fmt_key_t6-fmt_key_tab, fmt_key_t7-fmt_key_tab
        .word   fmt_key_t8-fmt_key_tab
fmt_key_self: .asciz "SELF"
fmt_key_t1: .asciz "T1"
fmt_key_t2: .asciz "T2"
fmt_key_t3: .asciz "T3"
fmt_key_t4: .asciz "T4"
fmt_key_t5: .asciz "T5"
fmt_key_t6: .asciz "T6"
fmt_key_t7: .asciz "T7"
fmt_key_t8: .asciz "T8"
        .align 2
bmp:
        .long   17, 13, 1, data, mask
mask:
        .rept   17
        .long   0xfff80000
        .endr
data:
        .fill   17, 4, 0
img_fdbk:
        .long   0x00000000, 0x00000000, 0x00000000, 0x00000000
        .long   0x00000000, 0x3f800000, 0x20800000, 0x20800000
        .long   0x20800000, 0x20800000, 0x20800000, 0x3f800000
        .long   0x00000000, 0x00000000, 0x00000000, 0x00000000
        .long   0x00000000
img_loop:
        .long   0x00000000, 0x00000000, 0x07f00000, 0x0e100000
        .long   0x04100000, 0x00100000, 0x00100000, 0x00100000
        .long   0x00100000, 0x00100000, 0x00100000, 0x00100000
        .long   0x04100000, 0x07f00000, 0x00000000, 0x00000000
        .long   0x00000000

| Reuse the sidechain's stock-style switch without exporting its names.
        .set UIS_LOCAL, 1
        .set UIS_NO_SW3, 1
        .set UIS_NO_CLIP, 1
        .include "modules/sidechain-compressor/upstream/tools/ui_switch.s"
