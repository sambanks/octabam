        .include "remix.inc"
        .text
        .global aux_publish, ax_tab, ax_dirty, ax_flush, ax_mode
        .global ax_st_loadall_pre, ax_st_loadmask_pre, ax_st_newproj, ax_st_bankw_post
        .global ax_st_pstore_pre, ax_st_pstore_post, ax_st_preload_post, ax_st_answer
        .global ax_st_fromcs1, ax_st_partclear
        .set F_COPY, 0x40016388
        .set FMAGIC, 0x41555842
        .set TAB_B, 2048
        .set BANK_B, 128
        .set CLIENT_ID, 13

| Applied engine context, independent of the track latches. The level
| page rotates every frame. Even pages send delay, odd pages reverb.
aux_publish:
        movea.l 0x80003c10,%a0
        lea -12(%sp),%sp
        movem.l %d0-%d1/%a1,(%sp)
        mvzb 0x80001828,%d0
        mvzb 0x80001829,%d1
        cmpi.l #15,%d0
        bhi.s ax_invalid
        cmpi.l #3,%d1
        bhi.s ax_invalid
        lsl.l #2,%d0
        add.l %d1,%d0
        lsl.l #5,%d0
        lea ax_tab,%a1
        adda.l %d0,%a1
        move.l 0x80004800,%d1
        andi.l #1,%d1
        beq.s 1f
        lea 12(%a1),%a1
1:      addi.l #0x5a00,%d1
        move.w %d1,116(%a0)
        move.w 2(%a1),118(%a0)
        move.l 4(%a1),120(%a0)
        move.l 8(%a1),124(%a0)
        bra.s 2f
ax_invalid:
        clr.w 116(%a0)
2:      movem.l (%sp),%d0-%d1/%a1
        lea 12(%sp),%sp
        rts

| Delay mode changes apply the same sparse defaults as the host editor.
ax_mode:
        AX_DELAY_DEFAULTS
        rts

ax_flush:
        lea -60(%sp),%sp
        movem.l %d0-%d7/%a0-%a6,(%sp)
        bsr ax_write_if_dirty
        movem.l (%sp),%d0-%d7/%a0-%a6
        lea 60(%sp),%sp
        rts

ax_st_partclear:
        and.l #3,%d0
        mvzb 0x100b14ce,%d1
        and.l #15,%d1
        lsl.l #2,%d1
        add.l %d1,%d0
        lsl.l #5,%d0
        lea ax_tab,%a0
        adda.l %d0,%a0
        lea ax_default,%a1
        moveq #8,%d0
1:      move.l (%a1)+,(%a0)+
        subq.l #1,%d0
        bne.s 1b
        moveq #1,%d0
        move.l %d0,ax_dirty
        rts

| File handling follows the AUDIOMIDIOUT STORE client. One bank contains
| four 32-byte records instead of sixteen pattern rows.
ax_clear:
        move.l  %a1,-(%sp)
        moveq   #0,%d2
1:      btst    %d2,%d1
        beq.s   3f
        move.l  %d2,%d0
        lsl.l   #7,%d0
        lea     ax_tab,%a0
        adda.l  %d0,%a0
        moveq   #BANK_B/4,%d0
        lea ax_default,%a1
2:      move.l  (%a1)+,(%a0)+
        subq.l  #1,%d0
        bne.s   2b
3:      addq.l  #1,%d2
        cmpi.l  #16,%d2
        bne.s   1b
        movea.l (%sp)+,%a1
        rts

| ax_write -> d0 = 0 when auxbus.work holds ax_tab.
ax_write:
        move.l  %d2,-(%sp)
        tst.l   ax_backup
        beq.s   1f
        clr.l   ax_backup              | the refused file kept as auxbus.bak
        lea     FMT_WORK,%a0
        lea     ax_psrc,%a1
        moveq   #0,%d0
        jsr     store_path
        lea     FMT_BAK,%a0
        lea     ax_path,%a1
        moveq   #0,%d0
        jsr     store_path
        clr.l   -(%sp)
        pea     ax_psrc
        pea     ax_path
        jsr     F_COPY
        lea     12(%sp),%sp
1:      lea     ax_tab,%a0
        move.l  #TAB_B,%d0
        moveq   #0,%d1
        jsr     store_crc32
        move.l  %d0,ax_hdr+12
        move.l  #FMAGIC,%d0
        move.l  %d0,ax_hdr
        moveq   #1,%d0
        move.l  %d0,ax_hdr+4
        move.l  #TAB_B,%d0
        move.l  %d0,ax_hdr+8
        lea     FMT_WORK,%a0
        lea     ax_path,%a1
        moveq   #0,%d0
        jsr     store_path
        lea     ax_path,%a0
        lea     MODE_W,%a1
        lea     ax_ctx,%a2
        jsr     store_fopen
        tst.l   %d0
        bmi.s   8f
        lea     ax_hdr,%a0
        moveq   #16,%d0
        jsr     store_fwrite
        move.l  %d0,%d2
        lea     ax_tab,%a0
        move.l  #TAB_B,%d0
        jsr     store_fwrite
        subq.l  #1,%d0
        bne.s   7f
        subq.l  #1,%d2
        bne.s   7f
        jsr     store_fclose
        moveq   #0,%d0
        bra.s   9f
7:      jsr     store_fclose
8:      addq.l  #1,ax_cnt_ioerr
        moveq   #-1,%d0
9:      move.l  (%sp)+,%d2
        rts

ax_write_if_dirty:
        tst.l   ax_dirty
        beq.s   1f
        tst.l   ax_nowrite
        bne.s   1f
        bsr     ax_write
        tst.l   %d0
        bne.s   1f
        clr.l   ax_dirty
1:      rts

| ax_read: d1 = a bank mask -> d0 = 0 those banks read, 1 no file, 2 a file
| that is not auxbus.work version 1 or fails its CRC (ax_tab untouched then).
ax_read:
        lea     -12(%sp),%sp
        movem.l %d2-%d3/%a2,(%sp)
        move.l  %d1,%d3
        lea     FMT_WORK,%a0
        lea     ax_path,%a1
        moveq   #0,%d0
        jsr     store_path
        lea     ax_path,%a0
        lea     MODE_R,%a1
        lea     ax_ctx,%a2
        jsr     store_fopen
        tst.l   %d0
        bpl.s   1f
        moveq   #1,%d0
        bra.w   9f
1:      lea     ax_hdr,%a0
        moveq   #16,%d0
        jsr     store_fread
        subq.l  #1,%d0
        bne.w   7f
        lea     ax_hdr,%a0
        move.l  (%a0),%d0
        cmp.l   #FMAGIC,%d0
        bne.w   7f
        moveq   #1,%d0
        cmp.l   4(%a0),%d0
        bne.w   7f
        move.l  8(%a0),%d0
        cmp.l   #TAB_B,%d0
        bne.w   7f
        lea     ax_stage,%a0
        move.l  #TAB_B,%d0
        jsr     store_fread
        subq.l  #1,%d0
        bne.w   7f
        jsr     store_fclose
        lea     ax_stage,%a0
        move.l  #TAB_B,%d0
        moveq   #0,%d1
        jsr     store_crc32
        cmp.l   ax_hdr+12,%d0
        bne.w   6f
        moveq   #0,%d2
2:      btst    %d2,%d3
        beq.s   4f
        move.l  %d2,%d0
        lsl.l   #7,%d0
        lea     ax_stage,%a0
        adda.l  %d0,%a0
        lea     ax_tab,%a1
        adda.l  %d0,%a1
        moveq   #BANK_B/4,%d1
3:      move.l  (%a0)+,(%a1)+
        subq.l  #1,%d1
        bne.s   3b
4:      addq.l  #1,%d2
        cmpi.l  #16,%d2
        bne.s   2b
        moveq   #0,%d0
        bra.s   9f
7:      jsr     store_fclose
6:      addq.l  #1,ax_cnt_bad
        moveq   #2,%d0
9:      movem.l (%sp),%d2-%d3/%a2
        lea     12(%sp),%sp
        rts

| ax_load: d1 = a bank mask: those banks from auxbus.work; at defaults when it has
| none (a new project, or one saved before the file existed); at defaults and never
| overwritten when it is refused.
ax_load:
        move.l  %d1,ax_mask
        bsr     ax_read
        tst.l   %d0
        beq.s   9f
        move.l  %d0,-(%sp)
        move.l  ax_mask,%d1
        bsr     ax_clear
        move.l  (%sp)+,%d0
        cmpi.l  #2,%d0
        bne.s   9f
        moveq   #1,%d0
        move.l  %d0,ax_nowrite
        moveq   #CLIENT_ID,%d0          | STORE's list: the prompt offers what to do with it
        moveq   #0,%d1
        jsr     store_refuse
9:      rts

| ax_copy: a0 = the source format, a1 = the destination format: one of the
| project's auxbus files copied over the other -> d0 < 0 on an error.
ax_copy:
        move.l  %a1,-(%sp)
        lea     ax_psrc,%a1
        moveq   #0,%d0
        jsr     store_path
        move.l  (%sp)+,%a0
        lea     ax_path,%a1
        moveq   #0,%d0
        jsr     store_path
        clr.l   -(%sp)
        pea     ax_psrc
        pea     ax_path
        jsr     F_COPY
        lea     12(%sp),%sp
        rts

| ---- STORE's handlers (modules/store/store.s); each may clobber every register
ax_st_loadall_pre:
        clr.l   ax_nowrite
        clr.l   ax_dirty
        clr.l   ax_needfile
        move.l  #0xffff,%d1
        bra     ax_load

| The power-up: stock restores the current bank from CS1 (fromcs1) and reads
| the others from their files (a masked load without it). ax_tab has no CS1
| copy, so the current bank is added to that masked load's mask: every bank
| comes from auxbus.work.
ax_st_loadmask_pre:                    | d1 = the mask
        move.l  ax_needfile,%d0
        beq.s   1f
        clr.l   ax_needfile
        subq.l  #1,%d0
        moveq   #1,%d2
        lsl.l   %d0,%d2
        or.l    %d2,%d1
1:      bra     ax_load

ax_st_fromcs1:                         | d0 = the bank stock restored from CS1
        and.l   #15,%d0
        addq.l  #1,%d0
        move.l  %d0,ax_needfile
        rts

ax_st_newproj:
        move.l  #0xffff,%d1
        bsr     ax_clear
        clr.l   ax_nowrite
        clr.l   ax_needfile
        moveq   #1,%d0
        move.l  %d0,ax_dirty
        rts

ax_st_bankw_post:
ax_st_pstore_pre:
        bra     ax_write_if_dirty

ax_st_pstore_post:                     | the project store: auxbus.work -> auxbus.strd
        tst.l   ax_nowrite
        bne.s   1f
        lea     FMT_WORK,%a0
        lea     FMT_STRD,%a1
        bra     ax_copy
1:      rts

ax_st_preload_post:                    | the project reload: auxbus.strd -> auxbus.work
        lea     FMT_STRD,%a0
        lea     FMT_WORK,%a1
        bsr     ax_copy
        tst.l   %d0
        bmi.s   1f
        clr.l   ax_nowrite
        clr.l   ax_dirty
        move.l  #0xffff,%d1
        bra     ax_load
1:      rts

ax_st_answer:
        tst.l   %d0
        beq.s   9f
        cmpi.l  #2,%d0
        bne.s   1f
        moveq   #1,%d0
        move.l  %d0,ax_backup
1:      clr.l   ax_nowrite
        moveq   #1,%d0
        move.l  %d0,ax_dirty
9:      rts


        .data
        .balign 4
ax_dirty: .long 0
ax_needfile: .long 0
ax_nowrite: .long 0
ax_backup: .long 0
ax_mask: .long 0
ax_cnt_bad: .long 0
ax_cnt_ioerr: .long 0
ax_default:
        .rept 4
        AUX_PART
        .endr
ax_tab:
        .rept 64
        AUX_PART
        .endr
FMT_WORK: .asciz "%s/auxbus.work"
FMT_STRD: .asciz "%s/auxbus.strd"
FMT_BAK: .asciz "%s/auxbus.bak"
MODE_R: .asciz "r"
MODE_W: .asciz "w"
        .section .bss
        .balign 4
ax_stage: .space TAB_B
ax_ctx: .space 4120
ax_hdr: .space 16
ax_path: .space 260
ax_psrc: .space 260
