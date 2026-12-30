/*
 * DELAY RING RECLAIM: permanently reclaim tracks 0..6's stock ColdFire delay
 * rings (0x47502c10..0x47e6eb10, uncached 0x4f502c10..0x4fe6eb10, 9,879,296 B)
 * from boot onward while keeping full stock DELAY (Echo Freeze, id 0x08) and
 * 1-lap silence-rest power savings on track 7 (panel Track 8 / Master).
 *
 * Boot pokes (manifest.py):
 *   0x40002fb6  0x4f502c10 -> 0x4fe6eb10  (zero from track 7's ring only)
 *   0x40002fbc  705,664    -> 88,208      (1,411,328 B = 88,208 x 16 B)
 *
 * Five detours in 0x400031a0 (docs/firmware/COLDFIRE_DELAY.md):
 *   drr_first          0x4000332a  skip prologue eDMA tap read for track 0
 *   drr_fx2_guard      0x40003502  force non-DELAY unity-dry gains on tracks 0..6
 *   drr_wait_and_next  0x400035a8  skip eDMA tap-wait on 0..6; prefetch track 7 at track 6
 *   drr_seam           0x4000362a  dry-only EMAC ramp on 0..6; silence-rest + stock DELAY on track 7
 *   drr_write          0x4000377a  commit eDMA ring write on active track 7 only
 */

        .equ    LAP,        11025           /* frames in one lap of track 7's ring (4.0 s) */
        .equ    FLOOR,      2048            /* -120 dBFS filter/tap silence threshold */
        .equ    TRACK,      112             /* stack offset: current track index 0..7 */
        .equ    SEND_WAS,   60              /* stack offset: previous frame's SEND gain */
        .equ    FILTER,     0x80006180      /* current track's 68-byte filter state pointer */
        .equ    SCRATCH,    0x800000e8      /* ping-pong tap scratch pointer */

        /* drr_state layout (12 bytes in .data, zero-initialized explicitly): */
        .equ    T7_REST,    0               /* byte: 1 while track 7 rests */
        .equ    T7_SKIP,    1               /* byte: 1 when track 6 skipped track 7's tap read */
        .equ    T7_TOOK,    2               /* byte: 1 when track 7 took the dry-only path this frame */
        .equ    WROTE_EVER, 3               /* byte: 1 after track 7's first eDMA ring write since boot */
        .equ    T7_COUNT,   4               /* long: consecutive silent frames on track 7 */
        .equ    GUARD_HITS, 8               /* long: frames where FX2==8 was suppressed on tracks 0..6 */

        .global drr_reclaimed_base
        .global drr_reclaimed_uncached
        .global drr_reclaimed_bytes
        .equ    drr_reclaimed_base,     0x47502c10
        .equ    drr_reclaimed_uncached, 0x4f502c10
        .equ    drr_reclaimed_bytes,    9879296

        .data
        .balign 4
        .global drr_state
drr_state:
        .byte   0, 0, 0, 0
        .long   0
        .long   0

        .text
        .balign 4

/*
 * 0x4000332a (prologue loop at d6 == 0):
 * Track 0 is reclaimed, so never start an eDMA tap read on it.
 */
        .global drr_first
drr_first:
        jmp     0x40003382

/*
 * 0x40003502: `movea.l 76(%sp),%a0 / mvz.b 7(%a0),%d0` (8 bytes).
 * On tracks 0..6, force the `FX2 != 8` unity-dry target block at 0x40003554
 * (recording GUARD_HITS if an unstamped Part had FX2 == 8 on tracks 0..6).
 * On track 7 (T8), resume stock's `moveq #8,%d1 / cmp.l %d0,%d1` at 0x4000350a.
 */
        .global drr_fx2_guard
drr_fx2_guard:
        movea.l 76(%sp),%a0
        mvz.b   7(%a0),%d0
        move.l  TRACK(%sp),%d1
        moveq   #7,%d2
        cmp.l   %d2,%d1
        beq.s   .Lfg_t7
        moveq   #8,%d2
        cmp.l   %d2,%d0
        bne.s   .Lfg_dry
        lea     drr_state,%a0
        move.l  GUARD_HITS(%a0),%d0
        addq.l  #1,%d0
        move.l  %d0,GUARD_HITS(%a0)
.Lfg_dry:
        jmp     0x40003554
.Lfg_t7:
        jmp     0x4000350a

/*
 * 0x400035a8: `move.w 0xfc04507e,%d0` (before `tst.b %d0 / bge.s 0x400035a8`).
 * Because boot 0x40003068 clears 0xfc04507e to 0x0000 (DONE bit 7 = 0) and
 * tracks 0..6 never start eDMA tap reads, polling 0xfc04507e on track 0 at
 * frame 0 would spin forever.
 *   - tracks 0..5: skip both the wait and the next-track prefetch -> 0x4000361a
 *   - track 6: no wait for track 6; start track 7's prefetch at 0x400035ba
 *     unless track 7 is resting
 *   - track 7: poll 0xfc04507e iff track 6 started track 7's tap read, then -> 0x4000361a
 */
        .global drr_wait_and_next
drr_wait_and_next:
        move.l  TRACK(%sp),%d0
        moveq   #6,%d1
        cmp.l   %d1,%d0
        bcs.s   .Lwn_skip
        bne.s   .Lwn_t7
        lea     drr_state,%a0
        tst.b   T7_REST(%a0)
        beq.s   .Lwn_prefetch_t7
        moveq   #1,%d1
        move.b  %d1,T7_SKIP(%a0)
.Lwn_skip:
        jmp     0x4000361a
.Lwn_prefetch_t7:
        clr.b   T7_SKIP(%a0)
        jmp     0x400035ba
.Lwn_t7:
        lea     drr_state,%a0
        tst.b   T7_SKIP(%a0)
        bne.s   .Lwn_skip
1:      move.w  0xfc04507e,%d0
        tst.b   %d0
        bge.s   1b
        jmp     0x4000361a

/*
 * 0x4000362a: `movea.l 0x80006180,%a4`.
 * Kept: d0 (toggled scratch pointer), d6 (SEND target), d7 (dry target),
 * fp (wet target), a5 (setup). Free: d1-d5, a0-a4.
 *   - tracks 0..6: unconditionally run the dry-only EMAC ramp and jump to 0x400037e0.
 *   - track 7: run DELAY REST's silence counter / rest / stock DELAY filter+mix.
 */
        .global drr_seam
drr_seam:
        move.l  TRACK(%sp),%d1
        moveq   #7,%d2
        cmp.l   %d2,%d1
        bcs.w   .Ldry_only

        lea     drr_state,%a1
        clr.b   T7_TOOK(%a1)
        tst.l   %d6
        bne.s   .Lopen
        tst.l   SEND_WAS(%sp)
        bne.s   .Lopen
        tst.b   T7_REST(%a1)
        bne.s   .Lt7_rest
        movea.l FILTER,%a2
        lea     28(%a2),%a2
        moveq   #4,%d2
        bsr.w   .Lsilent
        bne.s   .Lloud
        movea.l %d0,%a2
        moveq   #32,%d2
        bsr.w   .Lsilent
        bne.s   .Lloud
        movea.l %d0,%a2
        lea     160(%a2),%a2
        moveq   #32,%d2
        bsr.w   .Lsilent
        bne.s   .Lloud
        move.l  T7_COUNT(%a1),%d2
        addq.l  #1,%d2
        move.l  %d2,T7_COUNT(%a1)
        cmpi.l  #LAP,%d2
        bcs.s   .Lstock
        moveq   #1,%d2
        move.b  %d2,T7_REST(%a1)
        bra.s   .Lstock
.Lloud:
        clr.l   T7_COUNT(%a1)
        bra.s   .Lstock
.Lopen:
        clr.l   T7_COUNT(%a1)
        tst.b   T7_REST(%a1)
        beq.s   .Lstock
        clr.b   T7_REST(%a1)
        tst.b   T7_SKIP(%a1)
        beq.s   .Lstock
        movea.l %d0,%a2
        moveq   #32,%d2
1:      clr.l   160(%a2)
        clr.l   (%a2)+
        subq.l  #1,%d2
        bne.s   1b
.Lstock:
        movea.l FILTER,%a4
        jmp     0x40003630

.Lt7_rest:
        moveq   #1,%d2
        move.b  %d2,T7_TOOK(%a1)

.Ldry_only:
        move.l  %d0,SCRATCH
        movea.l FILTER,%a2
        lea     68(%a2),%a2
        move.l  %a2,FILTER
        movea.l 96(%sp),%a1             /* 16 stereo dry words, updated in place */
        move.l  56(%sp),%d3             /* previous frame's dry gain */
        sub.l   %d3,%d7
        asr.l   #4,%d7                  /* per-sample ramp step */
        moveq   #8,%d2
1:      movem.l (%a1),%d0/%d1/%d4/%d5
        .word   0xa003, 0x0810          /* mac.l %d3,%d0,%acc2 */
        .word   0xa283, 0x0810          /* mac.l %d3,%d1,%acc3 */
        .word   0xa5c0                  /* movclr.l %acc2,%d0 */
        .word   0xa7c1                  /* movclr.l %acc3,%d1 */
        add.l   %d7,%d3
        .word   0xa803, 0x0810          /* mac.l %d3,%d4,%acc2 */
        .word   0xaa83, 0x0810          /* mac.l %d3,%d5,%acc3 */
        .word   0xa5c4                  /* movclr.l %acc2,%d4 */
        .word   0xa7c5                  /* movclr.l %acc3,%d5 */
        add.l   %d7,%d3
        movem.l %d0/%d1/%d4/%d5,(%a1)
        lea     16(%a1),%a1
        subq.l  #1,%d2
        bne.s   1b
        jmp     0x400037e0

.Lsilent:
        move.l  (%a2)+,%d3
        or.l    (%a2)+,%d3
        or.l    (%a2)+,%d3
        or.l    (%a2)+,%d3
        bne.s   .Lcheck_group
        subq.l  #4,%d2
        bne.s   .Lsilent
        rts
.Lcheck_group:
        lea     -16(%a2),%a2
.Lcheck_word:
        move.l  (%a2)+,%d3
        addi.l  #FLOOR,%d3
        cmpi.l  #2*FLOOR,%d3
        bhi.s   9f
        subq.l  #1,%d2
        bne.s   .Lcheck_word
9:      rts

/*
 * 0x4000377a: `tst.l 112(%sp) / beq.s 0x4000378a`.
 * Only active track 7 commits an eDMA ring write. On track 7's very first
 * write after boot, 0xfc0450be still holds 0x0000 from 0x40003104, so start
 * directly at 0x4000378a (as stock does for track 0) and set WROTE_EVER = 1;
 * subsequent track 7 writes poll 0xfc0450be DONE at 0x40003780 first.
 */
        .global drr_write
drr_write:
        move.l  TRACK(%sp),%d0
        moveq   #7,%d1
        cmp.l   %d1,%d0
        bne.s   .Lwr_skip
        lea     drr_state,%a0
        tst.b   T7_TOOK(%a0)
        bne.s   .Lwr_skip
        tst.b   WROTE_EVER(%a0)
        bne.s   .Lwr_poll
        moveq   #1,%d0
        move.b  %d0,WROTE_EVER(%a0)
        jmp     0x4000378a
.Lwr_poll:
        jmp     0x40003780
.Lwr_skip:
        jmp     0x400037e0
