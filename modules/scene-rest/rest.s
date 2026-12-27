| SCENE REST: the crossfader's morph leaves out the parameters no scene locks.
|
| Every frame the frame builder mixes each track's 30 parameters between scene A and scene B
| (0x4000cc6c..0x4000cf3e): value = A * wA + B * wB, where an unlocked side (a scene byte with bit 7 set)
| or a muted scene stands for the track's own value. The weights are Q15 and add up to -1.0 (the product is
| subtracted), so a parameter neither scene locks gets its own value back. Those are left alone here, and
| a track with nothing to mix costs one pass over its scene bytes.
|
| Stock has three copies of the loop, each with its own mix of the level pairs after it:
|   sr_morph  0x4000ce42  jmp, no scene muted   -> 0x4000cefc
|   sr_bonly  0x4000cc96  jmp, scene A muted    -> 0x4000cd22
|   sr_aonly  0x4000cd7a  jmp, scene B muted    -> 0x4000cdfe
| In: sp+60 the playback record (6 longs a track, stride 48), sp+136 the DSP record (9 longs a track,
| stride 64), both halfword pairs; MACSR 0x60. Out: the level mix, which loads every register it uses but
| d7 (0x80000c80, put back).
|
| Until the first crossfader message the weights are 0. Stock then leaves an unlocked parameter alone with
| both scenes on (it multiplies by a literal -1.0) and zeroes it with one muted; so does this.
|
| A long of scene bytes holds two parameters: A1 B1 A2 B2.
        .text
        .globl  sr_morph, sr_aonly, sr_bonly, sr_part
        .set    WEIGHTS,0x80003c60      | a long per track: the high word A's weight, the low word B's
        .set    SCENES, 0x80000ed4      | 32 (A, B) byte pairs per track, 30 used

sr_bonly:
        move.l  #0x80008000,%d7
        bra.s   sr_go
sr_aonly:
        move.l  #0x00800080,%d7
        bra.s   sr_go
sr_morph:
        moveq   #0,%d7                  | d7 = the muted scene's bytes, set as unlocked
sr_go:  movea.l 60(%sp),%a4
        movea.l 136(%sp),%a3
        lea     SCENES,%a2
        lea     WEIGHTS,%a0
        move.l  #0x80808080,%d3         | d3 = the bytes' top bits: set = no lock
sr_track:
        move.l  (%a0),%d0               | d0 = the weights
        bne.s   1f
        tst.l   %d7
        bne.w   sr_zero
1:      move.l  (%a2)+,%d1
        .rept   5
        and.l   (%a2)+,%d1
        .endr
        or.l    %d7,%d1
        and.l   %d3,%d1
        cmp.l   %d3,%d1
        bne.s   sr_play
sr_dsp: move.l  (%a2)+,%d1
        .rept   8
        and.l   (%a2)+,%d1
        .endr
        or.l    %d7,%d1
        and.l   %d3,%d1
        cmp.l   %d3,%d1
        bne.s   sr_fx
sr_next:
        addq.l  #4,%a2                  | the two spare pairs
        addq.l  #4,%a0
        lea     48(%a4),%a4
        lea     64(%a3),%a3
        cmpa.l  #WEIGHTS+32,%a0
        bne.s   sr_track
        move.l  %d7,%d0
        move.l  #0x80000c80,%d7
        tst.l   %d0
        beq.s   8f
        bmi.s   9f
        jmp     0x4000cdfe
8:      jmp     0x4000cefc
9:      jmp     0x4000cd22

| A record with a lock, two parameters a pass: a1 = the values, a5 = the end of its scene bytes, a6 the way back.
sr_play:
        movea.l %a2,%a5
        lea     -24(%a2),%a2
        movea.l %a4,%a1
        lea     sr_dsp,%a6
        bra.s   1f
sr_fx:  movea.l %a2,%a5
        lea     -36(%a2),%a2
        movea.l %a3,%a1
        lea     sr_next,%a6
1:      move.l  (%a0),%d0
        moveq   #-1,%d6                 | two parameters as stock clears them: no lock at all
        tst.l   %d7
        bne.w   sr_muted

| Both scenes on.
sr_pair:
        move.l  (%a2)+,%d1
        cmp.l   %d6,%d1
        beq.s   sr_none
        move.l  %d1,%d2
        and.l   %d3,%d2                 | d2 = which of the four bytes are no lock
        bne.s   sr_mix
        move.l  %d1,%d2                 | all four locked
        lsl.l   #8,%d1
        and.l   #0xff00ff00,%d2         | A's values, each the high byte of a word
        and.l   #0xff00ff00,%d1         | B's
        msac.w  %d2u,%d0u,%acc0
        msac.w  %d1u,%d0l,%acc0
        msac.w  %d2l,%d0u,%acc1
        msac.w  %d1l,%d0l,%acc1
        movclr.l %acc0,%d2
        move.w  %d2,(%a1)+
        movclr.l %acc1,%d2
        move.w  %d2,(%a1)+
        cmpa.l  %a5,%a2
        bne.s   sr_pair
        jmp     (%a6)
sr_none:
        addq.l  #4,%a1
        cmpa.l  %a5,%a2
        bne.s   sr_pair
        jmp     (%a6)

| One parameter of a pair, on to \next: \off its scene bytes' offset from a2. d1 = A's byte as the high byte
| of a word, d2 B's, d4 the track's value.
        .macro  PUT next
        movclr.l %acc0,%d2
        move.w  %d2,(%a1)+
        \next
        .endm
        .macro  MIX off,next
        move.w  \off(%a2),%d1
        bmi.s   2f
        move.b  %d1,%d2
        bmi.s   1f
        clr.b   %d1                     | locked in both
        lsl.l   #8,%d2
        msac.w  %d1l,%d0u,%acc0
        msac.w  %d2l,%d0l,%acc0
        PUT     \next
1:      clr.b   %d1                     | in A
        msac.w  %d1l,%d0u,(%a1),%d4,%acc0
        msac.w  %d4u,%d0l,%acc0
        PUT     \next
2:      move.b  %d1,%d2
        bmi.s   4f
        lsl.l   #8,%d2                  | in B
        msac.w  %d2l,%d0l,(%a1),%d4,%acc0
        msac.w  %d4u,%d0u,%acc0
        PUT     \next
4:      addq.l  #2,%a1
        .endm
        .macro  SECOND
        bra.s   sr_mix2
        .endm
        .macro  LOOP
        cmpa.l  %a5,%a2
        bne.w   sr_pair
        jmp     (%a6)
        .endm

sr_mix: cmp.l   %d3,%d2
        beq.s   sr_none
        MIX     -4,SECOND
sr_mix2:
        MIX     -2,LOOP
        LOOP

| One scene muted. d5 = the shift that takes the other's bytes to the high ones.
sr_muted:
        moveq   #8,%d5
        tst.l   %d7
        bmi.s   sr_one
        moveq   #0,%d5                  | B muted
        swap    %d0                     | d0's low word = the lock's weight, its high word the track's own
sr_one: move.l  (%a2)+,%d1
        cmp.l   %d6,%d1
        beq.s   4f
        lsl.l   %d5,%d1
        move.l  %d1,%d2
        and.l   #0x80008000,%d2
        bne.s   1f
        and.l   #0xff00ff00,%d1         | both locked
        msac.w  %d1u,%d0l,(%a1),%d4,%acc0
        msac.w  %d4u,%d0u,%acc0
        msac.w  %d1l,%d0l,%acc1
        msac.w  %d4l,%d0u,%acc1
        movclr.l %acc0,%d2
        move.w  %d2,(%a1)+
        movclr.l %acc1,%d2
        move.w  %d2,(%a1)+
        cmpa.l  %a5,%a2
        bne.s   sr_one
        jmp     (%a6)
1:      cmpi.l  #0x80008000,%d2
        beq.s   4f
        and.l   #0xff00ff00,%d1         | one of them
        move.l  (%a1),%d4
        tst.l   %d1
        bmi.s   2f
        msac.w  %d1u,%d0l,%acc0
        msac.w  %d4u,%d0u,%acc0
        movclr.l %acc0,%d2
        move.w  %d2,(%a1)
        bra.s   4f
2:      msac.w  %d1l,%d0l,%acc0
        msac.w  %d4l,%d0u,%acc0
        movclr.l %acc0,%d2
        move.w  %d2,2(%a1)
4:      addq.l  #4,%a1
        cmpa.l  %a5,%a2
        bne.s   sr_one
        jmp     (%a6)

| No crossfader message yet and a scene muted: stock multiplies by the weights, which are 0.
sr_zero:
        movea.l %a4,%a1
        .rept   6
        clr.l   (%a1)+
        .endr
        movea.l %a3,%a1
        .rept   9
        clr.l   (%a1)+
        .endr
        lea     60(%a2),%a2
        bra.w   sr_next

| The first trig of a track after its Part changed copies the track's part of the new Part into the live
| records (0x4000c0b4..0x4000c28c), one byte a pass, with the scene rows' addresses worked out again for
| each of their 64 bytes. The same bytes here, from addresses worked out once.
|
|   sr_part   0x4000c0b4  jmp. In: d6 the bank, d7 the Part, sp+114 the track, sp+208 where the machine's
|                         setup byte goes. Kept: a4, d6, d7. Out: 0x4000c28e, d2 = Part * 6322,
|                         d3 = bank * 635712, as stock leaves them.
        .set    PARTS,  0x40170f70      | bank 0's Part 0 (0x18b2 a Part, 0x9b340 a bank)
        .set    LANE,   0x80000810      | 72 bytes a track: 30 values, 2 spare, 36 setup bytes
        .set    WORDS,  0x80000a50      | 64 bytes a track: the 30 values as the high byte of a word

| \n values from a2 to the words at a1
        .macro  WIDEN n
        moveq   #\n/6,%d1
5:      .rept   6
        move.b  (%a2)+,(%a1)+
        clr.b   (%a1)+
        .endr
        subq.l  #1,%d1
        bne.s   5b
        .endm

sr_part:
        move.l  #6322,%d2
        mulu.l  %d7,%d2
        move.l  #635712,%d3
        mulu.l  %d6,%d3
        move.l  %d2,%d5
        add.l   %d3,%d5
        add.l   #PARTS,%d5
        movea.l %d5,%a3                 | the Part
        move.l  114(%sp),%d4            | the track
        lea     (%a3,%d4.l),%a0
        mvs.b   0x12(%a0),%d5           | its machine
        lea     (%a0,%d4.l*4),%a1
        lea     0x2ba(%a1),%a1
        movea.l 208(%sp),%a5
        move.b  (%a1,%d5.l),(%a5)
        | the lane and the words
        move.l  %d4,%d0
        lsl.l   #3,%d0                  | 8 t
        lea     LANE,%a0
        adda.l  %d0,%a0
        lsl.l   #3,%d0                  | 64 t
        adda.l  %d0,%a0                 | + 72 t
        lea     WORDS,%a1
        adda.l  %d0,%a1
        move.l  %d4,%d1
        lsl.l   #5,%d1
        sub.l   %d4,%d1
        sub.l   %d4,%d1                 | 30 t
        lea     (%a3,%d1.l),%a5
        move.l  %d5,%d0
        add.l   %d5,%d0
        add.l   %d5,%d0
        lea     (%a5,%d0.l*2),%a2       | + 6 * the machine
        lea     0x1ca(%a2),%a6
        lea     0x1a(%a2),%a2           | the machine's six values
        .rept   3
        move.w  (%a6)+,32(%a0)
        move.w  (%a2),(%a0)+
        addq.l  #2,%a2
        .endr
        subq.l  #6,%a2
        WIDEN   6
        move.l  %d4,%d0
        add.l   %d4,%d0
        add.l   %d4,%d0
        lsl.l   #3,%d0
        lea     (%a3,%d0.l),%a2
        lea     0x10a(%a2),%a2          | the other 24, 24 t
        movea.l %a2,%a6
        .rept   12
        move.w  (%a6)+,(%a0)+
        .endr
        addq.l  #8,%a0
        lea     0x2e2(%a5),%a6          | the setup's other 30
        .rept   15
        move.w  (%a6)+,(%a0)+
        .endr
        WIDEN   24
        | the scene rows: scene * 0x100 + t * 0x20
        lea     SCENES,%a0
        move.l  %d4,%d0
        lsl.l   #6,%d0
        adda.l  %d0,%a0
        lsl.l   #5,%d4
        lea     0x652(%a3),%a5
        adda.l  %d4,%a5
        mvs.b   (%a3),%d0
        lsl.l   #8,%d0
        lea     (%a5,%d0.l),%a1
        mvs.b   1(%a3),%d0
        lsl.l   #8,%d0
        lea     (%a5,%d0.l),%a2
        moveq   #8,%d1
6:      .rept   4
        move.b  (%a1)+,(%a0)+
        move.b  (%a2)+,(%a0)+
        .endr
        subq.l  #1,%d1
        bne.s   6b
        jmp     0x4000c28e
