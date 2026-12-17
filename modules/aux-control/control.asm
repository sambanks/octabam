; The last six halfwords of the current level page carry a box tag and
; five pairs of knob bytes. Strip the DMA high byte before decoding.
aux_controls:
        move    x:>$205,a
        add     #>$3a,a
        move    a,r1
        move    #>$366a2,r2
        move    x:(r1)+,a
        and     #>$ffff,a
        move    a1,x0
        move    x0,a
        cmp     #>$5a00,a
        beq     ax_read
        cmp     #>$5a01,a
        bne     ax_done
        move    #>$365a2,r2
ax_read:
        do      #2,>ax_first
        move    x:(r1)+,a
        move    a1,x0
        asl     #$8,a,a
        and     #>$7f0000,a
        move    a1,x:(r2)+
        move    x0,a
        asl     #$10,a,a
        and     #>$7f0000,a
        move    a1,x:(r2)+
ax_first:
        move    #$6,n2
        nop
        move    (r2)+n2
        do      #3,>ax_second
        move    x:(r1)+,a
        asl     #$8,a,a
        and     #>$7f7f00,a
        move    a1,x:(r2)+
ax_second:
ax_done:
        move    x:>$206,r0
        rts
