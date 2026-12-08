| NEIGHBOR RETURN: a NEIGHBOR chain plays out of its source track.
|
| The frame builder 0x40004db8 writes one gain record per track into this
| frame's mixer page ([0x80003c10], the page core 0 mixes MAIN and CUE
| from): four halfwords, cue send, MAIN, XLV (the crossfader's scene
| level), split. Stock ends it with a loop (0x40004e22..0x40004ed6) that
| zeroes the MAIN halfword of every track whose right-hand neighbour is a
| NEIGHBOR machine, so a chain is heard only from its last track, at that
| track's level, mute, cue and crossfader.
|
| nr_route replaces that loop. For each chain on each core (T1-T4, T5-T8)
| it copies the source track's whole record (the first track left of the
| chain that is not a NEIGHBOR) onto the chain's last track, which carries
| the chain's processed audio, and zeroes the cue and MAIN halfwords of the
| source and every NEIGHBOR before the last. So the chain sounds at the
| source's MAIN, cue, crossfader level and split, with the source's mute
| and solo already in its MAIN (the builder applied them above), and the
| NEIGHBOR tracks' own levels, mutes and cues do nothing. The read-back a
| NEIGHBOR takes as its input is post-FX and before these gains, so the
| chain's processing is unchanged.
|
| A chain with no source (T1 or T5 itself a NEIGHBOR: stock plays silence
| there) is left as stock leaves it: its feeders' MAIN zeroed.
|
| Entered by a jmp detour at 0x40004e22 (the loop's first instruction, the
| `move.l 0x800000e0,%d1` this replays); leaves at 0x40004ed8, the
| builder's epilogue, which restores d2-d6/a2-a3. %d6 is the page.

        .equ    PING,     0x800000e0        | the half this frame (0 or 1)
        .equ    MTYPES,   0x80000eb4        | + PING*8 + track: machine type, 3 = NEIGHBOR
        .equ    EPILOGUE, 0x40004ed8

        .text
        .global nr_route
nr_route:
        move.l  PING,%d1
        lsl.l   #3,%d1
        addi.l  #MTYPES,%d1
        movea.l %d1,%a1                 | this half's machine types, T1
        movea.l %d6,%a0                 | the page: T1's record
        bsr.s   nr_core                 | T1-T4
        addq.l  #4,%a1
        lea     (32,%a0),%a0
        bsr.s   nr_core                 | T5-T8
        jmp     EPILOGUE

| One core's four tracks: %a0 the first record, %a1 the first type byte.
| Clobbers d0-d4, a2-a3.
nr_core:
        moveq   #3,%d3                  | NEIGHBOR
        moveq   #3,%d0                  | e: the core's tracks 3, 2, 1
nc_end:
        mvs.b   (0,%a1,%d0.l),%d2
        cmp.l   %d3,%d2
        bne.s   nc_next                 | not a NEIGHBOR
        cmp.l   %d3,%d0
        beq.s   nc_isend                | the core's last track ends its chain
        mvs.b   (1,%a1,%d0.l),%d2
        cmp.l   %d3,%d2
        beq.s   nc_next                 | the chain goes on to the right
nc_isend:
        move.l  %d0,%d1                 | walk left to the source
nc_walk:
        subq.l  #1,%d1
        bmi.s   nc_none                 | the core's first track is a NEIGHBOR
        mvs.b   (0,%a1,%d1.l),%d2
        cmp.l   %d3,%d2
        beq.s   nc_walk
        move.l  %d1,%d4
        lsl.l   #3,%d4
        lea     (0,%a0,%d4.l),%a2       | the source's record
        move.l  %d0,%d4
        lsl.l   #3,%d4
        lea     (0,%a0,%d4.l),%a3       | the chain end's record
        move.l  (%a2),(%a3)             | cue, MAIN
        move.l  (4,%a2),(4,%a3)         | XLV, split
nc_clr:
        clr.l   (%a2)                   | source and inner NEIGHBORs: no cue, no MAIN
        addq.l  #8,%a2
        cmpa.l  %a3,%a2
        bne.s   nc_clr
        bra.s   nc_next
nc_none:
        movea.l %a0,%a2                 | stock: every feeder's MAIN zeroed
        move.l  %d0,%d4
        lsl.l   #3,%d4
        lea     (0,%a0,%d4.l),%a3
nc_zero:
        clr.w   (2,%a2)
        addq.l  #8,%a2
        cmpa.l  %a3,%a2
        bne.s   nc_zero
nc_next:
        subq.l  #1,%d0
        bne.s   nc_end
        rts
