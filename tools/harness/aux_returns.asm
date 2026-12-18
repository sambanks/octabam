; dsp_host adapter. Call the actual linked hook after the engine calls.
; Stock runs it before the engines, so the captured lag here is one block.
        rts
mix:
        move    #>$ffffff,m0
        move    #>$ffffff,m1
        move    #>$ffffff,m2
        move    #>$ffffff,m3
        move    r0,x:>$9800
        move    x:>$203,a
        move    a,x:>$9801
        move    #>$9900,r1
        move    r1,x:>$203
        move    x:>$209,a
        move    a,x:>$9802
        move    #>$9708,a
        move    a,x:>$209
        clr     a
        do      #128,>zero
        move    a,x:(r1)+
zero:
        move    #>$HOOK,r4
        nop
        jsr     (r4)
        move    x:>$9801,a
        move    a,x:>$203
        move    x:>$9802,a
        move    a,x:>$209
        move    x:>$9800,r0
        move    #>$START,r1
        move    #$STRIDE,n1
        do      #16,>capture
        move    x:(r1)+,x0
        move    x0,x:(r0)+
        move    x:(r1)+n1,x0
        move    x0,x:(r0)+
capture:
        rts
