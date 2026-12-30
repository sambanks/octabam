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
        mvz.w   R_VREC(%a2),%d2
        mvz.w   (%a3,%d1.l),%d0
        mvs.w   R_OFS(%a2),%d3
        add.l   %d3,%d0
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

| 0x4004fc84, a CHROMATIC key pressed on an audio track (d2 the track, a2 the pitch it plays, raw; stock's `move.l
| d2,d0; lsl.l #5,d0; lea 0x46c7dfda,a0`): ar_key gives the pitch, or takes the key (< 0, the end of a latched arp).
        .globl  ar_key_hook
ar_key_hook:
        move.l  %a2,-(%sp)
        move.l  %d2,-(%sp)
        jsr     ar_key
        addq.l  #8,%sp
        tst.l   %d0
        bmi     1f
        movea.l %d0,%a2
        move.l  %d2,%d0
        lsl.l   #5,%d0
        lea     0x46c7dfda,%a0
        jmp     0x4004fc8e
1:      jmp     0x4004fd3e

| A Kit's record (kits.s kmsc_*): a0 = its block, d0 = bank, d1 = Part.  Keep d2-d7/a2-a6.
        .globl  nt_kit_put, nt_kit_get, nt_kit_eq, nt_kit_none, ar_track_init
        .macro  NT_KIT name, fn
\name:
        lsl.l   #2,%d0
        add.l   %d1,%d0
        move.l  %d0,-(%sp)
        move.l  %a0,-(%sp)
        jsr     \fn
        addq.l  #8,%sp
        rts
        .endm
        NT_KIT  nt_kit_put, ar_kit_put
        NT_KIT  nt_kit_get, ar_kit_get
        NT_KIT  nt_kit_eq, ar_kit_eq
nt_kit_none:
        lsl.l   #2,%d0
        add.l   %d1,%d0
        move.l  %d0,-(%sp)
        jsr     ar_kit_none
        addq.l  #4,%sp
        rts

| A machine chosen (WAVE CF, OCTA303, CX OSC): d0 = the audio track.  Keeps every register.
ar_track_init:
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        move.l  %d0,-(%sp)
        jsr     ar_track_new
        addq.l  #4,%sp
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        rts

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

| ---- AMP SETUP (page.c) -----------------------------------------------------
|
| 0x40059d78, its open, its layer pushed, before its draw: `movea.l 0x400bb9a0,%a0` (the draw's pointer).
        .globl  ar_amp_open_hook, ar_amp_close_hook, ar_amp_draw_hook, ar_ud_layer, ar_layer
ar_amp_open_hook:
        jsr     ar_amp_opened
        movea.l 0x400bb9a0,%a0
        jmp     0x40059d7e
| 0x40056880, its close (its window record's, and every other setup opener's): `tst.l 0x400bb97c`, the window.
ar_amp_close_hook:
        jsr     ar_amp_closed
        tst.l   0x400bb97c
        jmp     0x40056886
| 0x40036794, its draw: stock's whole draw, then the list over its picture.  Displaced: its frame, 44 bytes, and
| the save of d2-d7/a2-a6.
ar_amp_draw_hook:
        bsr.s   .Lam_stock
        jmp     ar_amp_draw
.Lam_stock:
        lea     -44(%sp),%sp
        movem.l %d2-%d7/%a2-%a6,(%sp)
        jmp     0x4003679c
| 0x4006d754, the stock list's close: `tst.l 0x460e5e30`, its window.  The kits menu's rows and keys (CHORDS FACTORY's
| adapter.c, ch_km_*) go first.
        .globl  ar_km_close_hook
ar_km_close_hook:
        jsr     ch_km_closed
        tst.l   0x460e5e30
        jmp     0x4006d75a
| UP / DOWN with stock's repeat, over AMP SETUP's own layer; and the ARP row's knobs and their pushes.
        .balign 4
ar_ud_layer:
        .long   0, AR_UD_KEYS, 0, 0, 0, -1, -1
AR_UD_KEYS:
        .irp    k, 0x33, 0x20
        .byte   \k, 0
        .long   ar_page_ud, 0, ar_page_ud, 0, 0
        .word   15, 4
        .endr
        .byte   0xff, 0
        .space  24
        .balign 4
ar_layer:
        .long   0, AR_KEYS, AR_ENCS, 0, 0, -1, -1
AR_KEYS:
        .irp    k, 0x38, 0x39, 0x3a, 0x3b, 0x3c, 0x3d
        .byte   \k, 0
        .long   ar_page_push, 0, 0, 0, 0
        .word   0, 0
        .endr
        .byte   0xff, 0
        .space  24
AR_ENCS:
        .irp    k, 0, 1, 2, 3, 4, 5
        .byte   \k, 0
        .long   ar_page_enc, 0, 0, 0, 0
        .endr
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0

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
ar_set:         .space  20736           | 64 x ArPart
ar_sav:         .space  20736
ar_stage:       .space  41472
ar_ctx:         .space  4120
ar_clip:        .space  324
ar_undo:        .space  324
ar_path:        .space  260
ar_path2:       .space  260
