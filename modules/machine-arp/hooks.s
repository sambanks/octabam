| MACHINE ARP's hand-written half: the frame hook, and STORE's register call in the C convention.

        .include "remix.inc"            | AR_CLIENT
        .globl  ar_ctx_ui, ar_file_path, ar_file_open, ar_file_read, ar_file_write, ar_file_close
        .globl  ar_file_crc, ar_file_refuse, ar_st_answer, ar_st_bankcopy, ar_st_partsaved, ar_st_partclear
        .globl  ar_st_partreload, ar_st_partcopy, ar_st_partsnap, ar_st_partpaste
        .globl  ar_set, ar_sav, ar_clip, ar_undo, ar_stage, ar_path, ar_path2
        .globl  ar_hook, ar_context, ar_part_scale, ar_mask_c, ar_scale

| 0x4000d0ae, `adda.l #0x80000110,a0` (a0 = ping * 0x200 before it): the voice records are built, with the locks, the
| scenes and the LFOs, and the packer has not run.  What follows loads every register it reads but a0 again; the
| frame interrupt saved them all.
ar_hook:
        tst.b   ar_any                  | no arp on in the project
        beq     1f
        move.l  %a0,-(%sp)
        jsr     ar_frame
        movea.l (%sp)+,%a0
1:
        adda.l  #0x80000110,%a0         | displaced
        rts

ar_context:                             | (track) -> bank * 4 + Part the audio engine plays, < 0 none
        move.l  4(%sp),%d0
        jmp     store_part_audio_context

ar_part_scale:                          | (bank * 4 + Part) -> its scale, ID << 4 | tonic, < 0 OFF
        move.l  4(%sp),%d1
        jmp     sc_part

ar_mask_c:                              | (scale ID) -> its pitch classes over the tonic, 0 no such ID
        move.l  4(%sp),%d0
        jmp     sc_mask

| What WAVE snaps a START to, in place of SCALE QUANTIZER's accessor: d2 = the track -> d0 = the pitch
| classes, bit 0 = C, 0 none.  Clobbers d0 and a0, as the accessor.
ar_scale:
        lea     -8(%sp),%sp
        movem.l %d1/%a1,(%sp)
        move.l  %d2,-(%sp)
        jsr     ar_track_mask
        addq.l  #4,%sp
        movem.l (%sp),%d1/%a1
        lea     8(%sp),%sp
        rts

| ---- STORE's calls in the C convention (modules/store/store.s: a0, a1, d0 in, d0 out, a2 = the file's context;
| each clobbers d0, d1, a0, a1).
ar_ctx_ui:
        jmp     store_part_ui_context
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

| STORE's events with arguments: d0 (d1) as store.s documents.
        .macro  AR_EV1 name, fn
\name:
        move.l  %d0,-(%sp)
        jsr     \fn
        addq.l  #4,%sp
        rts
        .endm
        .macro  AR_EV2 name, fn
\name:
        move.l  %d1,-(%sp)
        move.l  %d0,-(%sp)
        jsr     \fn
        addq.l  #8,%sp
        rts
        .endm
        AR_EV1  ar_st_answer, ar_answer
        AR_EV1  ar_st_partsaved, ar_part_saved
        AR_EV1  ar_st_partclear, ar_part_clear
        AR_EV1  ar_st_partreload, ar_part_reload
        AR_EV1  ar_st_partcopy, ar_part_copy
        AR_EV1  ar_st_partsnap, ar_part_snap
        AR_EV2  ar_st_bankcopy, ar_bankcopy
        AR_EV2  ar_st_partpaste, ar_part_paste

| In the image, zero at boot, unlike .bss (TRAPS trap-dram-bss). ar_ctx: the stock file object and its 4 KB buffer.
        .balign 16
ar_set:         .space  4096
ar_sav:         .space  4096
ar_stage:       .space  8192
ar_ctx:         .space  4120
ar_clip:        .space  64
ar_undo:        .space  64
ar_path:        .space  260
ar_path2:       .space  260
