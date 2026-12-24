| LFO PHASE SMOOTH -- the LFO engines' hooks: PHS moves the phase a waveform
| is read at, SMT glides the LFO's value.
|
| Both engines step 24 LFOs a pass, index i = 3 x track + LFO (docs/firmware/
| LFO.md). The audio engine is inline in the frame builder; the MIDI engine
| is 0x40003df8. Each gets two hooks:
|
|   the waveform call  the handler is shown its LFO's phase plus PHS x
|                      0x10000 (PHS 128ths of a cycle), modulo one cycle; the
|                      engine's own phase is put back after the call, so the
|                      rate, TRIG and the next pass are stock's.
|   the value read     the LFO's value glides toward the waveform's: a
|                      part of the way each pass (GLIDE), from lps_m and
|                      lps_sh (m 0: no glide, the value is stock's).
|
| The page (page.c) keeps lps_phs, lps_m and lps_sh for the Part each track plays:
| entries 0..23 the audio LFOs, 24..47 the MIDI ones. With both at 0 the
| hooks run stock's displaced instructions and a load and a test more.

        .text
        .global lps_call_audio, lps_value_audio, lps_call_midi, lps_value_midi
        .global lps_phs, lps_m, lps_sh, lps_y

        .equ    MIDI_RECS, 0x46c770e0   | the MIDI LFOs' state records, 28 bytes each

| GLIDE v: v = the LFO's value glided, with d3 its index 0..47 (changed).
| y = lps_y[i] is the glided value x 64. Each pass y moves toward v x 64 by
| (|v x 64 - y| >> 14) x m >> sh: a part m / 2^(14 + sh) of the way, m and
| sh from lps_m and lps_sh (page.c's table; m 0 = no glide, y = v x 64). A
| step that rounds to 0 lands on v. v = y / 64. Keeps every register but v
| and d3.
.macro  GLIDE v
        lea     -12(%sp),%sp
        movem.l %d4-%d5/%a0,(%sp)
        lea     lps_sh,%a0
        mvz.b   (%a0,%d3.l),%d5         | sh
        lea     lps_m,%a0
        mvz.w   (%a0,%d3.l*2),%d4       | m
        lea     lps_y,%a0
        lea     (%a0,%d3.l*4),%a0
        move.l  \v,%d3
        asl.l   #6,%d3                  | v x 64
        tst.l   %d4
        beq.s   8f                      | no glide: y = v
        sub.l   (%a0),%d3               | v - y
        beq.s   9f
        bpl.s   1f
        neg.l   %d3                     | |v - y|, so the step never passes v
        lsr.l   #8,%d3
        lsr.l   #6,%d3
        mulu.w  %d4,%d3
        lsr.l   %d5,%d3
        beq.s   7f                      | under one step: there
        neg.l   %d3
        bra.s   2f
1:      lsr.l   #8,%d3
        lsr.l   #6,%d3
        mulu.w  %d4,%d3
        lsr.l   %d5,%d3
        beq.s   7f
2:      add.l   (%a0),%d3
        move.l  %d3,(%a0)
        asr.l   #6,%d3
        move.l  %d3,\v
        bra.s   9f
7:      move.l  \v,%d3
        asl.l   #6,%d3
8:      move.l  %d3,(%a0)
9:      movem.l (%sp),%d4-%d5/%a0
        lea     12(%sp),%sp
.endm

| lps_call_audio (0x4000d01e): `moveal %a3,%a0; andl %d3,%d0; jsr %a1@`.
| a3 the LFO's record, its phase at 0(a3); a1 the handler; 4(sp) the LFO's
| index. The handler's own stack arguments (0(sp) the step) are where it
| expects them: nothing is pushed around the call.
lps_call_audio:
        and.l   %d3,%d0                 | displaced
        move.l  4(%sp),%d3              | the index (d3 is reloaded after the call)
        lea     lps_phs,%a0
        mvz.b   (%a0,%d3.l),%d3
        movea.l %a3,%a0
        tst.l   %d3
        bne.s   1f
        jsr     (%a1)                   | PHS 0: stock's call
        jmp     0x4000d024
1:      move.l  (%a3),lps_saved
        swap    %d3
        clr.w   %d3                     | PHS x 0x10000
        add.l   (%a3),%d3
        andi.l  #0x7fffff,%d3           | one cycle on
        move.l  %d3,(%a3)
        jsr     (%a1)
        move.l  lps_saved,(%a3)         | the engine's phase back
        jmp     0x4000d024

| lps_value_audio (0x4000d054): `movel %a3@(8),%d1; addl %d4,%d0`. d1 the
| value DEP scales next; d3 and a0 are free (both reloaded before use).
lps_value_audio:
        move.l  8(%a3),%d1              | displaced
        add.l   %d4,%d0                 | displaced
        move.l  4(%sp),%d3              | the index
        GLIDE   %d1
        jmp     0x4000d05a

| lps_call_midi (0x40003f5a): `moveal %sp@(68),%a0; jsr %a1@`. The handler's
| two arguments are pushed: 0(sp) the step, 4(sp) the index; the record is
| 68(sp) here.
lps_call_midi:
        movea.l 68(%sp),%a0             | displaced
        move.l  %d0,-(%sp)              | the restart flag, for the handler
        move.l  8(%sp),%d0              | the index
        addi.l  #24,%d0
        lea     lps_phs,%a0
        mvz.b   (%a0,%d0.l),%d0
        movea.l 72(%sp),%a0             | the record again
        tst.l   %d0
        bne.s   1f
        move.l  (%sp)+,%d0
        jsr     (%a1)
        jmp     0x40003f60
1:      move.l  (%a0),lps_saved
        swap    %d0
        clr.w   %d0
        add.l   (%a0),%d0
        andi.l  #0x7fffff,%d0
        move.l  %d0,(%a0)
        move.l  (%sp)+,%d0
        jsr     (%a1)
        movea.l 68(%sp),%a0
        move.l  lps_saved,(%a0)
        jmp     0x40003f60

| lps_value_midi (0x40003fa6): `asrl #8,%d0; mulsl %d0,%d1`. d0 the value
| read (held or live), a2 the LFO's record; d1, d2 and a0 are live. The
| index is the record's: (a2 - MIDI_RECS) / 28, as (x 2341) >> 16.
lps_value_midi:
        move.l  %d3,-(%sp)
        move.l  %a2,%d3
        subi.l  #MIDI_RECS,%d3
        move.l  %d1,-(%sp)
        move.l  #2341,%d1
        muls.l  %d1,%d3
        move.l  (%sp)+,%d1
        swap    %d3
        andi.l  #0xffff,%d3
        addi.l  #24,%d3
        GLIDE   %d0
        move.l  (%sp)+,%d3
        asr.l   #8,%d0                  | displaced
        muls.l  %d0,%d1
        jmp     0x40003fac

        .data
        .balign 4
lps_y:  .space  4 * 48                  | the glided values x 64
lps_saved:
        .long   0
lps_m:  .space  2 * 48                  | the glide's m per LFO, 0 = none
lps_sh: .space  48                      | and its sh
lps_phs:
        .space  48                      | PHS per LFO, 0..127
