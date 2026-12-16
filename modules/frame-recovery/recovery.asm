; Core 0, P:$eb. r0 and r1 point to the current packed audio. The stock
; call at $ed joins its 512 halfwords into 256 words in place. The two
; banks alternate. When the ColdFire misses a frame, it does not refill the
; bank whose turn it is, so that bank still holds the words this join made
; two frames before, and joining them again plays a full-scale frame. Each
; bank's 512 words are summed after the CUE mix (fr_keep). If the bank
; still has that sum here, one join iteration goes to scratch at X:$37f82
; instead, so the bank's earlier samples play once more. A sum of 0 takes
; the stock join: a silent bank the ColdFire refilled sums to 0 as well, and
; skipping its join held a constant offset in MAIN.
; Sums: X:$37f3a for the bank at $2400, X:$37f3c for the bank at $4400.
; A, B and x0 are scratch before the join. Both branches after it reload
; r0, r1 and n0 before using them. r0 and r1 are linear here.
fr_check:
        clr     a
        do      #$200,>fr_sum
        move    x:(r0)+,x0
        add     x0,a
fr_sum:
        move    a1,x0
        move    x:>$204,b
        lsr     #$d,b
        and     #>$3,b
        asl     b
        add     #>$37f38,b
        move    b1,r1
        move    x:(r1),a
        cmp     x0,a
        bne     fr_stock
        tst     a
        beq     fr_stock
        move    x:>$204,r0
        move    #>$37f82,r1
        move    #>$1,n0
        rts
fr_stock:
        move    x:>$204,r0
        move    r0,r1
        move    #>$100,n0
        rts

; P:$35d. After CUE: the bank's sum, kept for its next use. Stock reloads
; r1, x0 and A at $35f, $361 and $366.
fr_keep:
        move    x:>$204,r0
        clr     a
        do      #$200,>fk_sum
        move    x:(r0)+,x0
        add     x0,a
fk_sum:
        move    a1,x0
        move    x:>$204,a
        lsr     #$d,a
        and     #>$3,a
        asl     a
        add     #>$37f38,a
        move    a1,r1
        move    x0,x:(r1)
        move    x:>$207,r0
        rts
