; DIAGNOSTIC H8 (not for merge). Core 0, P:$eb. r0 and r1 point to the
; current packed audio. The stock call at $ed joins 512 halfwords into 256
; words there, in place. Banks alternate, so a bank the ColdFire did not
; refill since its last use still holds that use's joined words; joining
; them again is a full-scale burst. Keep, per bank, the sum of its 512 words
; after the CUE mix (fr_keep); if the bank still sums to that here, run one
; join iteration into scratch X:$37f82 instead, so the old joined words play.
; Cells: X:$37f3a (bank $2400), X:$37f3c (bank $4400); X:$37f3e counts the
; skipped joins, X:$37f3f those with a nonzero sum (LOAD METER bytes 14, 15).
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
        lsl     #$1,b
        add     #>$37f38,b
        move    b1,r1
        move    x:(r1),a
        cmp     x0,a
        bne     fr_stock
        move    x:>$37f3e,a
        add     #>$1,a
        move    a1,x:>$37f3e
        move    x0,a
        tst     a
        beq     fr_zero
        move    x:>$37f3f,a
        add     #>$1,a
        move    a1,x:>$37f3f
fr_zero:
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
        lsl     #$1,a
        add     #>$37f38,a
        move    a1,r1
        move    x0,x:(r1)
        move    x:>$207,r0
        rts
