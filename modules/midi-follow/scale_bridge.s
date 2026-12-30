| MIDI FOLLOW's scale reader, answered by octabam's SCALES.
|
| radiohagen's FOLLOW reads a track's scale through one reader (the
| contract is in upstream/integration/scale_provider.py) and snaps pitches
| with that repository's scale_math.s. The wrapper (manifest.py) binds the
| scale_read macro here when SCALES is in the remix, so a followed source
| plays all of SCALES' scales: the Part scale or the track's own (KEY and
| sc_lib), as SCALES' sc_track_ctx answers it.

        .text
        .globl  scf_read

        .equ    ID_MAJOR, 1             | SCALES' IDs of stock's own two scales
        .equ    ID_MINOR, 6

| d0 MIDI track 0..7, d1 a working context (bank * 4 + Part, 0..63) ->
| d0 = 0 for KEY OFF, else mask (bits 0..11) | tonic << 12, with bit 16 set
| for stock's Major and Minor, which stock's own rotation snaps; -1 for a
| track or context out of range (SCALES keeps no reader of the saved Parts,
| 64..127, and FOLLOW asks only for the playing Part). Keeps every register
| but d0.
scf_read:
        cmpi.l  #7,%d0
        bhi.s   8f
        cmpi.l  #63,%d1
        bhi.s   8f
        lea     -12(%sp),%sp
        movem.l %d1-%d2/%a0,(%sp)
        jsr     sc_track_ctx            | d0 = ID << 4 | tonic, -1 OFF
        tst.l   %d0
        bmi.s   7f
        move.l  %d0,%d2
        lsr.l   #4,%d0
        jsr     sc_mask                 | d0 = the ID's mask, 0 none
        tst.l   %d0
        beq.s   7f
        move.l  %d2,%d1
        andi.l  #15,%d1
        lsl.l   #8,%d1
        lsl.l   #4,%d1
        or.l    %d1,%d0                 | mask | tonic << 12
        lsr.l   #4,%d2                  | the ID
        cmpi.l  #ID_MAJOR,%d2
        beq.s   1f
        cmpi.l  #ID_MINOR,%d2
        bne.s   9f
1:      bset    #16,%d0
        bra.s   9f
7:      moveq   #0,%d0
9:      movem.l (%sp),%d1-%d2/%a0
        lea     12(%sp),%sp
        rts
8:      moveq   #-1,%d0
        rts
