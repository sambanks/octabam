| Stock pauses playback when an external MIDI clock stops: the MIDI task sets
| 0x46104cac to 7 for each clock byte, and the system task takes one off for
| every 60 Hz tick message it handles. On a busy unit both tasks wait for
| hundreds of ms and then catch up in a burst, so the count can run out while
| the clock is still arriving.
|
| clk_tick: in place of the store at 0x40056cb6, d0 = the new count. The count
| reaches 0 only when no clock byte has arrived for LOST. Both inputs stamp
| each one in their interrupt (DIN 0x4001070a, USB usbmidi.s). Until then the
| count stays at 1, and the next tick looks again.
        .text
        .set    COUNT,  0x46104cac
        .set    CLK_T,  0x46c8345a              | DTCN0 at the last clock byte
        .set    DTCN0,  0xfc07000c              | DMA timer 0's count, 11.2896 MHz
        .set    LOST,   11289600/60*11/2        | 5.5 ticks: stock's count takes 6 or more

        .globl  clk_tick
clk_tick:
        tst.l   %d0
        bne.s   clk_store
        move.l  DTCN0,%d1
        sub.l   CLK_T,%d1
        cmp.l   #LOST,%d1
        bcc.s   clk_store
        moveq   #1,%d0
clk_store:
        move.l  %d0,COUNT                       | displaced; the caller branches on it
        rts
