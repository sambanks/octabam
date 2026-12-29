| MACHINE ARP's hand-written half: the frame hook, and STORE's register call in the C convention.

        .globl  ar_hook, ar_context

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
