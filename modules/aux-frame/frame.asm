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
; B_BEGIN
; Core B's frame head, between its two handshakes with core A. Core A has
; finished its last frame and cannot flip the rotation again before it has
; read its inputs and mixed MAIN, so y:$36000 here is always the last
; frame's label and this frame's is one block on. Written into the delay's
; own slot, r7+$20, which every core B SEND copies.
aux_label:
        move    #>$36000,r1             ; r1 is free: stock loads it next
        nop
        move    y:(r1),y0
        move    y0,a
        add     #>$10,a
        and     #>$70,a
        move    a1,x:>$36620
        move    r6,x:>$207              ; the displaced instruction
        rts
; B_END
