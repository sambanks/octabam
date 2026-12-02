| VOID: let stock cut the post-FX level of a muted track carrying VOID.
| MUTE MODES clears D5's mute bits to let ordinary FX tails ring. VOID can
| generate new noise while its input source is active, so restore its host bit.
| The current per-track DSP records identify the playing FX, unlike the UI's
| selected machine list. This is the same record layout mm_softmute uses.

        .include "remix.inc"                   | VOID_ID
        .equ    MUTE_STATE, 0x80000008
        .equ    SOLO_FLAG,  0x80000037
        .equ    RECORDS,    0x80000110

        .text
        .balign 2
        .globl  void_mute_back
void_mute_back:
        lea     -20(%sp),%sp
        movem.l %d0-%d3/%a0,(%sp)
        move.l  MUTE_STATE,%d3
        lsr.l   #8,%d3
        andi.l  #0xff,%d3
        lea     RECORDS,%a0
        moveq   #0,%d2
vm_loop:
        btst    %d2,%d3
        beq.s   vm_next
        move.b  (55,%a0),%d1
        cmpi.b  #VOID_ID,%d1
        beq.s   vm_cut
        move.b  (57,%a0),%d1
        cmpi.b  #VOID_ID,%d1
        bne.s   vm_next
vm_cut:
        move.l  %d2,%d0
        addq.l  #8,%d0
        bset    %d0,%d5
vm_next:
        lea     (64,%a0),%a0
        addq.l  #1,%d2
        cmpi.l  #8,%d2
        bcs.s   vm_loop
        movem.l (%sp),%d0-%d3/%a0
        lea     20(%sp),%sp
        tst.b   SOLO_FLAG               | displaced stock instruction, flags to stock
        jmp     0x40004dd2
