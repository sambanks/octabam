| trkinit.inc -- the machine change's init, shared by every added machine (CX OSC's rule, Tim, 10 Oct 2026:
| "all the parameters, including any LFO settings, should be set to init. They should not inherit any
| parameters from the last machine that was on that track.").
|
|   TRKINIT <name>   defines <name>: a0 = Part' (in the bank blob), d0 = track -> the track's AMP (ATK HOLD
|   REL VOL BAL XVOL), AMP SETUP, LFO page (SPD1..3 DEP1..3) and LFO SETUP (PMTR WAVE MULT TRIG) at the
|   stock new-track values, in the Part and its shadow, read from the stock descriptors as the stock Part
|   initialiser (0x40005638) writes them.  FX1 / FX2 (page 1 and page 2 bytes 12..23) and the locks are
|   kept.  In the current part the live lane gets the bytes too: the FLEX PLAYBACK and SETUP bytes (the
|   caller writes the Part's first), page 1, page 2, page 1's and PLAYBACK's value words (byte << 8), and
|   the slew counters of lane bytes 0..19 cleared: the frame builder refreshes them from the Part only at
|   a trig from another bank or Part.  Preserves every register.
|
| A machine calls it when a track changes machine and one side is an added machine; CX OSC's own
| ml_reset does the same with its CX settings on top.  Self-contained: its constants are TI_*.

        .set    TI_BANK_PTR,    0x46c82456      | the bank blob pointer
        .set    TI_PART_OFF,    0x8ed80         | the blob's Part 0 (Part' = blob + this + part * 6322)
        .set    TI_PART_SIZE,   6322
        .set    TI_PART_IDX,    0x100b14cf      | the current part
        .set    TI_SRAM_PART,   0x100a4ece      | the shadow of Part 0's Part'
        .set    TI_LFO_P,       0x400d37f6      | the stock LFO page descriptor (P form)
        .set    TI_AMP_P,       0x400d3988      | the stock AMP page descriptor (P form)
        .set    TI_DEF1,        0x5e            | a descriptor's twelve defaults: page 1 (6), then page 2 (6)
        .set    TI_PAGE1,       0x11a           | Part' + 24 * track: LFO (6), AMP (6), FX1 (6), FX2 (6)
        .set    TI_PAGE2,       0x2f2           | Part' + 30 * track: PMTR / WAVE (6), AMP SETUP (6), FX1 / FX2 SETUP, MULT / TRIG (6)
        .set    TI_FLEXPB,      0x30            | Part' + 30 * track: FLEX's PLAYBACK bytes
        .set    TI_SETUP_GAP,   0x1b0           | ... its SETUP bytes this far on
        .set    TI_CURVALS,     0x80000810      | the frame builder's live lane, 72 B a track
        .set    TI_CV_STRIDE,   72
        .set    TI_CV_SETUP,    0x20            | the lane: SETUP bytes
        .set    TI_CV_LFO,      6               | ... page 1 at + 6 (LFO, then AMP at + 12)
        .set    TI_CV_P2,       38              | ... page 2's PMTR / WAVE at + 38, AMP SETUP at + 44
        .set    TI_CV_MT,       62              | ... MULT / TRIG at + 62
        .set    TI_CV_WORDS,    0x80000a50      | + 64 * track: the lane's value words (byte << 8)
        .set    TI_CV_SLEW,     0x80000db4      | + 32 * track: their slew counters, a long per four lane bytes

        .macro  TRKINIT name
\name:
        lea     -44(%sp),%sp
        movem.l %d0-%d5/%a0-%a4,(%sp)
        move.l  %a0,%a4                 | a4 = Part'
        move.l  %a0,%d2                 | a1 = its shadow
        sub.l   TI_BANK_PTR,%d2
        sub.l   #TI_PART_OFF,%d2
        add.l   #TI_SRAM_PART,%d2
        move.l  %d2,%a1
        move.l  %d0,%d4                 | d4 = the track
        suba.l  %a2,%a2                 | a2 = the lane (0: not the current part)
        move.l  TI_BANK_PTR,%d2         | the current Part'
        cmp.l   #0x40000000,%d2
        bcs     .Lti_nl\@
        mvz.b   TI_PART_IDX,%d1
        and.l   #3,%d1
        move.l  #TI_PART_SIZE,%d0
        muls.l  %d0,%d1
        add.l   %d1,%d2
        add.l   #TI_PART_OFF,%d2
        cmp.l   %a4,%d2
        bne     .Lti_nl\@
        moveq   #TI_CV_STRIDE,%d2
        muls.l  %d4,%d2
        add.l   #TI_CURVALS,%d2
        move.l  %d2,%a2
        move.l  %d4,%d2
        lsl.l   #6,%d2
        add.l   #TI_CV_WORDS,%d2
        move.l  %d2,%a3                 | a3 = its value words
.Lti_nl\@:
        move.l  %d4,%d3                 | page 1
        mulu.w  #24,%d3
        add.l   #TI_PAGE1,%d3
        lea     TI_LFO_P+TI_DEF1,%a0    | slots 0..5: the LFO page
        moveq   #0,%d1
.Lti_p1\@:
        cmp.l   #6,%d1
        bne     .Lti_p1b\@
        lea     TI_AMP_P+TI_DEF1,%a0    | slots 6..11: the AMP page
.Lti_p1b\@:
        mvz.b   (%a0)+,%d0
        bsr     .Lti_b1\@
        addq.l  #1,%d1
        cmp.l   #12,%d1
        bne     .Lti_p1\@
        move.l  %d4,%d3                 | page 2
        mulu.w  #30,%d3
        add.l   #TI_PAGE2,%d3
        moveq   #0,%d1                  | bytes 0..5: PMTR / WAVE of LFO 1..3 (slot 6 / 7 defaults)
        lea     TI_LFO_P+TI_DEF1+6,%a0
        bsr     .Lti_pairs\@
        lea     TI_AMP_P+TI_DEF1+6,%a0  | bytes 6..11: AMP SETUP
.Lti_as\@:
        mvz.b   (%a0)+,%d0
        bsr     .Lti_b2\@
        addq.l  #1,%d1
        cmp.l   #12,%d1
        bne     .Lti_as\@
        moveq   #24,%d1                 | bytes 24..29: MULT / TRIG of LFO 1..3 (slot 8 / 9 defaults)
        lea     TI_LFO_P+TI_DEF1+8,%a0
        bsr     .Lti_pairs\@
        move.l  %a2,%d0
        beq     .Lti_end\@
        move.l  %d4,%d3                 | the lane's PLAYBACK and SETUP from the Part's FLEX bytes
        mulu.w  #30,%d3
        add.l   #TI_FLEXPB,%d3
        move.l  %a4,%a0
        add.l   %d3,%a0
        moveq   #0,%d1
.Lti_fl\@:
        mvz.b   (%a0,%d1.l),%d0
        move.b  %d0,(%a2,%d1.l)
        lsl.l   #8,%d0
        move.w  %d0,(%a3,%d1.l*2)
        addq.l  #1,%d1
        cmp.l   #6,%d1
        bne     .Lti_fl\@
        adda.l  #TI_SETUP_GAP,%a0       | the SETUP bytes
        moveq   #0,%d1
.Lti_fs\@:
        mvz.b   (%a0,%d1.l),%d0
        move.b  %d0,TI_CV_SETUP(%a2,%d1.l)
        addq.l  #1,%d1
        cmp.l   #6,%d1
        bne     .Lti_fs\@
        move.l  %d4,%d0                 | the slew counters of lane bytes 0..19
        lsl.l   #5,%d0
        add.l   #TI_CV_SLEW,%d0
        move.l  %d0,%a0
        clr.l   (%a0)+
        clr.l   (%a0)+
        clr.l   (%a0)+
        clr.l   (%a0)+
        clr.l   (%a0)
.Lti_end\@:
        movem.l (%sp),%d0-%d5/%a0-%a4
        lea     44(%sp),%sp
        rts
.Lti_b1\@:                              | d0 = a value, d1 = page 1's slot, d3 = page 1's offset; clobbers d0, d2
        move.l  %d3,%d2
        add.l   %d1,%d2
        move.b  %d0,(%a4,%d2.l)
        move.b  %d0,(%a1,%d2.l)
        move.l  %a2,%d2
        beq     .Lti_r\@
        move.b  %d0,TI_CV_LFO(%a2,%d1.l)
        lsl.l   #8,%d0
        move.w  %d0,2*TI_CV_LFO(%a3,%d1.l*2)
.Lti_r\@:
        rts
.Lti_b2\@:                              | d0 = a value, d1 = page 2's byte, d3 = page 2's offset; clobbers d2
        move.l  %d3,%d2
        add.l   %d1,%d2
        move.b  %d0,(%a4,%d2.l)
        move.b  %d0,(%a1,%d2.l)
        move.l  %a2,%d2
        beq     .Lti_r\@
        cmp.l   #24,%d1
        bcc     .Lti_mt\@
        move.b  %d0,TI_CV_P2(%a2,%d1.l)
        rts
.Lti_mt\@:
        move.b  %d0,TI_CV_MT-24(%a2,%d1.l)
        rts
.Lti_pairs\@:                           | a0 = (a, b), d1 = the first byte -> a b a b a b; d1 += 6
        moveq   #3,%d5
.Lti_pp\@:
        mvz.b   (%a0),%d0
        bsr     .Lti_b2\@
        addq.l  #1,%d1
        mvz.b   1(%a0),%d0
        bsr     .Lti_b2\@
        addq.l  #1,%d1
        subq.l  #1,%d5
        bne     .Lti_pp\@
        rts
        .endm
