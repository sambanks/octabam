| MACHINE ARP's hand-written half: the frame hook, and STORE's register call in the C convention.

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
