; DELAY PINGPONG owns no DSP audio memory. The stock DELAY runs on the
; ColdFire; the DSP side stays the stock passthrough. Preserve r1 in init.
init:
        rts
proc:
        ; Counted, empty sample loop for the generic insert cycle gate.
        do n7,>dpp_end
        nop
dpp_end:
        rts
