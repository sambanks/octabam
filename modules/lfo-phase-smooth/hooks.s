| LFO PHASE SMOOTH: what page.c needs in assembly -- its page's input layer,
| STORE's calls in the C convention, the interrupt mask, and the buffers.
        .include "remix.inc"
        .text
        .globl  lp_layer, lp_parts, lp_fbuf, lp_path, lp_path2
        .globl  lp_file_path, lp_file_open, lp_file_read, lp_file_write, lp_file_close
        .globl  lp_file_crc, lp_file_refuse, lp_st_answer, lp_st_partclear
        .globl  lp_st_loadmask_pre, lp_st_tocs1, lp_st_fromcs1, lp_irq_off, lp_irq_on
        .globl  lp_st_partsaved, lp_st_partreloaded, lp_st_bankcopy, lp_ed_copy_pre
        .globl  lp_pl_step, lp_pl_value, lp_pl_shown, lp_locks
        .globl  lpm_page_shown, lpm_page_open, lpm_page_close, lpm_page_tick

| PAGES takes one prefix a key: the LFO key in MIDI mode is `lpm`, the same
| page (page.c opens it for the mode the unit is in; lp_page_tick is the tick).
        .set    lpm_page_shown, lp_page_shown
        .set    lpm_page_open, lp_page_open
        .set    lpm_page_close, lp_page_close
lpm_page_tick:
        rts

| The page's input layer, as the stock ones: {0, keys, encoders, 0, 0, -1,
| -1}. No key of its own; encoder records, 22 B: {index, 0, handler, 16 B}.
        .balign 4
lp_layer:
        .long   0, lp_keys, lp_encs, 0, 0, -1, -1
lp_keys:
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0
        .word   0, 0
lp_encs:
        .irp    k, 0, 1, 2, 3, 4, 5
        .byte   \k, 0
        .long   lp_page_enc, 0, 0, 0, 0
        .endr
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0

| ---- STORE's file calls in the C convention (modules/store/store.s: a0, a1,
| d0 in, d0 out, a2 = the context; each clobbers d0, d1, a0, a1), as CHORDS'.
lp_file_path:                           | (format, out)
        movea.l 4(%sp),%a0
        movea.l 8(%sp),%a1
        moveq   #0,%d0
        jmp     store_path
lp_file_open:                           | (path, mode) -> d0 < 0 failed
        move.l  %a2,-(%sp)
        movea.l 8(%sp),%a0
        movea.l 12(%sp),%a1
        lea     lp_ctx,%a2
        jsr     store_fopen
        movea.l (%sp)+,%a2
        rts
lp_file_read:                           | (buffer, length) -> 1 done
        move.l  %a2,-(%sp)
        movea.l 8(%sp),%a0
        move.l  12(%sp),%d0
        lea     lp_ctx,%a2
        jsr     store_fread
        movea.l (%sp)+,%a2
        rts
lp_file_write:
        move.l  %a2,-(%sp)
        movea.l 8(%sp),%a0
        move.l  12(%sp),%d0
        lea     lp_ctx,%a2
        jsr     store_fwrite
        movea.l (%sp)+,%a2
        rts
lp_file_close:
        move.l  %a2,-(%sp)
        lea     lp_ctx,%a2
        jsr     store_fclose
        movea.l (%sp)+,%a2
        rts
lp_file_crc:                            | (data, length) -> the CRC-32
        movea.l 4(%sp),%a0
        move.l  8(%sp),%d0
        moveq   #0,%d1
        jmp     store_crc32
lp_file_refuse:
        moveq   #LP_CLIENT,%d0
        moveq   #0,%d1
        jmp     store_refuse

| STORE's events that come with an argument, handed to page.c.
lp_st_answer:                           | IGNORE / OVERWRITE / BACKUP
        move.l  %d0,-(%sp)
        jsr     lp_answer
        addq.l  #4,%sp
        rts
lp_st_partclear:                        | the Part
        move.l  %d0,-(%sp)
        jsr     lp_part_clear
        addq.l  #4,%sp
        rts
lp_st_partsaved:                        | the Part stock saved
        move.l  %d0,-(%sp)
        jsr     lp_part_saved
        addq.l  #4,%sp
        rts
lp_st_partreloaded:                     | the Part stock reloaded
        move.l  %d0,-(%sp)
        jsr     lp_part_reloaded
        addq.l  #4,%sp
        rts
lp_st_bankcopy:                         | a bank's file stock copied: d0 to, d1 from
        move.l  %d1,-(%sp)
        move.l  %d0,-(%sp)
        jsr     lp_bank_copy
        addq.l  #8,%sp
        rts
lp_st_loadmask_pre:                     | the banks stock is about to load
        move.l  %d1,-(%sp)
        jsr     lp_loadmask
        addq.l  #4,%sp
        rts
lp_st_tocs1:                            | the bank stock copies into CS1
        move.l  %d0,-(%sp)
        jsr     lp_cs1
        addq.l  #4,%sp
        rts
lp_st_fromcs1:                          | the bank the power-up took from CS1
        move.l  %d0,-(%sp)
        jsr     lp_cs1_restore
        addq.l  #4,%sp
        rts

| EVENTS' edit.copy_pre, before one of stock's clipboard and undo copies:
| d0 the destination, d1 the source, d2 the length.
lp_ed_copy_pre:
        move.l  %d2,-(%sp)
        move.l  %d1,-(%sp)
        move.l  %d0,-(%sp)
        jsr     lp_copy
        lea     12(%sp),%sp
        rts

| PAGES' locks (pages/locks.c) when the remix has LFO PHASE SMOOTH LOCKS
| (LP_LOCKS from manifest.py); else the page takes no lock: the value played
| is the Part's and nothing is held.
lp_pl_step:                             | (page, track, bank, pattern, step, trig)
        .if     LP_LOCKS
        jmp     pg_lk_step
        .else
        rts
        .endif
lp_pl_value:                            | (page, track, slot, base) -> the value played
        .if     LP_LOCKS
        jmp     pg_lk_value
        .else
        move.l  16(%sp),%d0
        rts
        .endif
lp_pl_shown:                            | (page, track, slot) -> 0xffff nothing held
        .if     LP_LOCKS
        jmp     pg_lk_shown
        .else
        move.l  #0xffff,%d0
        rts
        .endif
lp_locks:
        .byte   LP_LOCKS
        .balign 2

| The interrupt mask around the instructions of lp_cs1 that decide: lp_irq_off
| raises it and returns the status register before, lp_irq_on(that) puts it back.
lp_irq_off:
        move.w  %sr,%d0
        move.w  #0x2700,%sr
        rts
lp_irq_on:
        move.l  4(%sp),%d0
        move.w  %d0,%sr
        rts

| The buffers, in the image (zero at boot, unlike .bss: TRAPS trap-dram-bss).
| lp_ctx: the stock file object and its 4 KB buffer (STORE's context).
        .balign 4
lp_ctx:         .space  4120
lp_path:        .space  260
lp_path2:       .space  260
lp_parts:       .space  12288           | page.c's FILE_B: 16 banks of 8 x 96 bytes
lp_fbuf:        .space  12288
