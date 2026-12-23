/*
 * LFO REST: an LFO at depth 0 leaves out its waveform, its store and its write to the destination.
 *
 * The frame builder evaluates all 24 track LFOs every frame (docs/firmware/LFO.md): the phase advance,
 * the TRIG mask, the waveform handler (`jsr` through 0x400d6210), the store of its output into the live
 * (+8) or held (+4) word, and `dest + DEP * value`, saturated, written back to the destination. At
 * DEP = 0 that write gives the destination its own value back, so only the records the handler and the
 * store keep can differ. They are left alone only where nothing later reads them stale:
 *
 *   - DEP's word is 0;
 *   - the TRIG mode stores live (record byte 12 = 8) with the trig bit clear and with it set, so +8 is
 *     written again in the first frame DEP is not 0, before it is read (a HOLD mode keeps +8 from the
 *     trig, and a trig taken at depth 0 would be lost);
 *   - the waveform is not RND (10), whose handler keeps a generator other LFOs share;
 *   - PMTR is below 30: CX OSC's destinations 30..34 keep a target and a scratch word of their own
 *     through the depth site (cx_lfo_apply), which must see depth 0.
 *
 * The phase still advances: the phase value (+0, which the next frame's `mac` loads and steps) and its
 * fraction (+24) are stored before this detour, TRIG's restart included, so the LFO is where stock's
 * would be when its depth is raised.
 *
 *   lfo_rest  0x4000d014  after the phase store, at the waveform's dispatch: a1 the handler table, d7
 *                         WAVE, d2 the LFO, a2 the page record, a3 the state record, fp the TRIG record;
 *                         d0/d3 the handler's flags. Free here: d4, d6, a0. A rest goes to the loop's
 *                         tail (0x4000d07c) with a3 stepped as stock's `lea -28(%a3),%a3` (0x4000d068)
 *                         does; acc0 is clear (movclr at 0x4000cfd2).
 */
        .text
        .global lfo_rest
lfo_rest:
        mvs.w   0x12(%a2,%d2.l*2),%d4   /* DEP */
        bne.s   9f
        moveq   #10,%d4
        cmp.l   %d4,%d7                 /* RND */
        beq.s   9f
        mvs.b   0x1e(%a2,%d2.l),%d4     /* PMTR */
        moveq   #30,%d6
        cmp.l   %d6,%d4
        bge.s   9f
        mvz.b   0x27(%a2,%d2.l),%d4     /* TRIG */
        lsl.l   #4,%d4
        lea     0x80006190,%a0          /* record n, byte 12 */
        moveq   #8,%d6
        cmp.b   (%a0,%d4.l),%d6
        bne.s   9f
        lea     0x80006210,%a0          /* record n + 8, byte 12 */
        cmp.b   (%a0,%d4.l),%d6
        bne.s   9f
        lea     -28(%a3),%a3
        jmp     0x4000d07c
9:      movea.l (%a1,%d7.l*4),%a1       /* displaced */
        or.l    %d3,%d0                 /* displaced */
        jmp     0x4000d01a
