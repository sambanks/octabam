; The frame loop has packed the last track and swapped records.
; Replay the stock r6 load before the five-word copy.
; Each state block starts zeroed by core A's shared-window boot clear.
aux_frame:
        move    x:>$365ff,a
        tst     a
        bne     aux_run
        move    #>$36500,r7
        move    #>$365a0,r6
; AUX_PRESET
        move    #>$fab101,r2
        nop
        jsr     (r2)
        move    #>$1,a
        move    a,x:>$365ff
aux_run:
; Every record carries the global tempo in word 31. Take it from the
; current record pointer before installing the independent FX controls.
        move    x:>$419,r6
        nop
        move    x:(r6+$1f),a
        move    a,x:>$365b3
        move    #>$36500,r7
        move    #>$365a0,r6
        move    #>$365c0,r0
        move    #>$fab102,r2
        move    #$10,n7
        clr     a
        jsr     (r2)
        move    #>$421,r6
        rts
