| Stock pauses playback when an external MIDI clock stops: each clock byte sets
| 0x46104cac to 7, and the system task takes one off for every 60 Hz tick
| message it handles. A busy unit handles the waiting ticks in one burst, so
| the count can run out within one clock interval.
|
| clk_tick: in place of the store at 0x40056cb6, d0 = the new count. The count
| reaches 0 only when CLEAR of real time has passed since it was last at 7.
| Until then it stays at 1, and the next tick looks again.
        .text
        .set    COUNT,  0x46104cac
        .set    DTCN3,  0xfc07c00c              | DMA timer 3's count, 132 MHz
        .set    CLEAR,  132000000/60*11/2       | 5.5 ticks: stock takes 6 from the first

        .globl  clk_tick
clk_tick:
        moveq   #6,%d1
        cmp.l   %d0,%d1
        beq.s   clk_first
        tst.l   %d0
        bne.s   clk_store
        move.l  DTCN3,%d1
        sub.l   clk_seen,%d1
        cmp.l   #CLEAR,%d1
        bcc.s   clk_store
        moveq   #1,%d0
        bra.s   clk_store
clk_first:
        move.l  DTCN3,%d1
        move.l  %d1,clk_seen
clk_store:
        move.l  %d0,COUNT                       | displaced; the caller branches on it
        rts

        .data
        .balign 4
clk_seen: .long  0
