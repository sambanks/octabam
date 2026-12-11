| FLEX seek-bind A -- hooked on the bind tail's same-sample test (0x4000f8cc:
| tstb (55,sp) / beqs 0x4000f8ea, 6 bytes), reached only for a FLEX recorder
| buffer. d0 = the recorder's arm now (0x46c7fa84[slot-128]); d1 = the arm
| this voice saw at its last bind (its old +0x58). Same slot/type/generation
| AND a new arm -> the self-recording loop: take the SAME-SAMPLE continuation
| with result 1, skipping the position compare that turns its re-bind into a
| new note. Same sample, no new arm (a buffer recorded once, re-trigged) ->
| stock's own compare at 0x4000f8d2, so a voice that has stopped starts again
| (#1394; d0 and d1 untouched). Otherwise the stock "different" path.
| Entry: (sp) = return, bind's sp@55 = (59,sp).
        .text
        .globl  rlf_seekbind
rlf_seekbind:
seekA:  tstb    (59,%sp)
        beqs    diff
        cmpl    %d0,%d1
        beqs    stock
        moveq   #1,%d0
        addql   #4,%sp
        jmp     0x4000f8ec
stock:  addql   #4,%sp
        jmp     0x4000f8d2
diff:   addql   #4,%sp
        jmp     0x4000f8ea
