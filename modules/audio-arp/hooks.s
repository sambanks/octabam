| AUDIO ARP's hand-written half: the frame interrupt's tail, and MACHINE NOTES' C entries under the arp's names.

        .include "remix.inc"            | HK_FRAME_TAIL (HOOKS' frame_tail bridge)
        .globl  ar_tail, ar_mn_kind, ar_mn_on, ar_mn_off

| 0x4000d9a6, the frame interrupt's epilogue, jmp'd to on every exit path: the arp's frame (ar_frame), then the
| epilogue.  d0-a6 are saved at (sp) by the prologue and restored by the epilogue, so ar_frame may use them all.
| Bridged (HOOKS' frame_tail, HK_FRAME_TAIL) it is called and returns; HOOKS replays the epilogue once.
ar_tail:
        jsr     ar_frame
        .if     HK_FRAME_TAIL
        rts
        .else
        movem.l (%sp),%d0-%d7/%a0-%a6   | displaced
        lea     252(%sp),%sp            | displaced
        rte                             | displaced
        .endif

ar_mn_kind:
        jmp     mn_kind_c
ar_mn_on:
        jmp     mn_on_c
ar_mn_off:
        jmp     mn_off_c

| The page's key layer (stock's layer record, as CHORDS FACTORY's): no keys of its own, encoders A..E to
| ar_page_enc(index, delta).
        .globl  ar_layer
        .balign 4
ar_layer:
        .long   0, ar_keys, ar_encs, 0, 0, -1, -1
ar_keys:
        .byte   0xff, 0
        .space  24
ar_encs:
        .irp    k, 0, 1, 2, 3, 4
        .byte   \k, 0
        .long   ar_page_enc, 0, 0, 0, 0
        .endr
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0

| ---- STORE's file calls in the C convention (modules/store/store.s: a0, a1, d0 in, d0 out, a2 = the context;
| each clobbers d0, d1, a0, a1), as CHORDS FACTORY's.
        .globl  ar_file_path, ar_file_open, ar_file_read, ar_file_write, ar_file_close, ar_file_crc
        .globl  ar_file_refuse, ar_st_answer, ar_path, ar_path2
ar_file_path:                           | (format, out)
        movea.l 4(%sp),%a0
        movea.l 8(%sp),%a1
        moveq   #0,%d0
        jmp     store_path
ar_file_open:                           | (path, mode) -> d0 < 0 failed
        move.l  %a2,-(%sp)
        movea.l 8(%sp),%a0
        movea.l 12(%sp),%a1
        lea     ar_ctx,%a2
        jsr     store_fopen
        movea.l (%sp)+,%a2
        rts
ar_file_read:                           | (buffer, length) -> 1 done
        move.l  %a2,-(%sp)
        movea.l 8(%sp),%a0
        move.l  12(%sp),%d0
        lea     ar_ctx,%a2
        jsr     store_fread
        movea.l (%sp)+,%a2
        rts
ar_file_write:
        move.l  %a2,-(%sp)
        movea.l 8(%sp),%a0
        move.l  12(%sp),%d0
        lea     ar_ctx,%a2
        jsr     store_fwrite
        movea.l (%sp)+,%a2
        rts
ar_file_close:
        move.l  %a2,-(%sp)
        lea     ar_ctx,%a2
        jsr     store_fclose
        movea.l (%sp)+,%a2
        rts
ar_file_crc:                            | (data, length) -> the CRC-32
        movea.l 4(%sp),%a0
        move.l  8(%sp),%d0
        moveq   #0,%d1
        jmp     store_crc32
ar_file_refuse:
        moveq   #AR_CLIENT,%d0
        moveq   #0,%d1
        jmp     store_refuse
ar_st_answer:                           | d0 = IGNORE / OVERWRITE / BACKUP
        move.l  %d0,-(%sp)
        jsr     ar_answer
        addq.l  #4,%sp
        rts

| The file's context and paths, in the image (zero at boot, unlike .bss: TRAPS trap-dram-bss). STORE_CTX: the
| stock file object and its 4 KB buffer.
        .balign 4
ar_ctx:         .space  4120
ar_path:        .space  260
ar_path2:       .space  260
