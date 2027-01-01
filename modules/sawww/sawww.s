| ============================================================================
| SAWWW (ColdFire) -- a super saw machine on a FLEX track (GNU as; DRAM unit: -mcpu=54455)
|
| A row of the track's machine list ("SAWWW", signature 'S','W',1 in the Part like OCTA-303's 'T','B',1).
| The voice is on the DSP, at the per-track source seam (tools/supersaw/gen_ssaw.py, the tail of OCTA303
| SEAM's o3h.asm): this unit only tells it the knobs.  PLAYBACK: TUNE DETN MIX CHRD HPF.  The track's AMP
| page, its FX and its LFOs act on it as on any track.
|
| The scaffold (the machine list, SRC SETUP, the Part validator, the page clone, the render call) is
| modules/wavecf's, which is modules/octa303's, copied (tools/supersaw/make_scaffold.py): see octa303.s
| for the sites and their contracts.  What is SAWWW's: the signature, the page, and in sw_render a record
| for the DSP at the frame's last call, where WAVE writes its engine's samples.
|
| One limit for every machine: MC_LIMIT of them in a Part (modules/hooks, mc_sig_table).
| ============================================================================

        .text

| ---- platform (OS 1.40C) -- each value as poly.s 2.9 has it (check_platform.py compares them)
        .set    VOICE_BASE,     0x800049d8      | the CF voice structs: byte 0 = alive, +8 = the settings record
        .set    VOICE_STRIDE,   0xa8
        .set    V_POS,          64              | +64..+83: the voice's sample positions (pinned for a 303 track)
        .set    CURSOR,         0x80001c80      | the header this call writes: byte 3 = samples, L/R longs from +16
        .set    NIBBLE,         0x46104d0c      | the packer's per-track event byte, bit 4 = a voice START
        .set    STOCK_RENDER,   0x40004008      | the FLEX renderer this unit replaces in the kind table
        .set    FP_PTR,         0x800062a8      | the packer's per-track DSP parameter record (halfwords, raw<<8)
        .set    RS_PTR,         0x800062a4      | the packer's per-track render state (+4 = the latched retrig count)
        .set    SETTINGS_BASE,  0x100b14f0      | the sample settings records, 0x448 each, the path at +0
        .set    SETTINGS_SPAN,  0x24640         | 136 * 0x448
        .set    SETTINGS_STRIDE,0x448
        .set    SLOT_OFF,       0x8f04b         | Part + 0x8f04a + track*5 + 1: the track's FLEX slot
        .set    PART_SIZE,      6322
        .set    FLEX_P,         0x400d31ae      | the stock FLEX PLAYBACK descriptor (P form)
        .set    FLEX_DESC_LEN,  0x192
        .set    SW_SIG0,        0x55a7          | the record's signature (gen_ssaw.SIG0, SIG1)
        .set    SW_SIG1,        0x5a57
        .set    SW_DLEN,        0x194           | v7.0: sw_desc's records, a long apart
        .set    PART_OFF,       0x8ed80         | v7.0: the bank blob's Part 0 (Part' = BANK + this + part * 6322)
        .set    LANE_SETUP,     0x20            | v7.0: the live lane's SETUP bytes (+0x20..+0x25)
        .set    RESOLVER_RET,   0x40031ed6      | the page resolver after its table load (sw_page)
        .set    RETRIG_RET,     0x4000c63c      | the frame builder after its command-byte copy (sw_retrig)
        .set    FMT_PLAIN,      0x4003c178      | stock fmt(buf, value) -> "%d"
        .set    SPRINTF,        0x40013a08      | v6.4: the firmware's sprintf (modules/synth page.s)
        .set    FMT_D,          0x400b465d      | its "%d"
        .set    BANK_PTR,       0x46c82456      | the bank blob pointer (quantizer.s qz_is_synth)
        .set    PART_IDX,       0x100b14cf      | the current part
        .set    MACH_OFF,       0x8eda2         | Part + 0x8eda2 + track: the machine (1 = FLEX)
        .set    STEPW,          0x800065b2      | v6.5: the sequencer's step word (u16; Euclacid's LIVE, poly.s po_clock)
        .set    TICKB,          0x800065b6      | its tick byte (0..5 a step at 1x)
        .set    PAT_IDX,        0x100b14d0      | the current pattern in the bank (poly.s, hardware-proven)
        .set    PAT_STRIDE,     0x8ed8          | bank blob + pattern * 0x8ed8 (STEP_LOCKS.md 1)
        .set    TRK_STRIDE,     0x91a           | + track * 0x91a: the track record (masks at +0, +8, +16; length +0x50)
        .set    LANE_HOLD,      13              | the live lane's AMP HOLD (lock slot 13, PARAM_PAGES.md 5a')
        .include "modules/machines/trkinit.inc"
        .include "remix.inc"            | DEVIL_ID: dEVILish's FX id, or 0x100 (never a byte) without it
        .if     HK_MACHINE_ROWS         | beside other machines (modules/hooks, machine_rows): the
        .if     MC_HAS_RENDER           | next renderer in the FLEX kind entry's chain
        .set    STOCK_RENDER,   MC_NEXT_RENDER
        .endif
        .endif
        .if     HK_FLEX_RENDER
        .set    STOCK_RENDER,   0x40004008
        .if     HK_HAS_NEXT_FLEX
        .set    STOCK_RENDER,   HK_NEXT_FLEX_RENDER
        .endif
        .endif
        .set    CURVALS,        0x80000810      | the frame builder's live lane, 72 B a track, locks applied
        .set    CV_STRIDE,      72
        .set    LANE_FX1P1,     18              | FX1 page 1 knobs: lane bytes 18-23 (PARAM_PAGES.md 5a')
        .set    LANE_FX2P1,     24              | FX2 page 1: 24-29
        .set    LANE_FX1P2,     0x32            | FX1 page 2: +0x32..+0x37
        .set    LANE_FX2P2,     0x38            | FX2 page 2: +0x38..+0x3d
        .set    FXID1,          0x80000ec4      | the live FX1 id of each track, a byte a track (5d)
        .set    FXID2,          0x80000ecc      | FX2
        .set    VREC,           0x80000110      | v7.1: the DSP voice records, 64 B a track + ping * 0x200:
                                                |   halfwords 6-11 FX1 page 1, 12-17 FX2 page 1, raw << 8, with
                                                |   the locks, the scene morph and the LFOs (LFO.md 5, MIDI.md C)
        .set    PINGW,          0x800000e0      | the frame's ping (0 or 1), as the builder's copy loop reads it
        .set    NEUTRAL_PTCH,   0x4000          | 0 semitones
        .set    NEUTRAL_RATE,   0x7f00          | rate 1.0
        .set    NTRACKS,        8

| ---- per-track state (longs): S_ENG is the engine (engine.h Engine, 132 bytes)
        .set    S_LATCHED,0
        .set    S_MACH,4
        .set    S_WPTCH,8
        .set    S_WRATE,12
        .set    S_POS,16                        | +16..+35: the voice's positions
        .set    S_INIT,36                       | the track's first record has gone (it clears the DSP's high-pass state)
        .set    S_DEAD,40                       | STOP has ended the note: latched, silent, until the next START
        .set    S_STARTF,40                     | a START this frame (sw_start): wcf_amp's start
        .set    S_RUN,44                        | the transport word as sw_amp last saw it
        .set    TRANSPORT,0x800065b8            | 1 = the sequencer is running
        .set    KILLMASK,0x8000184b             | stock's kill mask: stop-and-rewind (0x400a10fc) sets all eight, a trig clears its own
        .set    S_ENG,48
        .set    ST_SHIFT,9
        .set    S_CUR,48                        | the glide's pitch, semitones Q20 (note 48 = C3)
        .set    S_VPH,52                        | the vibrato's phase, 2^32 a cycle
        .set    S_PENV,56                       | the pitch envelope, 0..0xffff
        .set    S_WTSTR,60                      | the record's TSTR byte (28), held while the stock renderer runs
        .set    ST_SIZE,512

| a new SAWWW track's AMP page: the stock one holds a note forever (HOLD INF, REL INF), so the track gets a finite HOLD and REL (Part' + 0x11a + 24 * track + 6: ATK HOLD REL; the live lane's
| flat slots 12, 13, 14)
        .set    SCALE_AT,        0x400d2ca8      | modules/quantizer/scale.s: `jmp qz_scale_mask`, d0 := the scale's pitch-class mask
        .set    AMP_PAGE,        0x120
        .set    AMP_ATK,         0
        .set    AMP_HOLD,        40
        .set    AMP_REL,         56
        .set    P_CENTER,        16384
        .set    P_LO,            7168
        .set    P_HI,            25600
        .set    TUNE_LO,         -24
        .set    TUNE_HI,         24
        .set    NOTIFY,          0x4005a2b8      | NOTIFY(text, duration): the stock toast

        .macro  RAWW off, dst
        moveq   #0,%d0
        move.w  \off(%a4),%d0
        lsr.l   #8,%d0
        cmp.l   #127,%d0
        bls     .Lrw\@
        moveq   #127,%d0
.Lrw\@:
        move.l  %d0,\dst
        .endm

| the engine's C runs with MACSR fractional and ACC0 clear (engine.h); the frame interrupt's EMAC state is
| saved here and put back (as modules/waveload/wrap.s).  Clobbers d0; 12 bytes of stack.
        .macro  EMAC_ON
        lea     -12(%sp),%sp
        move.l  %macsr,%d0
        move.l  %d0,(%sp)
        move.l  #0,%macsr
        move.l  %accext01,%d0
        move.l  %d0,4(%sp)
        movclr.l %acc0,%d0
        move.l  %d0,8(%sp)
        move.l  #0x20,%macsr
        .endm
        .macro  EMAC_OFF
        move.l  #0,%macsr
        move.l  8(%sp),%d0
        move.l  %d0,%acc0
        move.l  4(%sp),%d0
        move.l  %d0,%accext01
        move.l  (%sp),%d0
        move.l  %d0,%macsr
        lea     12(%sp),%sp
        .endm


        .global sw_pgdesc, sw_page, sw_retrig, sw_chrom, sw_render

        .align  4

| ============================================================================
| sw_render(track, ping, start, end) -- in the FLEX kind entry's chain (octa303.s sy_render: the same call,
| frame 44(sp) the stock return, 48 our return, args 52 / 56 / 60 / 64).  On the frame's last call of a
| signed track within the limit: at a START the note and the knobs, then the stock call with PTCH / RATE
| neutral and the positions pinned, and the engine's samples over what it shipped.
| ============================================================================
sw_render:
| A call that cannot make this track SAWWW's goes straight to the next renderer, before the register frame:
| the track is not latched, and either this is not the frame's last call or no voice starts on it this frame
| (the full path below then only calls STOCK_RENDER and returns its value). It finds the same four arguments
| at the same offsets and returns to our caller; d1, a0, a1 and the flags are a call's scratch.
        move.l  4(%sp),%d0              | track
        moveq   #NTRACKS-1,%d1
        cmp.l   %d1,%d0
        bhi     .Lfast                  | (never: the packer renders tracks 0..7; the full path only calls stock)
        move.l  %d0,%d1
        lsl.l   #8,%d1                  | track * ST_SIZE (512: 8 + 1)
        add.l   %d1,%d1
        lea     sw_state,%a0
        add.l   %d1,%a0
        moveq   #16,%d1                 | here, between the add and the load: no address-use stall
        tst.l   S_LATCHED(%a0)
        bne     .Lfull                  | latched: the full path
        cmp.l   16(%sp),%d1             | the frame's last call?
        bne     .Lfast
        lea     NIBBLE,%a0
        add.l   %d0,%a0
        btst    #4,(%a0)                | a voice starts this frame: the full path decides whose sample
        bne     .Lfull
.Lfast:
        jmp     STOCK_RENDER
.Lfull:
        lea     -48(%sp),%sp
        movem.l %d2-%d7/%a2-%a6,(%sp)
        move.l  CURSOR,%a2              | the header this call writes
        move.l  52(%sp),%d2             | track
        moveq   #NTRACKS-1,%d0
        cmp.l   %d0,%d2
        bhi     .Lstock
        move.l  %d2,%d0
        lsl.l   #8,%d0                 | track * ST_SIZE (512: 8 + 1)
        add.l   %d0,%d0
        lea     sw_state,%a3
        add.l   %d0,%a3
        move.l  FP_PTR,%a4
        moveq   #0,%d4                  | 1 = PTCH/RATE and the positions are neutralised for the call
        moveq   #16,%d1
        cmp.l   64(%sp),%d1             | the frame's last call?
        bne     .Lstock
        lea     NIBBLE,%a0
        add.l   %d2,%a0
        btst    #4,(%a0)                | a voice starts this frame: ours?
        beq     .Lison
        move.l  %d2,%d0
        bsr     sw_sigcur_lim
        move.l  %d0,S_MACH(%a3)
        beq     .Lnot
        moveq   #1,%d0
        move.l  %d0,S_LATCHED(%a3)
        clr.l   S_DEAD(%a3)
        move.l  TRANSPORT,%d0           | the transport as this note starts (the STOP test below)
        move.l  %d0,S_RUN(%a3)
        move.l  RS_PTR,%a0
        clr.l   4(%a0)                  | the retrig count the packer latched: no stock retrigs
        bra     .Lslive                 | (not through the STOP test: stock may clear the kill bit after this frame)
.Lnot:
        clr.l   S_LATCHED(%a3)          | not ours: stock from here on
        clr.l   S_INIT(%a3)
        clr.l   S_DEAD(%a3)
.Lison:
        tst.l   S_LATCHED(%a3)
        beq     .Lstock
        move.l  %d2,%d0                 | still SAWWW's?  A Part, a pattern's Part, a project or the machine list can
        bsr     sw_sigcur               | take the signature away without a trig: stock's then (clobbers d1, a0)
        beq     .Lnot
        tst.l   S_DEAD(%a3)
        bne     .Lslive
        move.l  TRANSPORT,%d0           | STOP ends the note (the voice has no end of its own: the DSP plays for as
        move.l  S_RUN(%a3),%d1          | long as its record comes): the transport's running -> stopped edge,
        move.l  %d0,S_RUN(%a3)
        subq.l  #1,%d1
        bne     .Lsrun                  | it was not running
        subq.l  #1,%d0
        bne     .Lskill                 | it was, and is not now
.Lsrun:
        moveq   #0,%d0                  | or STOP STOP: stock's kill mask, the bit stock's kill pass tests for its
        move.b  KILLMASK,%d0            | own voices (a note played while stopped; a trig of the track clears it)
        btst    %d2,%d0
        beq     .Lslive
.Lskill:
        moveq   #1,%d0                  | dead until the track's next START: the stock call stays neutral and
        move.l  %d0,S_DEAD(%a3)         | pinned, no record goes, and what the call ships is silenced (.Lrender)
        clr.l   S_INIT(%a3)
.Lslive:
        move.w  (%a4),%d0
        move.w  %d0,S_WPTCH+2(%a3)
        move.w  6(%a4),%d0
        move.w  %d0,S_WRATE+2(%a3)
        move.l  #NEUTRAL_PTCH,%d0       | the stock renderer computes rate 1.0 from these
        move.w  %d0,(%a4)
        move.l  #NEUTRAL_RATE,%d0
        move.w  %d0,6(%a4)
        move.b  28(%a4),%d0             | TSTR OFF for the call (WAVE CF #1325): the byte is SAWWW's PENV, 64 at
        move.b  %d0,S_WTSTR+3(%a3)      | rest, and the renderer resolves any nonzero value to a timestretch path
        clr.b   28(%a4)                 | (docs/firmware/REPITCH.md) on a voice whose positions are pinned
        lea     S_POS(%a3),%a1          | (before the call, which keeps a1: no address-use stall)
        bsr     sw_voice                | a0 = the voice's position fields
        move.l  (%a0)+,(%a1)+
        move.l  (%a0)+,(%a1)+
        move.l  (%a0)+,(%a1)+
        move.l  (%a0)+,(%a1)+
        move.l  (%a0)+,(%a1)+
        moveq   #1,%d4
.Lstock:
        moveq   #NTRACKS-1,%d0          | one of OUR tracks (latched): no stock call (WAVE CF's and OCTA303's skip).
        cmp.l   %d0,%d2                 | The stock renderer would run a FLEX voice under the DSP's every frame (its
        bhi     .Lstockcall             | positions pinned: it never ends), and the seam throws its samples away.  The
        tst.l   S_LATCHED(%a3)          | LAST call of a frame with a START still runs it, neutralised as before (a
        beq     .Lstockcall             | track set back to FLEX must play).
        moveq   #16,%d0
        cmp.l   64(%sp),%d0
        bne     .Lnatskip
        lea     NIBBLE,%a0
        add.l   %d2,%a0
        btst    #4,(%a0)
        bne     .Lstockcall
.Lnatskip:
        move.l  64(%sp),%d0             | write what stock would -- the count, the start, rate 1.0, the ring
        sub.l   60(%sp),%d0             | word -- and silent pairs (the DSP's voice replaces the source)
        move.l  %d0,(%a2)
        move.l  60(%sp),4(%a2)
        move.l  #0x04000000,%d1
        move.l  %d1,8(%a2)
        move.l  60(%sp),%d1
        lsl.l   #8,%d1
        lsl.l   #8,%d1
        lsl.l   #8,%d1
        lsl.l   #2,%d1
        move.l  %d1,12(%a2)
        lea     16(%a2),%a0
        add.l   %d0,%d0
        beq     .Lnatend
.Lnatclr:
        clr.l   (%a0)+
        subq.l  #1,%d0
        bne     .Lnatclr
.Lnatend:
        move.l  %a0,CURSOR
        clr.l   44(%sp)                 | the return value: 0
        bra     .Lcalled
.Lstockcall:
        move.l  64(%sp),-(%sp)          | end
        move.l  64(%sp),-(%sp)          | start
        move.l  64(%sp),-(%sp)          | ping
        move.l  64(%sp),-(%sp)          | track
        jsr     STOCK_RENDER
        move.l  %d0,60(%sp)             | the stock return value, handed back (44(%sp) after the pop);
        lea     16(%sp),%sp             | stored before the pop and the moveq between: no sp stall
.Lcalled:
        moveq   #NTRACKS-1,%d0
        move.l  52(%sp),%d2
        cmp.l   %d0,%d2
        bhi     .Ldone
        tst.l   %d4
        beq     .Lnorest
        move.w  S_WPTCH+2(%a3),%d0      | restore PTCH and RATE for the DSP
        move.w  %d0,(%a4)
        move.w  S_WRATE+2(%a3),%d0
        move.w  %d0,6(%a4)
        move.b  S_WTSTR+3(%a3),%d0      | and PENV
        move.b  %d0,28(%a4)
        lea     S_POS(%a3),%a1          | (before the call, which keeps a1: no address-use stall)
        bsr     sw_voice                | pin the carrier: the positions as they were before the call
        move.l  (%a1)+,(%a0)+
        move.l  (%a1)+,(%a0)+
        move.l  (%a1)+,(%a0)+
        move.l  (%a1)+,(%a0)+
        move.l  (%a1)+,(%a0)+
        bra     .Lrender
.Lnorest:
        tst.l   S_LATCHED(%a3)
        beq     .Ldone                  | not a SAWWW track: the stock samples stand
.Lrender:
        tst.l   S_DEAD(%a3)
        beq     .Lrlive
        moveq   #0,%d0                  | a dead track: silence over what this call shipped (the slot's sample, if
        move.b  3(%a2),%d0              | it has one, at rate 1.0), and no record
        beq     .Ldone
        lea     16(%a2),%a0
.Lrzero:
        clr.l   (%a0)+
        clr.l   (%a0)+
        subq.l  #1,%d0
        bne     .Lrzero
        bra     .Ldone
.Lrlive:
        moveq   #16,%d0
        cmp.l   64(%sp),%d0             | the frame's last call: the record for the DSP, over the header the
        bne     .Ldone                  | stock call wrote (as OCTA303 SEAM's: the packer's slot of the track)
        move.l  52(%sp),%d0             | 0x80001c90 + (ping & 1) * 0xa80 + 336 * track
        move.l  #336,%d1
        muls.l  %d1,%d0
        add.l   #0x80001c90,%d0
        moveq   #1,%d1
        and.l   56(%sp),%d1
        beq     .Lrc0
        add.l   #0xa80,%d0
.Lrc0:
        move.l  %d0,%a0
        move.l  #SW_SIG0,%d0
        move.w  %d0,(%a0)+              | w0 the signature
        moveq   #1,%d0                  | w1 bit 0: the track's first record clears the filter's state
        tst.l   S_INIT(%a3)
        beq     .Lrc1
        moveq   #0,%d0
.Lrc1:
        moveq   #CV_STRIDE,%d1          | w1 bit 1: FTYP (SETUP F, the live lane's +0x25), the filter's low-pass output
        muls.l  %d2,%d1
        lea     CURVALS,%a1
        add.l   %d1,%a1
        tst.b   LANE_SETUP+5(%a1)
        beq     .Lrc1h
        addq.l  #2,%d0
.Lrc1h:
        move.w  %d0,(%a0)+
        move.l  #SW_SIG1,%d0
        move.w  %d0,(%a0)+              | w2 the signature
        bsr     sw_pitch                | w3 TUNE: the note (C3 = 48) << 8 with the fraction, 0..0x7fff
        move.w  %d0,(%a0)+
        moveq   #0,%d0                  | w4 DETN, widened by SPRD: d + (0x7f00 - d) * s >> 15 (s = SPRD's word, to
        move.w  2(%a4),%d0              | 0x7f00: 0 leaves DETN, the top takes it to 99 % of the way to 127)
        move.l  #0x7f00,%d1
        sub.l   %d0,%d1
        bpl     .Lrc4
        moveq   #0,%d1
.Lrc4:
        moveq   #0,%d3
        move.w  10(%a4),%d3
        muls.l  %d3,%d1
        moveq   #15,%d3
        lsr.l   %d3,%d1
        add.l   %d1,%d0
        move.w  %d0,(%a0)+              | w5 MIX, w6 CHRD, w7 FILT: the page's words (raw << 8)
        move.w  4(%a4),%d0
        move.w  %d0,(%a0)+
        move.w  6(%a4),%d0
        move.w  %d0,(%a0)+
        moveq   #0,%d0
        move.w  8(%a4),%d0
        moveq   #CV_STRIDE,%d1          | FTYP LP: FILT 0..127 is the note .. 63 semitones above it (0x4000 + w / 2);
        muls.l  %d2,%d1                 | below the note a low-pass leaves nothing, so that half of the knob was lost.
        lea     CURVALS,%a1             | HP: the word as it is, 64 semitones each way
        add.l   %d1,%a1
        tst.b   LANE_SETUP+5(%a1)
        beq     .Lrc7
        lsr.l   #1,%d0
        add.l   #0x4000,%d0
.Lrc7:
        move.w  %d0,(%a0)+
        moveq   #1,%d0
        move.l  %d0,S_INIT(%a3)
.Ldone:
        move.l  44(%sp),%d0
        movem.l (%sp),%d2-%d7/%a2-%a6
        lea     48(%sp),%sp
        rts

| ---- sw_pitch: the record's TUNE word for track d2 (a3 = its state, a4 = the frame's words), once a frame
| (2,756.25 a second).  All in 1/256 semitone until the clamp:
|   TUNE   the page's PTCH word (sw_pword), C3 = 48 * 256
|   SPRD   the sixth PLAYBACK word w, raw << 8 with the LFOs' fraction: w * 7 >> 7, 0..+1778 (a fifth);
|          the same knob widens DETN in the record (below, .Lrlive)
|   OCT    SETUP B, 0..4: (v - 2) octaves
|   GLID   SETUP A: the pitch moves a 1 / (1 + v * v / 4) part of the way to its target each frame
|          (v 127: a time constant of 1.46 s); 0, the track's first record and a step too small: the target
|   PENV   SETUP E: (v - 64) * 96 * env >> 16, env 0xffff at a START and less a 1/256 part (+1) each frame
|          (93 ms): up to 23.6 semitones above or below, falling to the note
|   VIB    SETUP C, VSPD SETUP D: a triangle, 25 Hz * ((VSPD + 1) / 128)^2, VIB 127 = a semitone each way
| -> d0.  Keeps a0, a2..a4, d2, d4; clobbers d1, d3, d5, d6, a1.
sw_pitch:
        move.l  %a0,-(%sp)
        moveq   #0,%d0
        move.w  (%a4),%d0
        bsr     sw_pword
        add.l   #48*256,%d0
        moveq   #0,%d1
        move.w  10(%a4),%d1             | SPRD
        moveq   #7,%d3
        muls.l  %d3,%d1
        lsr.l   #7,%d1
        add.l   %d1,%d0
        moveq   #CV_STRIDE,%d1
        muls.l  %d2,%d1
        lea     CURVALS,%a1
        add.l   %d1,%a1
        moveq   #0,%d1
        move.b  LANE_SETUP+1(%a1),%d1   | OCT
        moveq   #4,%d3
        cmp.l   %d3,%d1
        bls     .Lpt_oct
        move.l  %d3,%d1
.Lpt_oct:
        subq.l  #2,%d1
        move.l  #12*256,%d3
        muls.l  %d3,%d1
        add.l   %d1,%d0
        move.l  %d0,%d5
        moveq   #12,%d1
        asl.l   %d1,%d5                 | the target, Q20
        tst.l   S_INIT(%a3)
        beq     .Lpt_snap
        moveq   #0,%d1
        move.b  LANE_SETUP(%a1),%d1     | GLID
        beq     .Lpt_snap
        muls.l  %d1,%d1
        lsr.l   #2,%d1
        addq.l  #1,%d1
        move.l  %d5,%d3
        sub.l   S_CUR(%a3),%d3
        divs.l  %d1,%d3
        tst.l   %d3
        beq     .Lpt_snap
        add.l   S_CUR(%a3),%d3
        move.l  %d3,%d5
.Lpt_snap:
        move.l  %d5,S_CUR(%a3)
        moveq   #12,%d1
        asr.l   %d1,%d5                 | the pitch, 1/256 semitone
        lea     NIBBLE,%a0              | PENV: a START this frame restarts it
        add.l   %d2,%a0
        btst    #4,(%a0)
        beq     .Lpt_env
        move.l  #0xffff,%d1
        move.l  %d1,S_PENV(%a3)
.Lpt_env:
        move.l  S_PENV(%a3),%d3
        moveq   #0,%d1
        move.b  LANE_SETUP+4(%a1),%d1
        moveq   #64,%d6
        sub.l   %d6,%d1
        moveq   #96,%d6
        muls.l  %d6,%d1
        muls.l  %d3,%d1
        moveq   #16,%d6
        asr.l   %d6,%d1
        add.l   %d1,%d5
        move.l  %d3,%d1                 | the next frame's: less a 1/256 part and one, to zero
        lsr.l   #8,%d1
        addq.l  #1,%d1
        sub.l   %d1,%d3
        bpl     .Lpt_e0
        moveq   #0,%d3
.Lpt_e0:
        move.l  %d3,S_PENV(%a3)
        moveq   #0,%d1                  | VIB: the phase steps (VSPD + 1)^2 * 2378 a frame
        move.b  LANE_SETUP+3(%a1),%d1
        addq.l  #1,%d1
        muls.l  %d1,%d1
        move.l  #2378,%d6
        muls.l  %d6,%d1
        add.l   S_VPH(%a3),%d1
        move.l  %d1,S_VPH(%a3)
        clr.w   %d1
        swap    %d1                     | 0..65535 a cycle
        cmp.l   #32768,%d1
        blt     .Lpt_tri
        neg.l   %d1
        add.l   #65535,%d1
.Lpt_tri:
        sub.l   #16384,%d1              | the triangle, -16384..+16383
        moveq   #0,%d6
        move.b  LANE_SETUP+2(%a1),%d6
        muls.l  %d6,%d1
        moveq   #13,%d6
        asr.l   %d6,%d1
        add.l   %d1,%d5
        move.l  %d5,%d0
        bpl     .Lpt_c0
        moveq   #0,%d0
.Lpt_c0:
        move.l  #0x7fff,%d1
        cmp.l   %d1,%d0
        ble     .Lpt_c1
        move.l  %d1,%d0
.Lpt_c1:
        move.l  (%sp)+,%a0
        rts

| ---- sw_voice: a0 := track d2's voice struct + V_POS.  Clobbers d0.
sw_voice:
        move.l  #VOICE_STRIDE,%d0
        muls.l  %d2,%d0
        lea     VOICE_BASE+V_POS,%a0    | (V_POS folded in: no lea through the a0 just written)
        add.l   %d0,%a0
        rts

| ============================================================================
| sw_retrig -- Detour 0x4000c634 (8 bytes: `moveal 114(sp),a1; moveb (a0,a1.l),d0`,
| a0 = 0x46104d15): the frame builder's copy of a track's DSP command byte into the
| packer's nibble byte.  On an OCTA303 track any START form becomes the panel key's clean
| 0x30 (Tim's po_retrig, BUILD 37: a sequencer trig on a sounding voice is posted 0x10|n and
| the DSP crossfades its old voice under the new one -- one continuous stream twice, +5.6 dB).
| d0 = the byte, a0 / a1 as stock leaves them; d1 and a2 saved.
| ============================================================================
sw_retrig:
        movea.l 114(%sp),%a1            | displaced: the track
        lea     -8(%sp),%sp
        movem.l %d1/%a2,(%sp)
        move.l  %a1,%d1
        cmp.l   #NTRACKS,%d1
        bcc     .Lrt_out
        lsl.l   #8,%d1                 | track * ST_SIZE (512: 8 + 1)
        add.l   %d1,%d1
        lea     sw_state,%a2
        tst.l   S_LATCHED(%a2,%d1.l)
        .if     HK_RETRIG
        .if     HK_HAS_NEXT_RETRIG
        beq     .Lrt_not
        .else
        beq     .Lrt_out
        .endif
        .else
        .if     HK_MACHINE_ROWS
        .if     MC_HAS_RETRIG
        beq     .Lrt_not                | not an OCTA303 track: the next machine's
        .else
        beq     .Lrt_out                | not an OCTA303 track: stock's byte stands
        .endif
        .else
        beq     .Lrt_out                | not an OCTA303 track: stock's byte stands
        .endif
        .endif
        moveq   #0,%d1
        move.b  (%a0,%a1.l),%d1
        and.l   #0x30,%d1
        beq     .Lrt_out                | no START of any form
        moveq   #0x30,%d1
        move.b  %d1,(%a0,%a1.l)         | the clean form: a CF START at the frame's first sample
.Lrt_out:
        movem.l (%sp),%d1/%a2
        lea     8(%sp),%sp
        move.b  (%a0,%a1.l),%d0         | displaced: the byte for the packer's nibble byte
        jmp     RETRIG_RET
        .if     HK_RETRIG
        .if     HK_HAS_NEXT_RETRIG
.Lrt_not:
        movem.l (%sp),%d1/%a2
        lea     8(%sp),%sp
        jmp     HK_NEXT_RETRIG
        .endif
        .else
        .if     HK_MACHINE_ROWS
        .if     MC_HAS_RETRIG
.Lrt_not:                               | entered as its own detour: it replays the load of a1
        movem.l (%sp),%d1/%a2
        lea     8(%sp),%sp
        jmp     MC_NEXT_RETRIG
        .endif
        .endif
        .endif

| ============================================================================
| sw_page -- Detour 0x40031ece (6 bytes: `move.l 0(a0,d0.l*4),d0; bra.s 0x40031ed6`),
| the page resolver's PLAYBACK table load.  d0 = machine, a0 = table, d3 = track,
| d1 = part index, a1 = bank blob; d2-d5 restored by the resolver's epilogue, d0/d1/a0/a1
| scratch (poly.s po_lfopage's contract).  A FLEX track whose assigned FLEX slot holds a
| TB303* sample gets the TB-303 clone (sw_pgdesc); everything else the stock descriptor.
| ============================================================================
sw_page:
        .if     HK_PB_PAGE
        .if     HK_HAS_NEXT_PAGE
        lea     -12(%sp),%sp
        movem.l %d0-%d1/%a0,(%sp)
        .endif
        .else
        .if     HK_MACHINE_ROWS
        .if     MC_HAS_PAGE             | the entry state, for the next machine's resolver
        lea     -12(%sp),%sp
        movem.l %d0-%d1/%a0,(%sp)
        .endif
        .endif
        .endif
        move.l  0(%a0,%d0.l*4),%d0      | displaced: the machine's descriptor
        cmp.l   #FLEX_P,%d0
        .if     HK_PB_PAGE
        .if     HK_HAS_NEXT_PAGE
        bne     .Lpg_not
        .else
        bne     .Lpg_done
        .endif
        .else
        .if     HK_MACHINE_ROWS
        .if     MC_HAS_PAGE
        bne     .Lpg_not                | not FLEX: not ours
        .else
        bne     .Lpg_done
        .endif
        .else
        bne     .Lpg_done
        .endif
        .endif
        move.l  #PART_SIZE,%d2
        muls.l  %d1,%d2
        add.l   %a1,%d2                 | the Part
        move.l  %d0,%d5                 | v7.0: the TB-303 machine's track gets the machine's record
        move.l  %d2,%a0
        adda.l  #PART_OFF,%a0
        move.l  %d3,%d0
        bsr     sw_sig
        tst.l   %d0
        beq     .Lpg_smp
        bsr     sw_mdesc
        bra     .Lpg_done
.Lpg_smp:
.Lpg_stock:
        .if     HK_PB_PAGE
        .if     HK_HAS_NEXT_PAGE
.Lpg_not:
        movem.l (%sp),%d0-%d1/%a0
        lea     12(%sp),%sp
        jmp     HK_NEXT_PAGE
        .endif
        .else
        .if     HK_MACHINE_ROWS
        .if     MC_HAS_PAGE
.Lpg_not:                               | not ours: the next machine's resolver, as its own detour
        movem.l (%sp),%d0-%d1/%a0
        lea     12(%sp),%sp
        jmp     MC_NEXT_PAGE
        .endif
        .endif
        .endif
        move.l  %d5,%d0
.Lpg_done:
        .if     HK_PB_PAGE
        .if     HK_HAS_NEXT_PAGE
        lea     12(%sp),%sp
        .endif
        .else
        .if     HK_MACHINE_ROWS
        .if     MC_HAS_PAGE
        lea     12(%sp),%sp
        .endif
        .endif
        .endif
        jmp     RESOLVER_RET

| ---- sw_fmt_tune: fmt(buf, value), C convention (modules/synth page.s pg_fmt_ptch).  v7.0: TUNE as a
|      note name, raw 64 = C3 (BASE_HZ), a semitone a step: raw 40..88 = C1..C5 ("C1", "C#3", "A4").  The knob,
|      the p-lock display (a trig held) and the page all print through it.  Writes the name itself (no
|      sprintf), returns its length in d0.  Scratch: d0, d1, a0, a1.
sw_fmt_tune:
        move.l  8(%sp),%d0              | raw
        sub.l   #64-36,%d0              | semitones above C0 (C3 = 36)
        bpl     .Lft_lo
        moveq   #0,%d0
.Lft_lo:
        moveq   #95,%d1                 | C0..B7: one octave digit
        cmp.l   %d1,%d0
        ble     .Lft_hi
        move.l  %d1,%d0
.Lft_hi:
        suba.l  %a1,%a1                 | the octave
.Lft_oct:
        moveq   #12,%d1
        cmp.l   %d1,%d0
        blt     .Lft_name
        sub.l   %d1,%d0
        addq.l  #1,%a1
        bra     .Lft_oct
.Lft_name:
        move.l  %a1,%d1
        lea     sw_notes,%a1
        add.l   %d0,%a1
        add.l   %d0,%a1                 | two bytes a name
        move.l  4(%sp),%a0              | buf
        move.b  (%a1)+,(%a0)+
        moveq   #0,%d0
        move.b  (%a1),%d0
        cmp.l   #0x20,%d0               | "C " or "C#"
        beq     .Lft_dig
        move.b  %d0,(%a0)+
.Lft_dig:
        add.l   #0x30,%d1
        move.b  %d1,(%a0)+
        clr.b   (%a0)
        move.l  %a0,%d0
        sub.l   4(%sp),%d0              | the length
        rts

| ============================================================================
| sw_chrom -- Detour 0x4004fc58 (jsr + 2 nops over 10 bytes: `lea (4,a2,a2.l*4),a2;
| mvz.b 0x100b14cf,d0`), the CHROMATIC key handler 0x4004fb94 (track d2, key index a2 =
| 0..24, 12 = TRIG 13) about to make the raw pitch 5 * idx + 4 that the voice is trigged with,
| a held or live-recorded trig's PTCH lock receives and the screen shows.  On a 303 track
| (FLEX, its slot's sample TB303*) the byte is semitones (v6.4): raw = 52 + idx = -12..+12, so
| keys and recorded locks play what they say (the knob and the locks reach +24).  Every other
| track: the stock lea.  The quantizer module's qz_chrom owns the same site: beside it, HOOKS
| overrides qz_chrom's detour and this one, built with HK_CHROM_PITCH, hands every other track
| to qz_chrom (modules/hooks, chrom_pitch).  Scratch: d0, d1, a0, a1 (as qz_chrom).
| ============================================================================
sw_chrom:
        movea.l BANK_PTR,%a0
        mvz.b   PART_IDX,%d0
        move.l  #PART_SIZE,%d1
        muls.l  %d1,%d0
        adda.l  %d0,%a0                 | the Part
        move.l  %a0,%a1
        adda.l  #MACH_OFF,%a1
        mvz.b   (%a1,%d2.l),%d0         | the track's machine
        cmp.l   #1,%d0                  | FLEX
        bne     .Lch_stock
        move.l  %a0,-(%sp)              | v7.0: the TB-303 machine
        adda.l  #PART_OFF,%a0
        move.l  %d2,%d0
        bsr     sw_sig
        move.l  (%sp)+,%a0
        tst.l   %d0
        beq     .Lch_stock
.Lch_303:
        lea     64-12(%a2),%a2          | a 303: raw = 64 + (idx - 12) = 52 + idx (semitones)
        bra     .Lch_out
.Lch_stock:
        .if     HK_CHROM_PITCH          | beside SCALE QUANTIZER / WAVE CF (modules/hooks, chrom_pitch):
        hk_chrom_next                   | every other track is the next one's (SCALE QUANTIZER's has the stock lea in it)
        .else
        move.l  %a2,%d0                 | displaced (as plain arithmetic): raw = 5 * idx + 4
        lsl.l   #2,%d0
        add.l   %a2,%d0
        addq.l  #4,%d0
        move.l  %d0,%a2
        .endif
.Lch_out:
        mvz.b   PART_IDX,%d0            | displaced: the part
        rts


| ---- sw_pword: d0 = PTCH frame word -> d0 = p (Q8 semitones above C3).  Raw 64 = 0; one raw unit a semitone;
|      clamped to P_LO..P_HI (-36..+36).  Clobbers d1.
sw_pword:
        sub.l   #0x4000,%d0
        move.l  #P_LO-P_CENTER,%d1
        cmp.l   %d1,%d0
        bge     .Lpw1
        move.l  %d1,%d0
.Lpw1:
        move.l  #P_HI-P_CENTER,%d1
        cmp.l   %d1,%d0
        ble     .Lpw2
        move.l  %d1,%d0
.Lpw2:
        rts

        .global sw_type                 | HOOKS machine_ui asks it, even alone
        .if     HK_MACHINE_ROWS
        .set    SW_ROW,         MC_ROW          | beside other machines: our place in the chain (modules/hooks)
        .global sw_title, sw_publish
        .else
        .set    SW_ROW,         5               | the machine's row and UI type
        .endif
        .set    SIG_OFF,        0x3c            | Part' + 0x3c + 30*track: 'T', 'B', 1
        .set    SRAM_PART,      0x100a4ece      | the shadow of Part 0's Part' (PB_SHADOW + PART_OFF)
        .set    SRC_CURSOR,     0x460d5c30      | SRC SETUP's selected row
        .set    PB_TABLE,       0x400d5f38      | the PLAYBACK records by UI type (5: stock NEIGHBOR's)
        .set    STOCK_DEFS,     0x400d320c      | FLEX_P + 0x5e: FLEX's twelve defaults
        .set    PAGE2_GAP,      0x1b0           | SETUP bytes - PLAYBACK bytes (0x1da - 0x2a)

        .global sw_machine_name, sw_src_names, sw_name_a, sw_name_b, sw_setup_row, sw_chooser_row
        .global sw_setup_open, sw_chooser_open, sw_tick, sw_main_commit, sw_src_commit, sw_src_commit2
        .global sw_setup_edit6, sw_setup_draw6, sw_validate

| ---- sw_sig: a0 = Part', d0 = track -> d0 = 1 when the track is the TB-303 machine (FLEX, signed),
|      else 0 (flags set).  Clobbers d1.
sw_sig:
        move.l  %a1,-(%sp)
        moveq   #7,%d1
        cmp.l   %d1,%d0
        bhi     .Lsg_no
        moveq   #0,%d1
        move.b  0x22(%a0,%d0.l),%d1
        subq.l  #1,%d1                  | FLEX
        bne     .Lsg_no
        moveq   #30,%d1
        muls.l  %d0,%d1
        move.l  %a0,%a1
        add.l   %d1,%a1
        moveq   #0,%d1
        move.b  SIG_OFF(%a1),%d1
        cmp.l   #0x53,%d1               | 'S'
        bne     .Lsg_no
        move.b  SIG_OFF+1(%a1),%d1
        cmp.l   #0x57,%d1               | 'W'
        bne     .Lsg_no
        move.b  SIG_OFF+2(%a1),%d1
        cmp.l   #1,%d1
        bne     .Lsg_no
        moveq   #1,%d0
        bra     .Lsg_x
.Lsg_no:
        moveq   #0,%d0
.Lsg_x:
        move.l  (%sp)+,%a1
        tst.l   %d0
        rts

| ---- sw_curpart: a0 = the current part's Part', d1 = 1 (0 when the bank pointer is not set: a0 junk).
sw_curpart:
        move.l  BANK_PTR,%d1
        cmp.l   #0x40000000,%d1
        bcs     .Lcp_no
        move.l  %d1,%a0
        adda.l  #PART_OFF,%a0
        mvz.b   PART_IDX,%d1
        and.l   #3,%d1
        move.l  %d0,-(%sp)
        move.l  #PART_SIZE,%d0
        muls.l  %d0,%d1
        add.l   %d1,%a0
        move.l  (%sp)+,%d0
        moveq   #1,%d1
        rts
.Lcp_no:
        moveq   #0,%d1
        rts

| ---- sw_sigcur: d0 = track -> d0 = 1 when it is the TB-303 machine in the current part.  Clobbers d1, a0.
sw_sigcur:
        bsr     sw_curpart
        tst.l   %d1
        bne     sw_sig
        moveq   #0,%d0
        rts

| ---- the limit: SW_MAX signed tracks in a Part.  The number is the scaffold's (OCTA303's and WAVE CF's, whose
|      voices run on the ColdFire at about 9 points of the frame interrupt each), kept so that every machine on the
|      list shares one limit.  SAWWW's own ColdFire cost is about 80 instructions a frame over a plain FLEX track
|      (the port, --frame-profile, 15 Dec 2026: 19,660 against 19,582 of a 63,840 budget); what would bound more
|      voices is the DSP (one note about 142 cycles a sample, three more), not measured past two tracks.
        .if     HK_MACHINE_ROWS
        .set    SW_MAX,         MC_LIMIT        | beside other machines: one limit for all of them (modules/hooks)
        .else
        .set    SW_MAX,         2
        .endif

| ---- sw_anysig: a0 = Part', d0 = track -> d0 = 1 when the track is FLEX and signed by ANY machine on
|      the list (the three signature bytes against mc_sig_table), else 0 (flags set).  Clobbers d1; a0, a1 kept.
|      The limit counts these, so a Part holds SW_MAX machines of every kind together.
        .if     HK_MACHINE_ROWS
sw_anysig:
        lea     -8(%sp),%sp
        movem.l %a0-%a1,(%sp)
        moveq   #7,%d1
        cmp.l   %d1,%d0
        bhi     .Lmca_no
        moveq   #0,%d1
        move.b  0x22(%a0,%d0.l),%d1
        subq.l  #1,%d1                  | FLEX
        bne     .Lmca_no
        moveq   #30,%d1
        muls.l  %d0,%d1
        move.l  %a0,%a1
        add.l   %d1,%a1
        mvz.b   SIG_OFF(%a1),%d0
        lsl.l   #8,%d0
        mvz.b   SIG_OFF+1(%a1),%d1
        or.l    %d1,%d0
        lsl.l   #8,%d0
        mvz.b   SIG_OFF+2(%a1),%d1
        or.l    %d1,%d0                 | d0 = the 24-bit signature
        lea     sw_sigtab,%a0
.Lmca_l:
        move.l  (%a0)+,%d1
        beq     .Lmca_no
        cmp.l   %d1,%d0
        bne     .Lmca_l
        moveq   #1,%d0
        bra     .Lmca_x
.Lmca_no:
        moveq   #0,%d0
.Lmca_x:
        movem.l (%sp),%a0-%a1
        lea     8(%sp),%sp
        tst.l   %d0
        rts
sw_sigtab:
        mc_sig_table
        .macro  SW_ANYSIG
        bsr     sw_anysig
        .endm
        .else
        .macro  SW_ANYSIG
        bsr     sw_sig
        .endm
        .endif

| ---- sw_nsigned: a0 = Part', d0 = a track -> d0 = the signed tracks of the Part other than that one,
|      the larger of the Part now and the Part once CLYPS' waiting loads land (sw_nafter).  Saves all else.
sw_nsigned:
        lea     -8(%sp),%sp
        movem.l %d1-%d2,(%sp)
        move.l  %d0,%d1
        bsr     sw_nnow
        move.l  %d0,%d2
        move.l  %d1,%d0
        bsr     sw_nafter
        cmp.l   %d2,%d0
        bcc     .Lcla_mx                | (unsigned) the Part once they land holds more
        move.l  %d2,%d0
.Lcla_mx:
        movem.l (%sp),%d1-%d2
        lea     8(%sp),%sp
        rts

| ---- sw_nafter: a0 = Part', d0 = a track -> d0 = the machine tracks other than that one once CLYPS'
|      waiting loads land (cl_mc_after, a weak entry: a0 = Part', d0 = a track -> -1 when no waiting load
|      writes the track, 0 when one does and the track will not be a machine, else the signature it lands
|      with, three bytes then 0).  0 without CLYPS, and when a waiting load writes that track: it replaces
|      the pick, and CLYPS keeps the Part it lands in within the limit.  Saves all else.
        .weak   cl_mc_after
sw_nafter:
        lea     -20(%sp),%sp
        movem.l %d1-%d4/%a1,(%sp)
        move.l  %d0,%d3                 | the track
        moveq   #0,%d2
        move.l  #cl_mc_after,%d1
        beq     .Lcla_x                 | no CLYPS
        jsr     cl_mc_after
        moveq   #-1,%d1
        cmp.l   %d1,%d0
        bne     .Lcla_x                 | a load waits for the track itself
        moveq   #7,%d4
.Lcla_l:
        cmp.l   %d3,%d4
        beq     .Lcla_n
        move.l  %d4,%d0
        jsr     cl_mc_after
        moveq   #-1,%d1
        cmp.l   %d1,%d0
        bne     .Lcla_w
        move.l  %d4,%d0                 | no waiting load: the track as it is
        SW_ANYSIG
        bra     .Lcla_a
.Lcla_w:
        bsr     sw_ismach              | the signature a waiting load brings
.Lcla_a:
        add.l   %d0,%d2
.Lcla_n:
        subq.l  #1,%d4
        bpl     .Lcla_l
.Lcla_x:
        move.l  %d2,%d0
        movem.l (%sp),%d1-%d4/%a1
        lea     20(%sp),%sp
        rts

| ---- sw_ismach: d0 = a signature (three bytes, then 0) -> d0 = 1 when the limit counts it (as SW_ANYSIG:
|      every machine on the list beside others, else ours), else 0.  Clobbers d1.
sw_ismach:
        lsr.l   #8,%d0
        beq     .Lism_no
        .if     HK_MACHINE_ROWS
        move.l  %a0,-(%sp)
        lea     sw_sigtab,%a0
.Lism_l:
        move.l  (%a0)+,%d1
        beq     .Lism_n
        cmp.l   %d1,%d0
        bne     .Lism_l
        movea.l (%sp)+,%a0
        moveq   #1,%d0
        rts
.Lism_n:
        movea.l (%sp)+,%a0
        .else
        cmp.l   #0x535701,%d0
        bne     .Lism_no
        moveq   #1,%d0
        rts
        .endif
.Lism_no:
        moveq   #0,%d0
        rts

| ---- sw_nnow: a0 = Part', d0 = a track -> d0 = the signed tracks of the Part now, other than that one.
sw_nnow:
        lea     -16(%sp),%sp
        movem.l %d1-%d4,(%sp)
        move.l  %d0,%d3
        moveq   #0,%d2
        moveq   #7,%d4
.Lnsg_l:
        cmp.l   %d3,%d4
        beq     .Lnsg_n
        move.l  %d4,%d0
        SW_ANYSIG
        add.l   %d0,%d2
.Lnsg_n:
        subq.l  #1,%d4
        bpl     .Lnsg_l
        move.l  %d2,%d0
        movem.l (%sp),%d1-%d4
        lea     16(%sp),%sp
        rts

| ---- sw_admit: a0 = Part', d0 = a track, a1 = a signature's place (3 bytes) -> d0 = 0 when
|      the signature is not SAWWW's, or when the Part's other tracks hold fewer than SW_MAX machines;
|      else the message that refuses it (tst.l done).  Saves all else.  HOOKS' paste guard asks this
|      of every machine before a paste or an undo puts a signed FLEX track into a Part (modules/hooks).
        .global sw_admit
sw_admit:
        move.l  %d1,-(%sp)
        mvz.b   (%a1),%d1
        cmp.l   #0x53,%d1               | 'S'
        bne     .Lad_no
        mvz.b   1(%a1),%d1
        cmp.l   #0x57,%d1               | 'W'
        bne     .Lad_no
        mvz.b   2(%a1),%d1
        cmp.l   #1,%d1
        bne     .Lad_no
        bsr     sw_nsigned
        moveq   #SW_MAX,%d1
        cmp.l   %d1,%d0
        bcs     .Lad_no                 | (unsigned) room for one more
        move.l  #sw_maxmsg,%d0
        bra     .Lad_x
.Lad_no:
        moveq   #0,%d0
.Lad_x:
        move.l  (%sp)+,%d1
        tst.l   %d0
        rts

| ---- sw_sigcur_lim: d0 = track -> d0 = 1 when it is a signed track among the first SW_MAX of the current Part
|      (a project loaded with more has the rest play as plain FLEX).  Clobbers d1, a0.
sw_sigcur_lim:
        move.l  %d0,-(%sp)
        bsr     sw_sigcur
        beq     .Llim_x
        bsr     sw_curpart                      | a0 = Part'
        move.l  (%sp),%d0
        lea     -8(%sp),%sp
        movem.l %d2-%d3,(%sp)
        move.l  %d0,%d3
        moveq   #0,%d2                          | the signed tracks below this one
        subq.l  #1,%d3
        bmi     .Llim_cnt
.Llim_l:
        move.l  %d3,%d0
        SW_ANYSIG
        add.l   %d0,%d2
        subq.l  #1,%d3
        bpl     .Llim_l
.Llim_cnt:
        moveq   #0,%d0
        cmp.l   #SW_MAX,%d2
        bcc     .Llim_no
        moveq   #1,%d0
.Llim_no:
        movem.l (%sp),%d2-%d3
        lea     8(%sp),%sp
.Llim_x:
        addq.l  #4,%sp
        tst.l   %d0
        rts

| ---- sw_type (ANALOG BD's ab_type): d0 = a machine byte, a0 = where it was read -> d0 = SW_ROW when
|      the byte is the current part's track machine byte (Part' + 0x22 + track) of a signed track,
|      else d0 unchanged.  Everything else kept.
sw_type:
        lea     -12(%sp),%sp
        movem.l %d1/%a0-%a1,(%sp)
        moveq   #1,%d1
        cmp.l   %d1,%d0
        bne     .Lty_x
        move.l  %a0,%a1
        bsr     sw_curpart
        tst.l   %d1
        beq     .Lty_1
        move.l  %a1,%d1
        sub.l   %a0,%d1
        sub.l   #0x22,%d1               | the track, if a1 is a machine byte
        cmp.l   #7,%d1
        bhi     .Lty_1
        move.l  %d1,%d0
        bsr     sw_sig
        beq     .Lty_1
        .if     SW_CLIENT
        move.l  sw_mc_row,%d0           | a MACHINES client: its row is MACHINES's word, never a constant
        .else
        moveq   #SW_ROW,%d0
        .endif
        bra     .Lty_x
.Lty_1:
        moveq   #1,%d0
.Lty_x:
        movem.l (%sp),%d1/%a0-%a1
        lea     12(%sp),%sp
        .if     HK_MACHINE_ROWS
        .if     MC_HAS_TYPE
        cmp.l   #SW_ROW,%d0
        beq     .Lty_rts
        jmp     MC_NEXT_TYPE            | not ours: the next machine's (it keeps all but d0)
.Lty_rts:
        .endif
        .endif
        rts

| ---- sw_sigwrite (ab_sig_write): a0 = Part' (in the bank blob), d0 = track, d1 = 1 sign / 0 unsign,
|      in the Part and its shadow.  Signing an unsigned copy writes the machine's twelve defaults
|      (sw_mdefs) into its FLEX PLAYBACK and SETUP bytes; unsigning a signed copy clears the signature and
|      writes FLEX's twelve defaults (the FLEX descriptor's) there.  Either change also gives the track
|      the stock new-track AMP, AMP SETUP, LFO and LFO SETUP (sw_trkinit, modules/machines/trkinit.inc),
|      as CX OSC's machine change does: no machine inherits the last one's parameters; signing then seeds
|      the machine's own ATK / HOLD / REL.  FX1 / FX2 and the locks are kept.  A signed track of the
|      current part gets its twelve bytes and the AMP seeds into the live lane too.  Everything kept.
        .global sw_sigwrite                   | HOOKS' SRC page paste (paste_guard) calls it too
sw_sigwrite:
        lea     -24(%sp),%sp
        movem.l %d0-%d3/%a0-%a1,(%sp)
        tst.l   %d1
        beq     .LXX_ok                 | unsigning is never refused
        bsr     sw_nsigned              | signing: a third machine in the Part is refused (the callers store FLEX)
        cmp.l   #SW_MAX,%d0
        bcs     .LXX_ok
        pea     0x30
        pea     sw_maxmsg
        jsr     NOTIFY
        addq.l  #8,%sp
        movem.l (%sp),%d0-%d3/%a0-%a1
        lea     24(%sp),%sp
        rts
.LXX_ok:
        move.l  (%sp),%d0
        moveq   #30,%d2
        muls.l  %d2,%d0
        move.l  %a0,%a1
        add.l   %d0,%a1
        lea     SIG_OFF(%a1),%a1
        bsr     .LXX_one
        move.l  %d0,%d3                 | 1: the Part's copy changed machine
        move.l  %a1,%d2                 | the shadow: Part' - BANK - PART_OFF + SRAM_PART
        sub.l   BANK_PTR,%d2
        sub.l   #PART_OFF,%d2
        add.l   #SRAM_PART,%d2
        move.l  %d2,%a1
        bsr     .LXX_one
        tst.l   %d3
        beq     .LXX_lane
        move.l  16(%sp),%a0             | Part'
        move.l  (%sp),%d0               | the track
        bsr     sw_trkinit
        tst.l   %d1
        beq     .LXX_lane
        moveq   #24,%d2                 | signed: the machine's ATK / HOLD / REL, in the Part and its shadow
        muls.l  %d0,%d2
        lea     AMP_PAGE(%a0),%a0
        adda.l  %d2,%a0
        move.l  %a0,%d2
        sub.l   BANK_PTR,%d2
        sub.l   #PART_OFF,%d2
        add.l   #SRAM_PART,%d2
        move.l  %d2,%a1
        moveq   #AMP_ATK,%d2
        move.b  %d2,(%a0)
        move.b  %d2,(%a1)
        moveq   #AMP_HOLD,%d2
        move.b  %d2,1(%a0)
        move.b  %d2,1(%a1)
        moveq   #AMP_REL,%d2
        move.b  %d2,2(%a0)
        move.b  %d2,2(%a1)
.LXX_lane:
        tst.l   %d1                     | signed, in the current part: the live lane now, as the Part
        beq     .LXX_done               | (the frame builder refreshes it only at the next trig or edit)
        move.l  16(%sp),%a1             | Part'
        bsr     sw_curpart
        tst.l   %d1
        beq     .LXX_done
        cmp.l   %a0,%a1
        bne     .LXX_done
        move.l  (%sp),%d0               | the track
        moveq   #CV_STRIDE,%d2
        muls.l  %d0,%d2
        lea     CURVALS,%a0
        add.l   %d2,%a0
        moveq   #30,%d2
        muls.l  %d0,%d2
        add.l   %d2,%a1
        lea     0x30(%a1),%a1           | the FLEX PLAYBACK bytes
        moveq   #6,%d0
.LXX_l:
        move.b  PAGE2_GAP(%a1),%d2
        move.b  %d2,LANE_SETUP(%a0)
        move.b  (%a1)+,%d2
        move.b  %d2,(%a0)+
        subq.l  #1,%d0
        bne     .LXX_l
        move.l  16(%sp),%a1             | Part': the AMP bytes (seeded above, or the author's) into the lane's slots 12..14
        move.l  (%sp),%d0
        moveq   #24,%d2
        muls.l  %d0,%d2
        lea     AMP_PAGE(%a1),%a1
        adda.l  %d2,%a1
        move.b  (%a1),%d2
        move.b  %d2,6(%a0)
        move.b  1(%a1),%d2
        move.b  %d2,7(%a0)
        move.b  2(%a1),%d2
        move.b  %d2,8(%a0)
        lsl.l   #6,%d0                  | ... and their value words (byte << 8)
        add.l   #TI_CV_WORDS+24,%d0
        move.l  %d0,%a0
        moveq   #0,%d2
        move.b  (%a1),%d2
        lsl.l   #8,%d2
        move.w  %d2,(%a0)
        moveq   #0,%d2
        move.b  1(%a1),%d2
        lsl.l   #8,%d2
        move.w  %d2,2(%a0)
        moveq   #0,%d2
        move.b  2(%a1),%d2
        lsl.l   #8,%d2
        move.w  %d2,4(%a0)
.LXX_done:
        movem.l (%sp),%d0-%d3/%a0-%a1
        lea     24(%sp),%sp
        rts
.LXX_one:                               | a1 = a copy's signature -> d0 = 1 when it changed; clobbers d2, a0
        moveq   #0,%d0                  | d0 = 1: this copy is signed
        moveq   #0,%d2
        move.b  (%a1),%d2
        cmp.l   #0x53,%d2
        bne     .LXX_s
        move.b  1(%a1),%d2
        cmp.l   #0x57,%d2
        bne     .LXX_s
        move.b  2(%a1),%d2
        cmp.l   #1,%d2
        bne     .LXX_s
        moveq   #1,%d0
.LXX_s:
        tst.l   %d1
        beq     .LXX_clr
        tst.l   %d0
        bne     .LXX_same                  | signed already: the author's knobs stand
        lea     sw_mdefs,%a0
        bsr     .LXX_12
        moveq   #0x53,%d2
        move.b  %d2,(%a1)
        moveq   #0x57,%d2
        move.b  %d2,1(%a1)
        moveq   #1,%d2
        move.b  %d2,2(%a1)
        moveq   #1,%d0
        rts
.LXX_clr:
        tst.l   %d0
        beq     .LXX_x                  | not ours: nothing written (d0 0)
        clr.b   (%a1)
        clr.b   1(%a1)
        clr.b   2(%a1)
        lea     STOCK_DEFS,%a0          | leaving the machine: FLEX's own twelve defaults, as a FLEX
        bsr     .LXX_12                 |   chosen afresh, so FLEX never reads our knobs as its own
        moveq   #1,%d0
        rts
.LXX_same:
        moveq   #0,%d0
.LXX_x:
        rts
.LXX_12:                                | a0 = twelve bytes (PLAYBACK, SETUP), a1 = the signature -> the FLEX
        lea     -12(%a1),%a1            |   PLAYBACK and SETUP bytes written; a1 kept; clobbers d0, d2, a0
        moveq   #6,%d0
.LXX_d:
        move.b  6(%a0),%d2
        move.b  %d2,PAGE2_GAP(%a1)      | SETUP
        move.b  (%a0)+,%d2
        move.b  %d2,(%a1)+              | PLAYBACK
        subq.l  #1,%d0
        bne     .LXX_d
        lea     6(%a1),%a1
        rts

| ---- sw_trkinit: a0 = Part', d0 = track -> the stock new-track AMP, AMP SETUP, LFO and LFO SETUP, and the
|      live lane (modules/machines/trkinit.inc).  Preserves every register.
        TRKINIT sw_trkinit

| ---- sw_mdesc: d0 = the machine's record (built once).  Clobbers d0, d1, a0, a1.
sw_mdesc:
        lea     FLEX_P,%a0
        lea     sw_mover,%a1
        moveq   #1,%d1
        bra     sw_clone

        .if     SW_CLIENT
| ---- SAWWW as a MACHINES client (modules/machines): MACHINES holds the machine list, SRC SETUP, the Part
|      validator, LFO PMTR names and the pages; SAWWW keeps its engine's sites (the CHROMATIC keys, the
|      START's command byte, the renderer, and the DSP source seam).
        .global sw_mc_page, sw_mc_sign, sw_mc_defaults
        .set    sw_mc_defaults, sw_mdefs
sw_mc_page:
        bra     sw_mdesc
sw_mc_sign:
        move.l  4(%sp),%a1              | Part'
        move.l  8(%sp),%d0              | the track
        moveq   #24,%d1
        muls.l  %d0,%d1
        lea     AMP_PAGE(%a1),%a0
        adda.l  %d1,%a0
        moveq   #AMP_ATK,%d1
        move.b  %d1,(%a0)
        moveq   #AMP_HOLD,%d1
        move.b  %d1,1(%a0)
        moveq   #AMP_REL,%d1
        move.b  %d1,2(%a0)
        move.l  %d0,-(%sp)
        bsr     sw_curpart              | a0 = the playing Part', d1 = 0 when no bank
        move.l  (%sp)+,%d0
        tst.l   %d1
        beq     .Lms_x
        cmp.l   %a0,%a1
        bne     .Lms_x                  | the battery copy, or another Part: no lane
        moveq   #CV_STRIDE,%d1
        muls.l  %d0,%d1
        lea     CURVALS+12,%a0          | the lane's AMP slots 12..14
        adda.l  %d1,%a0
        lsl.l   #6,%d0
        add.l   #TI_CV_WORDS+24,%d0     | ... and their value words (byte << 8)
        move.l  %d0,%a1
        moveq   #AMP_ATK,%d1
        move.b  %d1,(%a0)
        lsl.l   #8,%d1
        move.w  %d1,(%a1)
        moveq   #AMP_HOLD,%d1
        move.b  %d1,1(%a0)
        lsl.l   #8,%d1
        move.w  %d1,2(%a1)
        moveq   #AMP_REL,%d1
        move.b  %d1,2(%a0)
        lsl.l   #8,%d1
        move.w  %d1,4(%a1)
.Lms_x:
        rts
        .endif

| sw_lfo_name -- Detour 0x4003bff0 (`mvs.b (a0),d0; lea 0x400d5f38,a0`, 8 bytes) in the LFO PMTR
| formatter 0x4003bf64 (octa303.s o3_lfo_name, copied): for a PLAYBACK destination the formatter takes the
| track's machine (a0 = Part + 0x8eda2 + track, d1 = the track) and indexes PB_TABLE, so a SAWWW track
| (stored FLEX) drew FLEX's PTCH STRT LEN RATE RTRG RTIM.  On a signed track the machine's record goes
| to a2 (TUNE DETN MIX CHRD HPF) and the formatter resumes after its own lookup, 0x4003c058; every other
| track: the next machine's routine when there is one, else the displaced lea and 0x4003c054.  The
| formatter keeps d1, d2 and a4 across here; scratch d0, d3, a0, a1 (as o3_lfo_name uses them).
        .global sw_lfo_name
sw_lfo_name:
        move.l  %a0,-(%sp)              | entry a0 (machine byte) for the next machine
        mvs.b   (%a0),%d0               | displaced: the machine
        moveq   #1,%d3
        cmp.l   %d3,%d0                 | FLEX
        bne     .Lsl_other
        move.l  %d1,-(%sp)
        suba.l  %d1,%a0
        suba.l  #0x22,%a0               | Part' (Part + 0x8ed80)
        move.l  %d1,%d0
        bsr     sw_sig                  | (clobbers d1)
        beq     .Lsl_flex
        bsr     sw_mdesc                | d0 = the machine's record (keeps d2, a2, a3)
        move.l  (%sp)+,%d1
        addq.l  #4,%sp                  | drop entry a0
        movea.l %d0,%a2
        jmp     0x4003c058
.Lsl_flex:
        move.l  (%sp)+,%d1
.Lsl_other:
        move.l  (%sp)+,%a0              | restore entry a0
        .if     HK_MACHINE_ROWS
        .if     MC_HAS_LFO_NAME
        jmp     MC_NEXT_LFO_NAME
        .endif
        .endif
        mvs.b   (%a0),%d0               | machine again (sw_sig clobbered d0 on a FLEX miss)
        lea     PB_TABLE,%a0            | displaced
        jmp     0x4003c054

| ---- the hooks (ANALOG BD's, the same sites and contracts) ---------------------------------------
| sw_machine_name -- Detour 0x400334d8 (`move.l d2,-(sp); move.l 8(sp),d1`): name(row) -> d0.
sw_machine_name:
        move.l  4(%sp),%d0
        cmp.l   #SW_ROW,%d0
        beq     .Lmn_303
        .if     HK_MACHINE_ROWS
        .if     MC_HAS_NAME
        jmp     MC_NEXT_NAME            | not our row: the next machine's
        .endif
        .endif
        move.l  %d2,-(%sp)
        move.l  8(%sp),%d1
        jmp     0x400334de
.Lmn_303:
        lea     sw_title,%a0
        move.l  %a0,%d0
        rts

| sw_src_names -- the lea at 0x4003c928: SRC SETUP's names, six rows.
        .align  4
sw_src_names:
        .long   0x400b3eac, 0x400b3e98, 0x400b7c67, 0x400b5413, 0x400b7a63, sw_title
        .if     HK_MACHINE_ROWS
        mc_names_tail                   | the other machines' names, in row order
        .endif

| sw_name_a / sw_name_b -- Detours 0x4003d718 / 0x4004c36a (`lea 0x400a78c8,a0`; then d1 = name[d0]).
sw_name_a:
        bsr     sw_name_pick
        jmp     0x4003d722
sw_name_b:
        bsr     sw_name_pick
        jmp     0x4004c374
sw_name_pick:
        bsr     sw_type
        lea     sw_src_names,%a0
        move.l  (%a0,%d0.l*4),%d1
        rts


| sw_setup_row -- Detour 0x4003c980 (`mvs.b (a0),d0; lea 24(sp),sp`): the row SRC SETUP highlights.
sw_setup_row:
        mvs.b   (%a0),%d0
        lea     24(%sp),%sp
        bsr     sw_type
        jmp     0x4003c986

| sw_chooser_row -- Detour 0x400786c8 (`mvs.b (a0),d0; cmp.l d0,d2; bne 0x400786fc`).
sw_chooser_row:
        mvs.b   (%a0),%d0
        bsr     sw_type
        cmp.l   %d0,%d2
        bne     .Lcr_no
        jmp     0x400786ce
.Lcr_no:
        jmp     0x400786fc

| sw_setup_open -- Detour 0x400585dc (`move.b (a0),d3; mvs.b d3,d4; pea 0x400bb704`).
sw_setup_open:
        move.b  (%a0),%d3
        move.l  %d0,-(%sp)
        mvs.b   %d3,%d0
        bsr     sw_type
        move.l  %d0,%d3
        move.l  (%sp)+,%d0
        mvs.b   %d3,%d4
        pea     0x400bb704
        jmp     0x400585e6

| sw_chooser_open -- Detour 0x40078886 (`mvs.b (a0),d0; move.l d0,-(sp); pea 0x460e7386`).
sw_chooser_open:
        mvs.b   (%a0),%d0
        bsr     sw_type
        move.l  %d0,-(%sp)
        pea     0x460e7386
        jmp     0x40078890

| sw_tick -- Detour 0x4005221e (`jsr 0x4005213c; jsr 0x4007e940`): publish the machine's record as UI
| type 5's (the SETUP editor and drawer index PB_TABLE by the type sw_type returns).
sw_tick:
        jsr     0x4005213c
        jsr     0x4007e940
        bsr     sw_mdesc
        move.l  %d0,PB_TABLE+4*SW_ROW
        .if     HK_MACHINE_ROWS
        mc_publish                      | each other machine's record as its row's type
        .endif
        jmp     0x40052228
        .if     HK_MACHINE_ROWS
| sw_publish -- the same record from ANALOG BD's tick hook (ab_tick_hook), which owns the site.
sw_publish:
        bsr     sw_mdesc
        move.l  %d0,PB_TABLE+4*SW_ROW
        rts
        .endif

| sw_main_commit -- Detour 0x4007981c (`mvs.b (a0),d3; move.b d4,(a0); add.l d1,d0`): the machine list's
| commit, a1 = bank, d0 = part * PART_SIZE, d1 = track, d4 = the row.  Row 5 signs the track and stores FLEX.
sw_main_commit:
        lea     -12(%sp),%sp
        movem.l %d0-%d1/%a0,(%sp)
        movea.l %a1,%a0
        adda.l  %d0,%a0
        adda.l  #PART_OFF,%a0
        move.l  %d1,%d0
        moveq   #0,%d1
        cmp.l   #SW_ROW,%d4
        bne     .Lmc_w
        moveq   #1,%d1
        moveq   #1,%d4                  | FLEX
.Lmc_w:
        bsr     sw_sigwrite
        .if     HK_MACHINE_ROWS
        .if     MC_HAS_MAIN_COMMIT
        tst.l   %d1                     | 0: not our row (sw_sigwrite keeps d1)
        bne     .Lmc_ours
        movem.l (%sp),%d0-%d1/%a0
        lea     12(%sp),%sp
        jmp     MC_NEXT_MAIN_COMMIT     | the next machine signs its row; the last stores stock's
.Lmc_ours:
        .endif
        .endif
        movem.l (%sp),%d0-%d1/%a0
        lea     12(%sp),%sp
        mvs.b   (%a0),%d3
        move.b  %d4,(%a0)
        add.l   %d1,%d0
        jmp     0x40079822

| sw_src_commit / 2 -- Detours 0x4005a616 / 0x4005a850 (`move.l SRC_CURSOR,d1`, then `move.b d1,(a0)`):
| SRC SETUP's two commits, a1 = bank, d0 = part * PART_SIZE, d2 = track.
sw_src_commit:
        pea     0x4005a61c
        bra     .Lsrc
sw_src_commit2:
        pea     0x4005a856
.Lsrc:
        move.l  SRC_CURSOR,%d1
        lea     -12(%sp),%sp
        movem.l %d0/%d2/%a0,(%sp)
        movea.l %a1,%a0
        adda.l  %d0,%a0
        adda.l  #PART_OFF,%a0
        move.l  %d2,%d0
        cmp.l   #SW_ROW,%d1
        bne     .Lsrc_o
        moveq   #1,%d1
        bsr     sw_sigwrite
        moveq   #1,%d1                  | FLEX
        bra     .Lsrc_go
.Lsrc_o:
        move.l  %d1,-(%sp)
        moveq   #0,%d1
        bsr     sw_sigwrite
        move.l  (%sp)+,%d1
        .if     HK_MACHINE_ROWS
        .if     MC_HAS_SRC_COMMIT
        movem.l (%sp),%d0/%d2/%a0
        lea     12(%sp),%sp
        move.l  (%sp)+,%d1              | our continuation: the next machine's commit pushes its own
        cmp.l   #0x4005a61c,%d1
        bne     .Lsrc_n2
        jmp     MC_NEXT_SRC_COMMIT
.Lsrc_n2:
        jmp     MC_NEXT_SRC_COMMIT2
        .endif
        .endif
.Lsrc_go:
        movem.l (%sp),%d0/%d2/%a0
        lea     12(%sp),%sp
        rts

| sw_setup_edit6 / sw_setup_draw6 -- Detours 0x4003a52e / 0x4003cd98 (6 * machine): SETUP's editor and
| drawer address the machine's bytes as FLEX's (Part' + 0x1da + 6 * 1 + 30 * track).
sw_setup_edit6:
        .if     HK_MACHINE_ROWS
        cmp.l   #5,%d2                  | any machine's row (ours and the others'): FLEX's bytes
        bcs     .Le6
        cmp.l   #MC_ROWS_END,%d2
        bcc     .Le6
        moveq   #1,%d2
        .else
        cmp.l   #SW_ROW,%d2
        bne     .Le6
        moveq   #1,%d2
        .endif
.Le6:
        move.l  %d2,%d0
        lsl.l   #3,%d0
        add.l   %d2,%d2
        sub.l   %d2,%d0
        jmp     0x4003a536
sw_setup_draw6:
        .if     HK_MACHINE_ROWS
        cmp.l   #5,%d6
        bcs     .Ld6
        cmp.l   #MC_ROWS_END,%d6
        bcc     .Ld6
        moveq   #1,%d6
        .else
        cmp.l   #SW_ROW,%d6
        bne     .Ld6
        moveq   #1,%d6
        .endif
.Ld6:
        move.l  %d6,%d7
        lsl.l   #3,%d7
        add.l   %d6,%d6
        sub.l   %d6,%d7
        jmp     0x4003cda0

| sw_validate -- Detour 0x40002318 (the Part validator's entry, `lea -96(sp),sp; movem.l ...`),
| validate(Part'): the stock validator sees FLEX's defaults in each signed track's twelve PLAYBACK and
| SETUP bytes (FINE SLID DRIV are 0..127 where FLEX's LEN RATE TSTR clamp to 0..3); ours are restored.
sw_validate:
        lea     -112(%sp),%sp           | 96: the saved bytes (12 a track), 16: d2, d3, a2, a3
        movem.l %d2-%d3/%a2-%a3,96(%sp)
        move.l  116(%sp),%a2            | Part'
        moveq   #0,%d3                  | the signed tracks' mask
        moveq   #0,%d2
.Lv_t:
        move.l  %d2,%d0
        move.l  %a2,%a0
        bsr     sw_sig
        beq     .Lv_n
        .if     HK_MACHINE_ROWS
        bsr     sw_vcount               | the limit: every machine's tracks below this one (d0 = their count)
        .else
        move.l  %d3,%d1                 | the limit: d3 holds the signed tracks kept so far, all below this one
        moveq   #0,%d0
.Lv_pc:
        lsr.l   #1,%d1
        bcc     .Lv_nc
        addq.l  #1,%d0
.Lv_nc:
        tst.l   %d1
        bne     .Lv_pc
        .endif
        cmp.l   #SW_MAX,%d0
        bcs     .Lv_keep
        moveq   #30,%d0                 | a third signed track (a loaded project): unsign it, the stock
        muls.l  %d2,%d0                 | validator then clamps its bytes as FLEX's
        lea     SIG_OFF(%a2),%a1
        adda.l  %d0,%a1
        clr.b   (%a1)+
        clr.b   (%a1)+
        clr.b   (%a1)
        bra     .Lv_n
.Lv_keep:
        moveq   #1,%d0
        lsl.l   %d2,%d0
        or.l    %d0,%d3
        bsr     sw_vptr                 | a0 = the PLAYBACK bytes, a1 = the save slot
        lea     STOCK_DEFS,%a3
        moveq   #6,%d1
.Lv_s:
        move.b  (%a0),%d0
        move.b  %d0,(%a1)
        move.b  PAGE2_GAP(%a0),%d0
        move.b  %d0,6(%a1)
        move.b  (%a3),%d0
        move.b  %d0,(%a0)
        move.b  6(%a3),%d0
        move.b  %d0,PAGE2_GAP(%a0)
        addq.l  #1,%a0
        addq.l  #1,%a1
        addq.l  #1,%a3
        subq.l  #1,%d1
        bne     .Lv_s
.Lv_n:
        addq.l  #1,%d2
        moveq   #8,%d0
        cmp.l   %d0,%d2
        blt     .Lv_t
        move.l  %a2,-(%sp)
        jsr     sw_stock_validate
        addq.l  #4,%sp
        move.l  %d0,%a3                 | the validator's result
        moveq   #0,%d2
.Lv_r:
        btst    %d2,%d3
        beq     .Lv_rn
        bsr     sw_vptr
        moveq   #6,%d1
.Lv_rr:
        move.b  (%a1),%d0
        move.b  %d0,(%a0)
        move.b  6(%a1),%d0
        move.b  %d0,PAGE2_GAP(%a0)
        addq.l  #1,%a0
        addq.l  #1,%a1
        subq.l  #1,%d1
        bne     .Lv_rr
.Lv_rn:
        addq.l  #1,%d2
        moveq   #8,%d1
        cmp.l   %d1,%d2
        blt     .Lv_r
        move.l  %a3,%d0
        movem.l 96(%sp),%d2-%d3/%a2-%a3
        lea     112(%sp),%sp
        rts
sw_vptr:                                | d2 = track, a2 = Part' -> a0 = Part' + 0x30 + 30*track, a1 = 4 + sp + 12*track
        moveq   #30,%d0
        muls.l  %d2,%d0
        lea     0x30(%a2),%a0
        add.l   %d0,%a0
        moveq   #12,%d0
        muls.l  %d2,%d0
        lea     4(%sp),%a1
        add.l   %d0,%a1
        rts
        .if     HK_MACHINE_ROWS
| ---- sw_vcount: d2 = track, a2 = Part' -> d0 = the tracks below d2 signed by any machine.  Saves all else.
|      (sw_validate's limit: one count for every kind of machine; an own track past it was unsigned in place.)
sw_vcount:
        lea     -12(%sp),%sp
        movem.l %d2-%d3/%a0,(%sp)
        moveq   #0,%d3
        subq.l  #1,%d2
        bmi     .Lvcn_x
.Lvcn_l:
        move.l  %d2,%d0
        move.l  %a2,%a0
        bsr     sw_anysig
        add.l   %d0,%d3
        subq.l  #1,%d2
        bpl     .Lvcn_l
.Lvcn_x:
        move.l  %d3,%d0
        movem.l (%sp),%d2-%d3/%a0
        lea     12(%sp),%sp
        rts
        .endif
sw_stock_validate:
        .if     HK_MACHINE_ROWS
        .if     MC_HAS_VALIDATE
        jmp     MC_NEXT_VALIDATE        | the next machine's tracks, then stock
        .endif
        .endif
        lea     -96(%sp),%sp
        movem.l %d2-%d7/%a2-%a6,(%sp)
        jmp     0x40002320
| sw_pgdesc / sw_lfodesc (a1 = override list) -> d0 = the TB-303 PLAYBACK / LFO descriptor:
| a RAM clone of the stock record (built once, from the user's own ROM) with the listed
| fields replaced.  Called inside the page resolver: may clobber d0/d1/a0/a1 only.
| ============================================================================
sw_pgdesc:
        lea     FLEX_P,%a0
        moveq   #0,%d1
sw_clone:                               | a0 = stock record, a1 = list, d1 = 0 PLAYBACK / 1 LFO
        lea     -12(%sp),%sp
        movem.l %d2/%a2-%a3,(%sp)
        move.l  %d1,%d2
        move.l  #SW_DLEN,%d0            | v7.0: record d2 of sw_desc (0 the PLAYBACK clone, 1 the machine)
        muls.l  %d2,%d0
        lea     sw_desc,%a2
        add.l   %d0,%a2
        lea     sw_built,%a3
        tst.b   (%a3,%d2.l)
        bne     .Lclhave
        move.l  %a2,%a3
        move.l  #FLEX_DESC_LEN,%d1      | (both records are 0x192 bytes)
.Lclcp:
        move.b  (%a0)+,(%a3)+
        subq.l  #1,%d1
        bne     .Lclcp
.Lclpatch:
        mvs.w   (%a1)+,%d0
        bmi     .Lclbuilt
        mvz.w   (%a1)+,%d1
        move.l  (%a1)+,%a0
        tst.l   %d1
        beq     .Lclpatch
        move.l  %a2,%a3
        add.l   %d0,%a3
.Lclb:
        move.b  (%a0)+,(%a3)+
        subq.l  #1,%d1
        bne     .Lclb
        bra     .Lclpatch
.Lclbuilt:
        lea     sw_built,%a3
        moveq   #1,%d0
        move.b  %d0,(%a3,%d2.l)
.Lclhave:
        move.l  %a2,%d0
        movem.l (%sp),%d2/%a2-%a3
        lea     12(%sp),%sp
        rts


| ---- the page clone's fields (octa303.s sw_over): TUNE FRAM CHRD VOIC ATK REL, P+0x16 + 6 * slot names,
|      defaults P+0x5f (slots 1..5), minimums P+0x6a and counts P+0x9a (longs), formatters P+0xca, knob
|      handlers P+0x12a (0: one raw a detent).  TUNE is semitones: raw 40..88 = -24..+24, 64 = C3.
        .align  4
sw_mover:
        .short  0x009, 9
        .long   sw_title
        .short  0x016, 36
        .long   sw_names
        .short  0x05f, 5
        .long   sw_defaults
        .short  0x06a, 24
        .long   sw_mins
        .short  0x09a, 24
        .long   sw_cnts
        .short  0x0ca, 24
        .long   sw_fmts
        .short  0x12a, 24
        .long   sw_zero6
        .short  0x03a, 36                       | SETUP's names
        .long   sw_snames
        .short  0x064, 6                        | defaults
        .long   sw_mdefs+6
        .short  0x082, 24                       | minimums
        .long   sw_zero6
        .short  0x0b2, 24                       | counts
        .long   sw_scnt
        .short  0x0e2, 24                       | formatters
        .long   sw_sfmts
        .short  0x112, 24                       | no list handlers
        .long   sw_zero6
        .short  0x142, 24
        .long   sw_zero6
        .short  0x18a, 8                        | slot flags: SETUP's six plain, PLAYBACK's as FLEX's
        .long   sw_mflags
        .short  -1, 0
        .long   0
sw_scnt:                                | SETUP: GLID OCT VIB VSPD PENV FTYP
        .long   128, 5, 128, 128, 128, 2
sw_sfmts:
        .long   FMT_PLAIN, sw_fmt_oct, FMT_PLAIN, FMT_PLAIN, sw_fmt_penv, sw_fmt_ftyp
sw_mflags:
        .long   0x00001111, 0x11111111          | P+0x18a (p8-p11), P+0x18e (p0-p7), a nibble each: all twelve knobs drawn
                                                | and staged (PARAM_PAGES.md 3b), no link brackets (FLEX's STRT/LEN, RTRG/RTIM)
sw_snames:
        .ascii  "GLID"
        .byte   0, 0
        .ascii  "OCT"
        .byte   0, 0, 0
        .ascii  "VIB"
        .byte   0, 0, 0
        .ascii  "VSPD"
        .byte   0, 0
        .ascii  "PENV"
        .byte   0, 0
        .ascii  "FTYP"
        .byte   0, 0
sw_loct:
        .asciz  "-2"
        .fill   3, 1, 0
        .asciz  "-1"
        .fill   3, 1, 0
        .asciz  "0"
        .fill   4, 1, 0
        .asciz  "+1"
        .fill   3, 1, 0
        .asciz  "+2"
        .fill   3, 1, 0
sw_lftyp:
        .asciz  "HP"
        .fill   3, 1, 0
        .asciz  "LP"
        .fill   3, 1, 0
sw_mins:
        .long   64 + TUNE_LO, 0, 0, 0, 0, 0
sw_cnts:                                | TUNE DETN MIX CHRD FILT SPRD
        .long   TUNE_HI - TUNE_LO + 1, 128, 128, 16, 128, 128
sw_zero6:
        .long   0, 0, 0, 0, 0, 0
sw_fmts:
        .long   sw_fmt_tune, FMT_PLAIN, FMT_PLAIN, sw_fmt_chrd, FMT_PLAIN, FMT_PLAIN
sw_title:
        .ascii  "SAWWW"
        .byte   0, 0, 0, 0
sw_names:
        .ascii  "TUNE"
        .byte   0, 0
        .ascii  "DETN"
        .byte   0, 0
        .ascii  "MIX"
        .byte   0, 0, 0
        .ascii  "CHRD"
        .byte   0, 0
        .ascii  "FILT"
        .byte   0, 0
        .ascii  "SPRD"
        .byte   0, 0
sw_defaults:                            | DETN MIX CHRD FILT SPRD: a classic super saw, one note, the high-pass on it
        .byte   50, 100, 0, 64, 0
sw_mdefs:                               | a new SAWWW track: PLAYBACK (TUNE 64 = C3, SPRD 0 = none), SETUP (OCT 2 = 0, PENV 64 = none)
        .byte   64, 50, 100, 0, 64, 0
        .byte   0, 2, 0, 64, 64, 0

        .align  4
| ---- sw_fmt_chrd / sw_fmt_voic: fmt(buf, value) -> length, C convention (octa303.s sw_fmt_tune)
sw_fmt_chrd:
        move.l  8(%sp),%d0
        moveq   #15,%d1
        cmp.l   %d1,%d0
        bls     .Lfc_o
        move.l  %d1,%d0
.Lfc_o:
        lsl.l   #3,%d0                  | eight bytes a name
        lea     sw_chords,%a1
        add.l   %d0,%a1
        move.l  4(%sp),%a0              | buf
        moveq   #0,%d1
.Lfc_c:
        move.b  (%a1)+,%d0
        beq     .Lfc_d
        move.b  %d0,(%a0)+
        addq.l  #1,%d1
        bra     .Lfc_c
.Lfc_d:
        clr.b   (%a0)
        move.l  %d1,%d0
        rts
sw_fmt_voic:
        move.l  8(%sp),%d0
        moveq   #3,%d1
        cmp.l   %d1,%d0
        bls     .Lfv_o
        move.l  %d1,%d0
.Lfv_o:
        move.l  4(%sp),%a0
        addq.l  #1,%d0
        add.l   #0x30,%d0
        move.b  %d0,(%a0)+
        clr.b   (%a0)
        moveq   #1,%d0
        rts

sw_fmt_oct:
        lea     sw_loct,%a1
        moveq   #4,%d1
        bra     sw_fmt_lbl
sw_fmt_ftyp:
        lea     sw_lftyp,%a1
        moveq   #1,%d1
        bra     sw_fmt_lbl
| sw_fmt_penv: a centred knob, value - 64 through the stock "%d" formatter (PENV: 0 = none)
sw_fmt_penv:
        moveq   #64,%d0
        sub.l   %d0,8(%sp)
        jmp     FMT_PLAIN
sw_fmt_lbl:                             | a1 = labels, 6 bytes each, d1 = the last
        move.l  8(%sp),%d0
        bpl     .Lfl_1
        moveq   #0,%d0
.Lfl_1:
        cmp.l   %d1,%d0
        ble     .Lfl_2
        move.l  %d1,%d0
.Lfl_2:
        moveq   #6,%d1
        muls.l  %d1,%d0
        add.l   %d0,%a1
        move.l  4(%sp),%a0
        moveq   #0,%d0
.Lfl_3:
        move.b  (%a1)+,%d1
        move.b  %d1,(%a0)+
        beq     .Lfl_4
        addq.l  #1,%d0
        bra     .Lfl_3
.Lfl_4:
        rts
        .align  4
sw_notes:                               | sw_fmt_tune's names, two bytes each
        .ascii  "C C#D D#E F F#G G#A A#B "
        .align  4
sw_maxmsg:
        .asciz  "MAX 2 MACHINES"
        .align  4
sw_chords:                              | gen_ssaw.CHORDS, eight bytes each
        .ascii  "MONO"
        .fill   4, 1, 0
        .ascii  "OCT"
        .fill   5, 1, 0
        .ascii  "5TH"
        .fill   5, 1, 0
        .ascii  "MAJ"
        .fill   5, 1, 0
        .ascii  "MIN"
        .fill   5, 1, 0
        .ascii  "SUS2"
        .fill   4, 1, 0
        .ascii  "SUS4"
        .fill   4, 1, 0
        .ascii  "DIM"
        .fill   5, 1, 0
        .ascii  "AUG"
        .fill   5, 1, 0
        .ascii  "MAJ7"
        .fill   4, 1, 0
        .ascii  "MIN7"
        .fill   4, 1, 0
        .ascii  "PWR"
        .fill   5, 1, 0
        .ascii  "MAJ1"
        .fill   4, 1, 0
        .ascii  "MIN1"
        .fill   4, 1, 0
        .ascii  "SUB"
        .fill   5, 1, 0
        .ascii  "OCT2"
        .fill   4, 1, 0

| ---- runtime state: zeros, depacked by the loader at every boot
        .align  4
sw_state:
        .fill   ST_SIZE*NTRACKS, 1, 0
sw_desc:
        .fill   2*SW_DLEN, 1, 0                 | the PLAYBACK clone, the machine's record
        .align  4
sw_built:
        .fill   4, 1, 0                 | byte 0: the PLAYBACK clone is built

