; Both entries replay the linear m0 restore. MAIN is ring lanes 2/3 of
; eight. Master input is packed stereo ending at r3, before stock's x4.
aux_main:
        move    #>$ffffff,m0
        move    x:>$203,a
        add     #>$2,a
        move    a,r0
        move    #$7,n0
        bra     aux_read
aux_master:
        move    #>$ffffff,m0
        move    x:>$209,a
        add     #>$1f8,a
        move    a,r0
        move    #$1,n0
aux_read:
; Mix precedes this frame's FX calls. Read one block behind the last
; rotation, leaving a block between the reader and the next writer.
        move    #>$36000,r1
        nop
        move    y:(r1),y0
        move    y0,a
        add     #>$70,a                 ; AUX_LAG
        and     #>$70,a
        asl     a
        add     #>$36200,a
        move    a,r1
        add     #>$100,a
        move    a,r2
        clr     b
        move    n0,a
        cmp     #>$1,a
        beq     aux_pre
        do      #16,>aux_end
        move    y:(r1),y0
        move    y0,a
        move    y:(r2),x0
        add     x0,a
        move    b,x0
        move    x0,y:(r1)+
        move    b,y:(r2)+
        move    x:(r0),x0
        add     x0,a
        move    a,x:(r0)+
        move    y:(r1),y0
        move    y0,a
        move    y:(r2),x0
        add     x0,a
        move    b,x0
        move    x0,y:(r1)+
        move    b,y:(r2)+
        move    x:(r0),x0
        add     x0,a
        move    a,x:(r0)+n0
aux_end:
        rts
aux_pre:
        do      #32,>aux_done
        move    y:(r1),y0
        move    y0,a
        move    y:(r2),x0
        add     x0,a
        asr     #$2,a,a
        move    b,x0
        move    x0,y:(r1)+
        move    b,y:(r2)+
        move    x:(r0),x0
        add     x0,a
        move    a,x:(r0)+
aux_done:
        rts
