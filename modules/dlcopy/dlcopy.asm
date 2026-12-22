; ---------------------------------------------------------------------------
; DLCOPY -- the demand loader's copier, a frame hook on payload B
; (docs/contributing/DEMAND_LOADER.md).
;
; At the frame's end (P:$342, after the last track and before the jump back to the frame
; wait), a block the ColdFire has staged in this core's X is moved into the shared window,
; $40 code words a frame, and published after the last; or an effect's words are withdrawn.
; A whole block in one frame took core B 40 % of it: beside a full project the frame ran over
; and the core lost its frame exchange with core A (FAILURE_MODES.md). Not at the
; frame head: a copy there held this core between its two handshakes with core A, and
; on a unit the core stopped in the first track of that frame (FAILURE_MODES.md). The window is one memory for both cores, so a copy made here is
; resident for the tracks of core A as well.
;
; Staging (X, written by the ColdFire's host transfer, 16 bits a word: the byte above them is whatever
; the port last held, so every word is read through a 16-bit mask):
;   x:$2900  doorbell, written last: $a55a when the block is complete
;   x:$2901  the effect's index k, 0..4 (the copier writes the entry's address over it once read)
;   x:$2902  destination, as an offset into the window (the host carries 16 bits)
;   x:$2903  the number of code words N; 0 withdraws the effect
;   x:$2904  the real init, as an offset   x:$2905  the real proc, as an offset
;   x:$2906.. 2 N + 2 words: each 24-bit code word as its high 16 bits, then its low 8; the last
;   pair is the sum of the N code words, modulo 2^24, in the same form
; While a block is copied the doorbell reads $a55b, $2902 holds the next destination, $2903 the
; words left, x:$3fe8 the next staged halfword and x:$3fe9 the running sum. DLPUMP leaves the
; staging alone for 60 frames after each doorbell; the longest block (1,712 words) takes 27.
; The doorbell is cleared when the block is consumed. A block whose sum does not match is
; not published (BOUND stays clear); the ColdFire sends every load three times. A repeat
; of the block the entry already holds (BOUND set, the same first word) is consumed
; without a copy: only a send that was refused is copied again, and a repeat that
; arrives damaged cannot unbind code that is already resident.
;
; The effect's entry in the window, x:$33da3 + 8 k (five words used):
;   +0 BOUND  $b0a5ed while the code is resident   +1 the real init   +2 the real proc
;   +3 the first window word the code occupies     +4 the word after its last
;   +5 blocks received   +6 blocks refused for their sum   +7 blocks published (counters, read by DLPROBE
;   and verify_dlload, which counts DLPUMP's three sends a load by them: a repeat consumed without a copy
;   counts as received and published, since the entry holds that block's code, bound)
; BOUND is cleared before any other word of the entry or the code changes and set
; last, so a stub on either core sees the code whole or not at all.
;
; Registers: a, x0, x1, r0, r1 only. The stock code after the hook
; site writes each before it reads it: x0 at P:$344, r1 at P:$4b, a at P:$59, r0 at P:$7a; r6 (set by
; the instruction before the site) is not touched and r7 takes the displaced instruction's value.
; r0 and r1 are linear here, as the stock code at P:$4b and P:$7a needs them.
; ---------------------------------------------------------------------------

dlc_start:
        move    x:>$2900,a
        and     #>$ffff,a                ; the host write delivers 16 bits; the byte above them is whatever it was (0x40 measured)
        cmp     #>$a55b,a
        beq     dlc_slice                ; a copy in progress: its next slice
        cmp     #>$a55a,a
        bne     dlc_exit
        move    #>$2901,r0               ; the header words, cleaned the same way
        do      #5,>dlc_hn
        move    x:(r0),a
        and     #>$ffff,a
        move    a1,x:(r0)+
dlc_hn:
        move    x:>$2901,a
        asl     #$3,a,a
        move    #>$33da3,x0
        add     x0,a
        move    a1,r1                    ; the entry
        move    a1,x:>$2901              ; kept for the slices
        move    x:>$2903,x0              ; N
        move    x0,a
        tst     a
        beq     dlc_off
        move    x:(r1+5),a               ; received: every block that arrives whole, a repeat too
        add     #>$1,a
        move    a1,x:(r1+5)
        move    x:(r1),a                 ; already bound at this destination: a repeat send
        cmp     #>$b0a5ed,a
        bne     dlc_new
        move    x:>$2902,a
        add     #>$30000,a
        move    x:(r1+3),x1
        cmp     x1,a
        beq     dlc_pub                  ; consumed without a copy: the code there is the block's, bound
dlc_new:
        clr     a
        move    a,x:(r1)                 ; unbound while its words change
        move    a,x:>$3fe9               ; the running sum
        lua     (r1+3),r1
        move    x:>$2902,a
        move    #>$30000,x1
        add     x1,a
        move    a1,x:(r1)+               ; the span
        move    a1,x:>$2902              ; the destination, a full address from here on
        add     x0,a
        move    a1,x:(r1)
        move    #>$2906,r0
        move    r0,x:>$3fe8              ; the next staged halfword
        move    #>$a55b,x0
        move    x0,x:>$2900              ; in progress; the first slice is this frame's
dlc_slice:
        move    x:>$3fe8,r0
        move    x:>$2902,r1
        move    x:>$2903,a               ; the words left
        move    #>$40,x0
        cmp     x0,a
        tgt     x0,a
        move    a1,x0                    ; this slice's: the smaller of the two
        move    x:>$2903,a
        sub     x0,a
        move    a1,x:>$2903
        do      x0,>dlc_cpy
        move    x:(r0)+,a                ; the high 16 bits: the shift moves the byte above them into a2
        asl     #$8,a,a
        move    a1,x1
        move    x:(r0)+,a
        and     #>$ff,a
        add     x1,a
        move    a1,x0
        move    x:>$3fe9,x1
        add     x1,a
        move    a1,x:>$3fe9
        move    x0,p:(r1)+
dlc_cpy:
        move    r0,x:>$3fe8
        move    r1,x:>$2902
        move    x:>$2903,a
        tst     a
        bne     dlc_exit                 ; the rest from the next frame on
        move    x:>$2901,r1              ; the entry
        move    x:(r0)+,a                ; the staged sum
        asl     #$8,a,a
        move    a1,x1
        move    x:(r0)+,a
        and     #>$ff,a
        add     x1,a
        move    x:>$3fe9,x0
        sub     x0,a
        move    a1,a
        tst     a
        bne     dlc_refused              ; not published
        move    #>$30000,x1
        move    x:>$2904,a
        add     x1,a
        move    a1,x:(r1+1)              ; the real init
        move    x:>$2905,a
        add     x1,a
        move    a1,x:(r1+2)              ; the real proc
        move    #>$b0a5ed,x0
        move    x0,x:(r1)                ; BOUND, after the code and both entries
        bra     dlc_pub
dlc_refused:
        move    (r1)-                    ; the counter before published: refused
dlc_pub:
        move    x:(r1+7),a               ; published: the entry holds the block's code, bound
        add     #>$1,a
        move    a1,x:(r1+7)
        bra     dlc_done
dlc_off:
        move    a,x:(r1)                 ; withdrawn: unbound, and the span is empty too
        lua     (r1+3),r1
        move    a,x:(r1)+
        move    a,x:(r1)
dlc_done:
        clr     a
        move    a,x:>$2900               ; consumed
dlc_exit:
        move    #>$426,r7                ; the displaced stock instruction
        rts
