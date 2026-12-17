| STORE owns every native persistence boundary. No new native detours here.
.text
.macro SAVE
 lea -60(%sp),%sp
 movem.l %d0-%d7/%a0-%a6,(%sp)
.endm
.macro REST
 movem.l (%sp),%d0-%d7/%a0-%a6
 lea 60(%sp),%sp
 rts
.endm
.global lk_adopt_cur,lk_mark_dirty,LKBOOTED
lk_adopt_cur:
 SAVE
 moveq #0,%d0
 move.b 0x80000003,%d0
 move.l %d0,-(%sp)
 move.b 0x80000002,%d0
 move.l %d0,-(%sp)
 jsr lks_select
 addq.l #8,%sp
 REST
lk_mark_dirty:
 SAVE
 jsr lks_edit
 move.l 0x46c82456,%d0
 cmpi.l #0x40000000,%d0
 bcs 1f
 cmpi.l #0x41000000,%d0
 bcc 1f
 move.l %d0,%a0
 moveq #1,%d0
 adda.l #0x9b332,%a0
 move.l %d0,(%a0)
 move.l %d0,0x100f8598
1: REST
.global lks_st_loadall_post,lks_st_loadmask_post,lks_st_newproj
.global lks_st_bankw_post,lks_st_pstore_pre,lks_st_pstore_post
.global lks_st_preload_post,lks_st_partsaved,lks_st_partclear,lks_st_answer
lks_st_loadmask_post:
 cmpi.l #0x40084d66,%d2
 beq lks_st_loadall_post
 cmpi.l #0x400853de,%d2
 beq lks_st_loadall_post
 rts
lks_st_loadall_post:
 jsr lks_file_load
 tst.l %d0
 bne 1f
 moveq #14,%d0
 moveq #0,%d1
 jsr store_refuse
1:
 clr.l READY
 moveq #1,%d0
 move.l %d0,LKBOOTED
 rts
lks_st_newproj:
 jsr lks_file_new
 clr.l READY
 clr.l LKBOOTED
 rts
lks_st_bankw_post:
lks_st_pstore_pre:
 jmp lks_file_save
lks_st_pstore_post:
 clr.l -(%sp)
 jsr lks_file_snapshot
 addq.l #4,%sp
 rts
lks_st_preload_post:
 moveq #1,%d0
 move.l %d0,-(%sp)
 jsr lks_file_snapshot
 addq.l #4,%sp
 tst.l %d0
 beq 1f
 jmp lks_st_loadall_post
1: rts
lks_st_partsaved:
 move.l %d0,-(%sp)
 moveq #0,%d1
 move.b 0x80000002,%d1
 move.l %d1,-(%sp)
 jsr lks_part_save
 addq.l #8,%sp
 rts
lks_st_partclear:
 move.l %d0,-(%sp)
 moveq #0,%d1
 move.b 0x80000002,%d1
 move.l %d1,-(%sp)
 jsr lks_part_clear
 addq.l #8,%sp
 rts
lks_st_answer:
 move.l %d0,-(%sp)
 jsr lks_file_answer
 addq.l #4,%sp
 rts
.data
.balign 4
LKBOOTED: .long 0
