| MICROTUNING -- DRAM ColdFire unit retuning audio-track sample playback
| (STATIC, FLEX, PICKUP) via BRAIN > SETTINGS (TUNE, ROOT).
|
| Three 6-byte detours in the stock sample engine, leaving stock ROM tables
| 0x400aa294 and 0x400aad08 intact for SYNTH MACHINE and CX OSC:
|   1. 0x400040b2 (`lea 0x400aa294,%a1`, kind="jmp") -> mt_pitch_hook
|      When TUNE == 0 (12-TET), replays `lea 0x400aa294,%a1` and jumps to
|      0x400040b8 for bit-for-bit stock behavior.
|      When TUNE in 1..mt_tune_n, completes 0x400040b8's `move.l %d1,24(%a3)`,
|      reads the unfolded 16-bit lane->ptch word at (%fp), clamps to stock's
|      active range 0x0400..0x7c00 (-12.0..+12.0 st), interpolates the active
|      (TUNE, ROOT) Q26 table with 8-bit fractional EMAC accuracy (avoiding
|      MAC-with-load), sets %d6 = 0, and resumes at 0x400040d6 so stock RATE
|      scaling and VARISPEED's 0x40004100 hook compose normally.
|   2. 0x400081de (`lea 0x400aad08,%a5`, kind="jsr") -> mt_tstr_fwd
|      Points %a5 at the matching 130-entry Q14 reciprocal table for granular
|      timestretch compensation (or stock 0x400aad08 when TUNE == 0).
|   3. 0x400089b6 (`lea 0x400aad08,%a0`, kind="jsr") -> mt_tstr_rev
|      Same reciprocal pointer in %a0 for reverse timestretch playback.

        .include "remix.inc"            | get_tune, get_root, mt_tune_n, tables

        .set    STOCK_PITCH_TAB, 0x400aa294
        .set    STOCK_RECIP_TAB, 0x400aad08
        .set    RESUME_STOCK,    0x400040b8
        .set    RESUME_RATE,     0x400040d6

        .text
        .balign 4
        .globl  mt_pitch_hook
mt_pitch_hook:
        lea     -8(%sp),%sp
        movem.l %d2-%d3,(%sp)
        get_tune %d2
        beq.s   .Lp_stock
        cmpi.l  #mt_tune_n,%d2
        bhi.s   .Lp_stock

        move.l  %d1,24(%a3)             | 0x400040b8 store before reusing %d1
        subq.l  #1,%d2
        mulu.w  #12,%d2
        get_root %d3
        cmpi.l  #12,%d3
        bcc.s   1f
        add.l   %d3,%d2
1:      mulu.w  #mt_pitch_stride,%d2
        lea     mt_pitch_tables,%a1
        adda.l  %d2,%a1

        mvz.w   (%fp),%d0               | unfolded 16-bit PTCH word
        cmpi.l  #0x0400,%d0
        bge.s   2f
        move.l  #0x0400,%d0
2:      cmpi.l  #0x7c00,%d0
        ble.s   3f
        move.l  #0x7c00,%d0
3:      move.l  %d0,%d1
        lsr.l   #8,%d0                  | raw step 4..124
        lea     (%a1,%d0.l*4),%a1
        andi.l  #0xff,%d1               | 8-bit sub-knob fraction (LFO / scene morph)
        moveq   #23,%d2
        lsl.l   %d2,%d1                 | Q31 fraction (0..255/256 * 2^31)
        move.l  (%a1)+,%d2              | y0 = table[idx]
        move.l  %d2,%acc0
        msac.l  %d1,%d2,%acc0           | y0 - frac * y0
        move.l  (%a1),%d2               | y1 = table[idx + 1]
        mac.l   %d1,%d2,%acc0           | y0 + frac * (y1 - y0)
        moveq   #0,%d6                  | Q26 already scaled across full range
        movem.l (%sp),%d2-%d3
        lea     8(%sp),%sp
        jmp     RESUME_RATE

.Lp_stock:
        movem.l (%sp),%d2-%d3
        lea     8(%sp),%sp
        lea     STOCK_PITCH_TAB,%a1
        jmp     RESUME_STOCK

        .balign 4
        .globl  mt_tstr_fwd
mt_tstr_fwd:
        lea     STOCK_RECIP_TAB,%a5
        lea     -8(%sp),%sp
        movem.l %d0-%d1,(%sp)
        get_tune %d0
        beq.s   .Ltf_done
        cmpi.l  #mt_tune_n,%d0
        bhi.s   .Ltf_done
        subq.l  #1,%d0
        mulu.w  #12,%d0
        get_root %d1
        cmpi.l  #12,%d1
        bcc.s   1f
        add.l   %d1,%d0
1:      mulu.w  #mt_recip_stride,%d0
        lea     mt_recip_tables,%a5
        adda.l  %d0,%a5
.Ltf_done:
        movem.l (%sp),%d0-%d1
        lea     8(%sp),%sp
        rts

        .balign 4
        .globl  mt_tstr_rev
mt_tstr_rev:
        lea     STOCK_RECIP_TAB,%a0
        lea     -8(%sp),%sp
        movem.l %d0-%d1,(%sp)
        get_tune %d0
        beq.s   .Ltr_done
        cmpi.l  #mt_tune_n,%d0
        bhi.s   .Ltr_done
        subq.l  #1,%d0
        mulu.w  #12,%d0
        get_root %d1
        cmpi.l  #12,%d1
        bcc.s   1f
        add.l   %d1,%d0
1:      mulu.w  #mt_recip_stride,%d0
        lea     mt_recip_tables,%a0
        adda.l  %d0,%a0
.Ltr_done:
        movem.l (%sp),%d0-%d1
        lea     8(%sp),%sp
        rts

| uint32_t mt_lookup_q26(uint32_t ptch_u16)
|   Shared C-ABI callable Q26 pitch service for DRAM C/ASM modules:
|     4(%sp) = unfolded 16-bit PTCH word (0x0400..0x7c00 for -12..+12 st,
|              0x4000 neutral -> returns 0x04000000 = 1.0x in %d0).
|   When TUNE == 0 (12-TET), folds and interpolates stock ROM 0x400aa294
|   with 5-bit fractional EMAC accuracy, matching stock 0x4000409e..0x40004104
|   (at unity RATE) bit-for-bit so callers need no separate 12-TET table.
|   When TUNE in 1..mt_tune_n, interpolates the active (TUNE, ROOT) Q26 table
|   with 8-bit fractional EMAC accuracy (matching mt_pitch_hook bit-for-bit).
|   Preserves %d2-%d7/%a2-%a6 and %macsr/%acc0/%accext01 so callers inside or
|   outside the audio frame ISR can invoke it safely.
        .balign 4
        .globl  mt_lookup_q26
mt_lookup_q26:
        lea     -20(%sp),%sp
        movem.l %d2-%d6,(%sp)
        move.l  %macsr,%a1              | stock form (0x400031ac): macsr -> An
        moveq   #0,%d4
        move.l  %d4,%macsr              | integer mode before reading EMAC state
        move.l  %accext01,%d5
        movclr.l %acc0,%d6
        move.l  %a1,%a0                 | keep caller macsr across %a1 table walk
        move.l  #0x20,%macsr            | fractional EMAC mode (no 16-bit rounding)

        move.l  24(%sp),%d0             | ptch_u16 argument
        andi.l  #0xffff,%d0

        get_tune %d2
        beq.s   .Llu_stock
        cmpi.l  #mt_tune_n,%d2
        bhi.s   .Llu_stock

        subq.l  #1,%d2
        mulu.w  #12,%d2
        get_root %d3
        cmpi.l  #12,%d3
        bcc.s   1f
        add.l   %d3,%d2
1:      mulu.w  #mt_pitch_stride,%d2
        lea     mt_pitch_tables,%a1
        adda.l  %d2,%a1

        cmpi.l  #0x0400,%d0
        bge.s   2f
        move.l  #0x0400,%d0
2:      cmpi.l  #0x7c00,%d0
        ble.s   3f
        move.l  #0x7c00,%d0
3:      move.l  %d0,%d1
        lsr.l   #8,%d0
        lea     (%a1,%d0.l*4),%a1
        andi.l  #0xff,%d1
        moveq   #23,%d2
        lsl.l   %d2,%d1
        move.l  (%a1)+,%d2
        move.l  %d2,%acc0
        msac.l  %d1,%d2,%acc0
        move.l  (%a1),%d2
        mac.l   %d1,%d2,%acc0
        movclr.l %acc0,%d0
        bra.s   .Llu_out

.Llu_stock:
        cmpi.l  #0x7f00,%d0
        ble.s   1f
        move.l  #0x7f00,%d0
1:      moveq   #1,%d3
        cmpi.l  #0x4000,%d0
        ble.s   2f
        subi.l  #0x3c00,%d0
        moveq   #0,%d3
2:      lea     STOCK_PITCH_TAB,%a1
        move.l  %d0,%d1
        asr.l   #5,%d0
        moveq   #27,%d2
        lea     (%a1,%d0.l*4),%a1
        lsl.l   %d2,%d1
        move.l  (%a1)+,%d2
        lsr.l   #1,%d1
        move.l  %d2,%acc0
        msac.l  %d1,%d2,%acc0
        move.l  (%a1),%d2
        mac.l   %d1,%d2,%acc0
        movclr.l %acc0,%d0
        asr.l   %d3,%d0

.Llu_out:
        moveq   #0,%d1
        move.l  %d1,%macsr              | integer mode before restoring acc0/accext01
        move.l  %d6,%acc0
        move.l  %d5,%accext01
        move.l  %a0,%a1
        move.l  %a1,%macsr
        movem.l (%sp),%d2-%d6
        lea     20(%sp),%sp
        rts
