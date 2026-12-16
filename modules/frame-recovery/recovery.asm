; Core 0, P:$eb. r0 and r1 point to the current packed audio. The stock
; call at $ed joins 512 halfwords into 256 words there. A missed bank
; can present those 256 results to the join again. Require the same bank
; after a late mix and an exact match of all 512 words, including the packed tail.
; A, B and x0 are scratch before the join. Both branches after it reload
; r0, r1 and n0 before using them. r0 and r1 are linear here.
fr_check:
        move    x:>$37f80,a
        move    x:>$204,x0
        cmp     x0,a
        bne     fr_stock
; DIAGNOSTIC H7: count same-bank frames (X:$37f3e) and the words that differ / 2 (X:$37f3f)
        move    x:>$37f3e,a
        add     #>$1,a
        move    a1,x:>$37f3e
        move    #>$3be00,r1
        move    x1,x:>$37f3f
        move    #>$1,x1
        clr     b
        do      #$200,>fr_diff
        move    x:(r0)+,a
        move    x:(r1)+,x0
        sub     x0,a
        tne     x1,a
        add     a,b
fr_diff:
        move    x:>$37f3f,x1
        asr     b
        move    b1,x:>$37f3f
        move    x:>$204,r0
        move    r0,r1
        tst     b
        bne     fr_stock
; Keep the stock call and its register setup. One iteration sends its
; result to scratch. The join also reads and restores the preceding word.
        move    #>$37f82,r1
        move    #>$1,n0
        rts
fr_stock:
        move    #>$100,n0
        rts

; P:$35d. After CUE, save only if output DMA has already reached this
; half. A normal frame invalidates the snapshot. Core 1's boot clear
; initializes the saved bank, so uninitialized snapshot words are ignored.
; Stock reloads r1, x0 and A at $35f, $361 and $366.
fr_keep:
        clr     a
        move    a,x:>$37f80
; DIAGNOSTIC H6: snapshot every frame (no output-DMA test)
        move    x:>$204,r0
        move    #>$3be00,r1
        do      #$200,>fr_saved
        move    x:(r0)+,x0
        move    x0,x:(r1)+
fr_saved:
        move    x:>$204,x0
        move    x0,x:>$37f80
fr_exit:
        move    x:>$207,r0
        rts
