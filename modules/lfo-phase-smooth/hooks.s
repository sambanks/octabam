| LFO PHASE SMOOTH -- page.c's calls into STORE (register ABI) and PAGES'
| key layer, the stock Part Reload's, copy's, undo snapshot's and paste's
| hooks, and the file's buffers.
        .text
        .include "remix.inc"
        .globl  lps_ctx_ui, lps_ctx_audio, lps_ctx_midi
        .globl  lps_file_path, lps_file_open, lps_file_read, lps_file_write, lps_file_close
        .globl  lps_file_crc, lps_file_refuse, lps_st_answer, lps_st_partsaved, lps_st_partclear
        .globl  lps_st_bankcopy
        .globl  lps_reload, lps_copy, lps_snap, lps_paste, lps_layer, lps_path, lps_path2, lps_stage

| int32_t lps_ctx_ui(void), lps_ctx_audio(track), lps_ctx_midi(track): the
| context (bank x 4 + Part) the pages edit, the audio and the MIDI engine
| play on the track; -1 none. STORE keeps every register but d0.
lps_ctx_ui:
        jmp     store_part_ui_context
lps_ctx_audio:
        move.l  4(%sp),%d0
        jmp     store_part_audio_context
lps_ctx_midi:
        move.l  4(%sp),%d0
        jmp     store_part_midi_context

lps_file_path:                          | (format, out)
        movea.l 4(%sp),%a0
        movea.l 8(%sp),%a1
        moveq   #0,%d0
        jmp     store_path
lps_file_open:                          | (path, mode) -> d0 < 0 failed
        move.l  %a2,-(%sp)
        movea.l 8(%sp),%a0
        movea.l 12(%sp),%a1
        lea     lps_ctx,%a2
        jsr     store_fopen
        movea.l (%sp)+,%a2
        rts
lps_file_read:                          | (buffer, length) -> 1 done
        move.l  %a2,-(%sp)
        movea.l 8(%sp),%a0
        move.l  12(%sp),%d0
        lea     lps_ctx,%a2
        jsr     store_fread
        movea.l (%sp)+,%a2
        rts
lps_file_write:
        move.l  %a2,-(%sp)
        movea.l 8(%sp),%a0
        move.l  12(%sp),%d0
        lea     lps_ctx,%a2
        jsr     store_fwrite
        movea.l (%sp)+,%a2
        rts
lps_file_close:
        move.l  %a2,-(%sp)
        lea     lps_ctx,%a2
        jsr     store_fclose
        movea.l (%sp)+,%a2
        rts
lps_file_crc:                           | (data, length) -> the CRC-32
        movea.l 4(%sp),%a0
        move.l  8(%sp),%d0
        moveq   #0,%d1
        jmp     store_crc32
lps_file_refuse:
        moveq   #LPS_CLIENT,%d0
        moveq   #0,%d1
        jmp     store_refuse
lps_st_answer:                          | d0 = IGNORE / OVERWRITE / BACKUP
        move.l  %d0,-(%sp)
        jsr     lps_answer
        addq.l  #4,%sp
        rts
lps_st_partsaved:                       | d0 = the Part (the end of Part Save and of Part Clear)
        move.l  %d0,-(%sp)
        jsr     lps_part_saved
        addq.l  #4,%sp
        rts
lps_st_bankcopy:                        | d0 = the destination's path, d1 the source's
        move.l  %d1,-(%sp)
        move.l  %d0,-(%sp)
        jsr     lps_bankcopy
        addq.l  #8,%sp
        rts
lps_st_partclear:                       | d0 = the Part (the start of Part Clear)
        move.l  %d0,-(%sp)
        jsr     lps_part_clear
        addq.l  #4,%sp
        rts

| 0x4004ab6a, the stock Part Reload (0x4004aab4) past its has-saved check and
| its copies of the saved Part, before the engines are told: d4 = the Part.
| Every register is kept; the displaced instruction runs after.
lps_reload:
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        move.l  %d4,-(%sp)
        jsr     lps_part_reload
        addq.l  #4,%sp
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        move.l  #0x9b332,%d0            | displaced
        jmp     0x4004ab70

| 0x4002932c, the stock Part Copy's entry (the Part into the clipboard):
| 4(sp) = the Part. d0 is the copy's scratch; every other register is kept.
lps_copy:
        lea     -12(%sp),%sp
        movem.l %d1/%a0-%a1,(%sp)
        move.l  16(%sp),-(%sp)
        jsr     lps_part_copy
        addq.l  #4,%sp
        movem.l (%sp),%d1/%a0-%a1
        lea     12(%sp),%sp
        pea     0x18b2                  | displaced
        move.l  8(%sp),%d0              | displaced
        jmp     0x40029334

| 0x400292a0, the stock Part undo snapshot's entry (the Part into the undo
| buffer, before a paste or a clear): 8(sp) = the Part. d0 and a0 are its
| scratch; every other register is kept.
lps_snap:
        lea     -8(%sp),%sp
        movem.l %d1/%a1,(%sp)
        move.l  16(%sp),-(%sp)
        jsr     lps_part_snap
        addq.l  #4,%sp
        movem.l (%sp),%d1/%a1
        lea     8(%sp),%sp
        move.l  8(%sp),%d0              | displaced
        lea     4(%sp),%a0              | displaced
        jmp     0x400292a8

| 0x40029a84, in the stock Part paste's store (0x40029a4c: the paste and the
| undo of a paste or a clear), after its copy into the Part: d4 = the Part'
| stored (the clipboard, or the undo buffer), d5 = the Part. Every register
| is kept but a0, which the displaced load sets. VARISPEED takes the store's
| entry.
lps_paste:
        lea     -12(%sp),%sp
        movem.l %d0-%d1/%a1,(%sp)
        move.l  %d5,-(%sp)
        move.l  %d4,-(%sp)
        jsr     lps_part_paste
        addq.l  #8,%sp
        movem.l (%sp),%d0-%d1/%a1
        lea     12(%sp),%sp
        movea.l 0x46c82456,%a0          | displaced
        jmp     0x40029a8a

| The window's key layer (PAGES' clients' form, CHORDS FACTORY's ch_layer):
| the six encoders turn PHS and SMT; their pushes do nothing. Every other key
| goes to the layers under it.
        .balign 4
lps_layer:
        .long   0, LPS_KEYS, LPS_ENCS, 0, 0, -1, -1
LPS_KEYS:
        .irp    k, 0x38, 0x39, 0x3a, 0x3b, 0x3c, 0x3d
        .byte   \k, 0
        .long   lps_page_push, 0, 0, 0, 0
        .word   0, 0
        .endr
        .byte   0xff, 0
        .space  24
LPS_ENCS:
        .irp    k, 0, 1, 2, 3, 4, 5
        .byte   \k, 0
        .long   lps_page_enc, 0, 0, 0, 0
        .endr
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0

| The file's buffers, in the image (zero at boot, unlike .bss: TRAPS
| trap-dram-bss). lps_ctx: the stock file object and its 4 KB buffer.
        .balign 4
lps_ctx:        .space  4120
lps_path:       .space  260
lps_path2:      .space  260
lps_stage:      .space  12288
