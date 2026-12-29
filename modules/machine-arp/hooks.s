| MACHINE ARP's hand-written half: the frame hook, and STORE's register call in the C convention.

        .include "remix.inc"            | AR_CLIENT
        .globl  ar_ctx_ui, ar_file_path, ar_file_open, ar_file_read, ar_file_write, ar_file_close
        .globl  ar_file_crc, ar_file_refuse, ar_st_answer, ar_st_bankcopy, ar_st_partsaved, ar_st_partclear
        .globl  ar_st_partreload, ar_st_partcopy, ar_st_partsnap, ar_st_partpaste
        .globl  ar_ck, ar_any, ar_set, ar_sav, ar_clip, ar_undo, ar_stage, ar_path, ar_path2
        .globl  ar_hook, ar_context, ar_part_scale, ar_mask_c, ar_scale

| arp.h: ArClock (CK_), ArRun (R_).
        .set    CK_POS, 0
        .set    CK_STEPW, 4
        .set    CK_ANY, 6
        .set    CK_HEAD, 8
        .set    CK_DUE, 12
        .set    R_NEXT, 0
        .set    R_PREC, 4
        .set    R_VREC, 6
        .set    R_OFS, 8
        .set    R_HOLD, 10
        .set    R_SEMI, 12
        .set    R_MOVE, 14
        .set    TEMPO_NOW, 0x8000181c   | long, BPM * 24 (arp.c)
        .set    NIBBLE, 0x46104d0c
        .set    STEPW, 0x800065b2
        .set    CLOCK_K, 34632          | 2^16 * 2^19 / 992,250: tempo * CLOCK_K >> 16 = the clock's units a frame

| 0x4000d0ae, `adda.l #0x80000110,a0` (a0 = ping * 0x200 before it): the voice records are built, with the locks, the
| scenes and the LFOs, and the packer has not run.  What follows loads d0-d4 and a1-a3 before it reads them, and the
| two routines it calls first take nothing in them.  Every frame of a playing arp comes here with the caches cold: a
| frame with nothing to do stays in this one block and one cache line a track; ar_busy has the rest.
        .balign 16
ar_hook:
        adda.l  #0x80000110,%a0         | displaced: a0 = the voice records
        lea     ar_ck,%a1
        tst.b   CK_ANY(%a1)             | nothing on in the project
        beq     .Lah_out
        move.l  TEMPO_NOW,%d0
        mulu.w  #CLOCK_K,%d0
        clr.w   %d0
        swap    %d0
        add.l   (%a1),%d0
        move.l  %d0,(%a1)
        move.l  NIBBLE,%d1              | a START on any track
        or.l    NIBBLE+4,%d1
        andi.l  #0x10101010,%d1
        bne     .Lah_busy
        sub.l   CK_DUE(%a1),%d0         | a note due
        bpl     .Lah_busy
        move.w  STEPW,%d0               | a new step
        cmp.w   CK_STEPW(%a1),%d0
        bne     .Lah_busy
        movea.l CK_HEAD(%a1),%a2
        tst.l   %a2
        beq     .Lah_out
        move.l  %a0,%d0                 | the PLAYBACK records: 0x80000510 + ping * 0x180
        subi.l  #0x80000110,%d0
        move.l  %d0,%d1
        lsr.l   #2,%d1
        sub.l   %d1,%d0
        movea.l %d0,%a3
        adda.l  #0x80000510,%a3
.Lah_track:
        mvz.w   R_PREC(%a2),%d1
        mvs.w   R_VREC(%a2),%d2
        mvz.w   (%a3,%d1.l),%d0
        mvs.w   R_OFS(%a2),%d3
        add.l   %d3,%d0
        tst.l   %d2
        bmi     .Lah_scale
.Lah_word:
        cmpi.l  #0x7fff,%d0
        bhi     .Lah_clamp
.Lah_put:
        move.w  %d0,(%a3,%d1.l)
        move.w  R_HOLD(%a2),%d3
        beq     .Lah_next
        move.w  %d3,(%a0,%d2.l)
.Lah_next:
        movea.l (%a2),%a2
        tst.l   %a2
        bne     .Lah_track
.Lah_out:
        rts

.Lah_scale:                             | on the track's scale: the word moves with its semitone
        andi.l  #0x7fff,%d2
        move.l  %d0,%d3
        addi.l  #128,%d3
        asr.l   #8,%d3
        mvs.w   R_SEMI(%a2),%d4
        cmp.l   %d3,%d4
        bne     .Lah_place
.Lah_move:
        mvs.w   R_MOVE(%a2),%d3
        add.l   %d3,%d0
        bra     .Lah_word
.Lah_place:
        lea     -16(%sp),%sp
        movem.l %d0-%d2/%a0,(%sp)
        move.l  %d0,-(%sp)
        move.l  %a2,-(%sp)
        jsr     ar_place
        addq.l  #8,%sp
        movem.l (%sp),%d0-%d2/%a0
        lea     16(%sp),%sp
        bra     .Lah_move
.Lah_clamp:
        tst.l   %d0
        bmi     1f
        move.l  #0x7fff,%d0
        bra     .Lah_put
1:      moveq   #0,%d0
        bra     .Lah_put
.Lah_busy:
        move.l  %a0,-(%sp)
        move.l  %d1,-(%sp)
        jsr     ar_busy
        addq.l  #4,%sp
        movea.l (%sp)+,%a0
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

| ---- NOTE SETUP (page.c): SCALES' settings in the C convention, and the page's input layer
        .globl  ar_short, ar_detents, ar_scale_step, ar_scale_pick, ar_layer
ar_short:                               | (ID, out): its 4-character name and a NUL
        move.l  4(%sp),%d0
        jsr     sc_short
        movea.l 8(%sp),%a1
        move.b  (%a0)+,(%a1)+
        move.b  (%a0)+,(%a1)+
        move.b  (%a0)+,(%a1)+
        move.b  (%a0)+,(%a1)+
        clr.b   (%a1)
        rts
ar_detents:                             | (encoder, movement) -> the detents, as the SCALE row's on a MIDI track
        move.l  %d4,-(%sp)
        move.l  8(%sp),%d4
        move.l  12(%sp),%d0
        jsr     sc_detents
        move.l  (%sp)+,%d4
        rts
ar_scale_step:                          | (ID or 0, detents) -> the ID that far on in the chooser's order
        move.l  %d2,-(%sp)
        move.l  8(%sp),%d0
        jsr     sc_order_of
        move.l  12(%sp),%d1
        moveq   #0,%d2
        jsr     sc_order_step
        lea     sc_order,%a0
        mvz.b   (%a0,%d0.l),%d0
        move.l  (%sp)+,%d2
        rts
ar_scale_pick:                          | (ID shown, 0 the Part's): the chooser with FOLLOW PART, ar_scale_picked its answer
        move.l  4(%sp),%d0
        moveq   #2,%d1
        lea     .Lar_picked,%a0
        jmp     sc_pick_mode
.Lar_picked:
        move.l  %d0,-(%sp)
        jsr     ar_scale_picked
        addq.l  #4,%sp
        rts

| Key records as CHORDS FACTORY's ch_ns_layer: UP / DOWN with stock's repeat, the six pushes, the knobs.
        .balign 4
ar_layer:
        .long   0, ar_keys, ar_encs, 0, 0, -1, -1
ar_keys:
        .byte   0x33, 0                 | UP
        .long   ar_page_ud, 0, ar_page_ud, 0, 0
        .word   15, 4
        .byte   0x20, 0                 | DOWN
        .long   ar_page_ud, 0, ar_page_ud, 0, 0
        .word   15, 4
        .byte   0x32, 0                 | NO
        .long   ar_page_close, 0, 0, 0, 0
        .word   0, 0
        .irp    k, 0x38, 0x39, 0x3a, 0x3b, 0x3c, 0x3d
        .byte   \k, 0
        .long   ar_page_push, 0, 0, 0, 0
        .word   0, 0
        .endr
        .byte   0xff, 0
        .space  24
ar_encs:
        .irp    k, 0, 1, 2, 3, 4, 5
        .byte   \k, 0
        .long   ar_page_enc, 0, 0, 0, 0
        .endr
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0
        .balign 4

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
ar_ck:          .space  16              | ArClock
                .long   0x2545f491      | rnd
                .space  28
        .set    ar_any, ar_ck+CK_ANY
ar_set:         .space  4096
ar_sav:         .space  4096
ar_stage:       .space  8192
ar_ctx:         .space  4120
ar_clip:        .space  64
ar_undo:        .space  64
ar_path:        .space  260
ar_path2:       .space  260
