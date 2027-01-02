; The last six halfwords of the current level page carry a box tag and
; five payload words. Strip the DMA high byte before decoding.
; Tags 5a00/01 carry the engine knobs. Tags 5a02/03 carry four pairs
; of DEL/REV levels for T1-4 or T5-8, followed by flags (bit 0 DEL POST,
; bit 1 REV POST, bit 2 enable). The shared boot clear disables the tap.
; AUX FRAME reserves 36584..3659d between reverb state and parameters.
aux_controls:
        move    x:>$205,a
        add     #58,a
        move    a,r1
        move    #>$366a2,r2
        move    x:(r1)+,a
        and     #>$ffff,a
        move    a1,x0
        move    x0,a
        sub     #>$5a00,a
        beq     ax_read
        cmp     #1,a
        bne     ax_check
        move    #>$365a2,r2
ax_read:
        move    #2,n7
        bra     ax_unpack
ax_check:
        cmp     #2,a
        beq     ax_lower
        cmp     #3,a
        bne     ax_exit
        move    #>$3658c,r2
        bra     ax_levels
ax_lower:
        move    #>$36584,r2
ax_levels:
        move    #4,n7
        nop
ax_unpack:
        do      n7,>ax_pair
        move    x:(r1)+,a
        move    a1,x0
        asl     #$8,a,a
        and     #>$7f0000,a
        move    a1,x:(r2)+
        move    x0,a
        asl     #$10,a,a
        and     #>$7f0000,a
        move    a1,x:(r2)+
ax_pair:
        move    n7,a
        cmp     #4,a
        beq     ax_mode
        lua     (r2+6),r2
        do      #3,>ax_second
        move    x:(r1)+,a
        asl     #$8,a,a
        and     #>$7f7f00,a
        move    a1,x:(r2)+
ax_second:

        bra     ax_apply
ax_mode:
        move    x:(r1),a
        and     #>$7,a
        move    a1,x:>$36594
ax_apply:
; The tap select covers the SEND effect too. SEND runs before the fader on
; either core, so each block leaves it what to take off: Y:36092 + 3 x track,
; DEL then REV, holds 1/4 less the track's MAIN gain (the block's last
; sample) for POST and 0 for PRE. The boot clear reads as PRE.
        move    #>$176,r5
        move    #1,n5
        move    #>$36092,r2
        move    x:>$36594,x1
        do      #8,>ax_gains
        move    y:(r5),a
        move    (r5)+n5
        move    a,x0
        move    #>$200000,a
        sub     x0,a
        move    a,x0
        clr     b
        move    x1,a
        and     #>$1,a
        tne     x0,b
        move    b,y:(r2)+
        clr     b
        move    x1,a
        and     #>$2,a
        tne     x0,b
        move    b,y:(r2)+
        move    (r2)+
ax_gains:
        move    x:>$36594,a
        btst    #2,a
        bcc     ax_exit
        move    #>$36595,r1
        move    #>$200000,x0
        do      #8,>ax_unity
        move    x0,y:(r1)+
ax_unity:
        lua     (r1-8),r1
        nop
        move    r1,r5
        move    #0,n1
        move    #0,n5
        btst    #0,a
        bcc     ax_rev
        move    #$4a,r1
        move    #20,n1
ax_rev:
        btst    #1,a
        bcc     ax_base
        move    #$4a,r5
        move    #20,n5
ax_base:
        move    x:>$207,r7
        move    #$7e,n7
        nop
        move    x:(r7+n7),a
        move    #8,n7
        move    #>$36000,r2
        btst    #10,a
        bcc     ax_normal
        move    #7,n7
ax_normal:
        move    y:(r2),x0
        move    x0,a
        and     #>$70,a
        move    a,x0
        add     #>$36001,a
        move    a,r2
        add     #>$157,a
        move    a,r4
        move    x0,a
        asr     #4,a,a
        add     #>$360c7,a
        move    a,n0
        sub     #>$44,a
        move    a,n2
        move    x:>$204,r0
        move    #>$36584,r3
; Core A after mixdown. r0 addresses the joined track bank. r1/r5
; address DEL/REV gains, stepping by 20 for POST or zero for PRE (eight 1/4 words).
; r2/r4 address 16 mono bus samples. r3 addresses interleaved DEL/REV
; levels in X. n7 is 7 with master enabled and 8 otherwise.
        do      n7,>tap_tracks
        move    x:(r3)+,y1
        move    x:(r3)+,a
        move    a,x1
        move    r1,x:>$3659d
        lua     (r5+1),r7
        move    y1,a
        add     x1,a
        bne     tap_active
        lua     (r0+32),r0
        bra     tap_next
tap_active:
; Both gain tables mask the count to three bits, with slot 0 for eight.
; A legacy SEND and a mixer send can both contribute on the same track.
; Hold the eight-sender gain rather than wrapping nine back to one.
        move    #>$8,x0
        move    n0,a
        move    a,r5
        move    y1,a
        tst     a
        beq     tap_verb
        move    y:(r5),a
        add     #1,a
        cmp     x0,a
        tgt     x0,a
        move    a,y:(r5)
tap_verb:
        move    n2,b
        move    b,r5
        move    x1,a
        tst     a
        beq     tap_audio
        move    y:(r5),a
        add     #1,a
        cmp     x0,a
        tgt     x0,a
        move    a,y:(r5)
tap_audio:
        lua     (r7-1),r5
        do      #16,>tap_samples
        move    x:(r0)+,a
        move    x:(r0)+,x0
        add     x0,a
        asr     #1,a,a
        move    a,x0
        move    y:(r1),y0
        mpy     y0,x0,b
        move    y:(r5),a
        move    a,y0
        mpy     y0,x0,a
        move    b,x0
        move    a,y0
        mpy     x0,y1,a
        move    (r1)+n1
        move    (r5)+n5
        mpy     x1,y0,b
        asr     #1,a,a
        asr     #1,b,b
        move    y:(r2),x0
        add     x0,a
        move    y:(r4),y0
        add     y0,b
        move    a,x0
        move    x0,y:(r2)+
        move    b,y:(r4)+
tap_samples:
        lua     (r2-16),r2
        move    r4,a
        sub     #16,a
        move    a,r4
tap_next:
        move    x:>$3659d,r1
        move    r7,r5
        lua     (r1+1),r1
        nop
tap_tracks:
        nop
ax_exit:
        move    x:>$206,r0
        rts
