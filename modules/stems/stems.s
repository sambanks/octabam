| STEM REC -- the enabled tracks to the card while the sequencer plays. The
| build records T1 alone at 24 bits by default (Yves, 27 Oct 2026).
|
| Design: git show 4d2d6456:docs/superpowers/specs/2026-09-22-stem-rec-streaming-design.md
| (streaming), over git show 4d2d6456:docs/superpowers/specs/2026-09-10-stem-rec-poc-design.md.
| The perf round (the 'perf design' below): 
| git show 15703f7a:docs/superpowers/specs/2026-10-07-stem-rec-perf-design.md.
| Every stock address below, with its evidence: docs/firmware/STEM_REC.md.
|
| Three parts share the state words below:
|   stems_action      STEMS > REC (UP+REC window), in the UI task; stems_source_action
|                     T1-T8, MAIN, CUE, AB, CD; stems_switch_action the format
|   stems_frame_hook  the per-frame tap, in the audio interrupt at IPL 5
|   stems_task        our own RTOS task: the ring to the card, while recording
| The state is one aligned long, so every read and write of it is one
| instruction. The action and the hook write it; the task writes IDLE, and
| FINISHING when a card write fails.

| ---- stock facts (docs/firmware/STEM_REC.md) ----------------------------
        .equ    TRANSPORT,     0x800065b8   | long; 1 = running, 0 or 2 = stopped (Task 2)
        .equ    TRANSPORT_RUNNING, 1        | the ONLY value that means playing   (Task 2)
        .equ    MASTER_TRK,    0x80000034   | byte; non-zero = MASTER TRACK on: MAIN is T8 alone (18.8)
        .equ    CARD_MOUNTED,  0x460d1cb8   | long; 0 = no card                   (Task 8)
        .equ    FRAME_ROUTINE, 0x400031a0   | the displaced call
        .equ    MODE_W,        0x400b328b   | "w": opens without truncating
        .equ    PING,          0x800000e0   | the read-back half selector  (Task 3)
        .equ    PING_XOR,      0            | half = (PING ^ PING_XOR) & 1  (Task 3)
        .equ    READBACK,      0x80003190   | track k's block at READBACK + half*0x400 + k*0x80 (9.2)
        .equ    LV_PAGES,      0x80005460   | the level pages, 0x80 bytes each (STEM_REC.md 18.1)
        .equ    LV_NPAGES,     4            | four of them; the sent index passes 4 inside one routine (18.1)
        .equ    LV_SENT,       0x80004804   | long: the page channel 0 sends this frame (18.1)
        .equ    IN_RING,       0x80005660   | the inputs, eight 0x100-byte pages: C D longs, then A B at +0x80 (18.7)
        .equ    IN_IDX,        0x46104d00   | long: the page eDMA channel 7 was last pointed at (18.7)
        .equ    BUS,           0x80005e60   | channel 6's buffer: MAIN +0x00, CUE +0x80 (18.6)
        .equ    IN_AB_OFF,     0x80         | inputs A and B within a ring page (18.7)
        .equ    IN_CD_OFF,     0x00         | inputs C and D within a ring page (18.7)
        .equ    IN_A_IS_LEFT,  1            | A (and C) in the pair's first long (18.7)
        .equ    IN_A_OFF,      4-4*IN_A_IS_LEFT
        .equ    IN_B_OFF,      4*IN_A_IS_LEFT
        .equ    K_CREATE,      0x400005fc   | (tcb, entry, prio, stack, size) -> 1   (Task 4)
        .equ    K_START,       0x4000063c   | (tcb)                                  (Task 4)
        .equ    TCB_SIZE,      84           |                                        (Task 4)
        .equ    K_DELAY,       0x40020c7c   | (us, wait) -> 0; -1 = timer busy, wait 0 (Task 5)
        .equ    K_DELAY_TRY,   0            | wait = 0: never block on the shared timer (Task 5)
        .equ    TASK_SLEEP_US, 10000        | one pass; MICROSECONDS, not ticks       (Task 5)
        .equ    FS_EXISTS_PTR, 0x46c823fa   | -> exists(path): 0 no, 1 file, 2 folder (6.11, 8.0)
        .equ    SET_PATH,      0x100f8480   | the current set's path, a C string in place (Task 6)
        .equ    CLK_READ,      0x4001c4d8   | (field) -> one BCD byte in d0; BLOCKS   (Task 6)
        .equ    BCD2BIN,       0x4001c31c   | (bcd) -> binary                          (Task 6)
        .equ    NAME_FMT,      0x400b77bb   | "%02d%02d%02d-%02d%02d"                  (Task 6)
        .equ    SPRINTF,       0x40013a08   | (buf, fmt, ...)
        .equ    FS_MKDIR_PTR,  0x46c8240a   | -> mkdir(path): 0 ok, <0 failed; call THROUGH it (Task 7)
        .equ    ATA_DATA,      0x900000a0   | the card's data register, 16 bits       (11.7)
        .equ    ATA_PTR,       0x46c8c594   | long; the PIO handler's next sector      (11.7)
        .equ    ATA_LEFT,      0x46c8c592   | byte; the sectors the handler still sends (11.7)
        .equ    ATA_RET,       0x40014d58   | the PIO write routine's return           (11.7)
        .equ    RAW_OPEN_PTR,  0x46c8242a   | -> open(path, mode) -> handle 1..511, <0 error (12.1)
        .equ    RAW_WRITE_PTR, 0x46c82402   | -> write(handle, buf, sectors) <0 error      (12.1)
        .equ    RAW_SEEK_PTR,  0x46c8243e   | -> seek(handle, offset)                       (12.1)
        .equ    RAW_SETLEN_PTR,0x46c82436   | -> setlen(handle, length)                     (12.1)
        .equ    RAW_CLOSE_PTR, 0x46c82422   | -> close(handle)                              (12.1)
        .equ    UNCACHED,      0x08000000   | the same RAM, data cache bypassed (PLAN.md, "The RAM")
        .equ    DTCN3,         0xfc07c00c   | DMA timer 3: free-running at the bus clock (modules/cfmeter)
        .equ    BUS_MHZ,       132          | its counts a microsecond: 7.58 ns a count
        .equ    TEMPO_PUB,     0x8000181c   | long: the published tempo, BPM * 24, latched every frame
                                            | from 0x80001814; the word the stock recorder stores in
                                            | its own recordings' attributes (SAMPLE_SAVE.md 8.2)
        .equ    OT_SIZE,       832          | an Octatrack attributes file (.ot), every field big-endian
        .equ    OT_BARS_DIV,   158760       | 16-sample frames * tempo24 / this = bars * 100
| The .ot's gain, g: (g - 48) / 2 dB, clamped 0..96, through the table at
| 0x400b3042 (2,048 at 48, 8,153 at 72, 32,458 at 96). A WAV with no .ot
| loads at 48; stock's own recorder buffers at 72 (0x40099308). By ear on
| Yves's MKII a track's file came back about 12 dB quiet. MAIN and CUE get
| the same +12 dB: a measured take has MAIN equal to the stems' sum within
| 7 steps (8 Oct 2026), so more would play MAIN above its stems (note 1 of
| 26 Oct 2026). Every file alike, until a stock .ot says otherwise.
        .equ    OT_GAIN,       72           | +12 dB, as stock's own recordings
        .equ    CARD_UDMA,     0x46c85c8c   | byte: the card's Ultra DMA mode, if any (STEM_REC.md 11.7)
        .equ    CARD_MWDMA,    0x46c85c8b   | byte: its multiword DMA mode, if any
        .equ    CARD_SPC,      0x46107990   | byte: the mounted volume's sectors a cluster: the raw
                                            | write returns it << 9 (0x40018e28; 2,048 on FAT16 and
                                            | 512 on FAT32 in STEM_REC.md 12.1). The file layer sends
                                            | the card one command a cluster (perf probe, 7 Oct 2026)

| ---- constants -----------------------------------------------------------
        .equ    ST_IDLE,       0
        .equ    ST_ARMED,      1
        .equ    ST_RECORDING,  2
        .equ    ST_FINISHING,  3
        .equ    RING_SIZE,     0x800000     | = DramRegion stems_ring (piece 5: 8 MiB)
        .equ    MAX_FILES,     14
        .equ    FB_MAX,        96           | one file's frame at most: 16 stereo 24-bit samples
        .equ    K_MAIN,        8            | the kinds after the tracks: MAIN, CUE, AB, CD, then A B C D
        .equ    K_AB,          10
        .equ    K_A,           12
        .equ    SRC_BITS,      0xfff        | the sources a take may latch: T1-T8, MAIN, CUE, AB, CD
        .equ    OUT_BITS,      0xf000       | A, B, C, D left out of a pair in mono (its bit says it's on)
        .equ    MAX_FRAMES,    9922500      | 60 minutes
        .equ    CHUNK_FRAMES,  512          | frames per write while recording: a file writes up to
                                            | CHUNK_FRAMES x its frame's bytes / 512 sectors a pass
| Zero copy (STEM_REC.md 20.7): each file has its own ring, the file's
| bytes from its header on, at file byte p's place (p + phase) mod its size,
| a multiple of 512, so the card writes whole sectors straight from it. The
| hook writes through the uncached alias; a frame that crosses the ring's
| end runs into the margin past it, and the hook moves that tail to the
| ring's start before the frame is published.
        .equ    ZC_MARGIN,     512          | past each file's ring: room for one frame (FB_MAX), and the
                                            | next ring 512-aligned, as every buffer the card's DMA has
                                            | read was (STEM_REC.md 11.8: 16-byte reads from the buffer)
        .equ    ZC_SLACK,      2048         | per file, off the region before the capacity: the margin,
                                            | the header, the rounding to a sector, the first ring's
                                            | alignment (1,067 + 511 at most)
        .equ    STACK_SIZE,    0x2000       | = DramRegion stems_stack
        .equ    TASK_PRIO,     1
        .equ    PATH_MAX,      256
        | A set path of up to PATH_MAX-72 leaves 72 for the longest take
        | file, /AUDIO/!STEMS/YYMMDD-HHMM-99/YYMMDD-HHMM-99-MAIN.wav (52 and
        | the NUL); a longer set path fails PATH.
        .equ    TAKE_NUM_MAX,  99           | takes in one minute: -2 to -99 after the first
        .equ    ERR_OVERFLOW,  1
        .equ    ERR_PATH,      2
        .equ    ERR_OPEN,      3
        .equ    ERR_EXISTS,    4
        .equ    ERR_WRITE,     5
        .equ    ERR_SEEK,      6            | the seek in the header fix
        .equ    ERR_CLOSE,     7
        .equ    ERR_TASK,      8
        .equ    STACK_FILL,    0x5354454d   | "STEM": the untouched stack
        .equ    HDR_SIZE,      44
| MAIN at hook frame f is core 0's mix of the half PING doesn't name as
| that half read at frame f-1, times the gains of the page sent at f-2
| (18.5). Both are known at f-1, so the hook stages each track's share of
| frame f+1 at frame f: from the half PING doesn't name now, with the
| gains of the page before the newest (the perf design, 1.1).
        .equ    GAIN_LAG,      1            | frames before the newest mirrored page, when the tracks are staged
        .equ    TRACK_HALF,    1            | the samples core 0 mixes: the half PING doesn't name (18.5)
        .equ    GQ_N,          4            | frames of per-sample gains kept; GAIN_LAG < GQ_N
        .equ    GQ_SLOT,       0x80         | one slot's gains: its flag, their bound (stems_mirror), 16 gains, padding
        .equ    GQ_FLAT,       0            | the flag: non-zero, a flat slot, every gain the first (STEM_REC.md 20.10)
        .equ    GQ_BOUND,      4
        .equ    GQ_GAINS,      8
        .equ    GQ_FRAME,      8*GQ_SLOT    | one frame of gains: 8 slots, at k * 0x80 like the samples
        .equ    LIM_FREE,      0x200000     | 0 <= g <= this: lim(floor(g*x / 2^21)) never limits (design 1.3)
        .if     GQ_FRAME != 1024            | GQ_READ multiplies by a shift
        .error  "GQ_FRAME is not 1024"
        .endif
        .equ    MACSR_FRAC,    0x20         | fractional, truncating: the frame interrupt's own mode
        .equ    TRACE_N,       64           | test seam: frames stems_trace records
        .equ    TRACE_B,       64           | bytes a traced frame

| ColdFire byterev is ISA_A+ and -mcpu=5407 does not accept it, so it is
| encoded by hand: opcode 0x02C0 | reg (SAMPLE_SAVE.md section 3).
        .macro  BYTEREV reg          | reg = 0..7, a data register number
        .short  0x02c0 + \reg
        .endm
        .macro  RAWCALL ptr
        movea.l \ptr,%a0
        jsr     (%a0)
        .endm
| The mirror's EMAC, entered at its first multiply in a page: a page whose
| targets are all cached multiplies nothing and leaves the EMAC alone (the
| perf round). Clobbers the condition codes only.
        .macro  EMAC_ON
        tst.l   stems_gemac
        bne.s   .Le\@
        bsr.w   stems_emac_in
        addq.l  #1,stems_gemac
.Le\@:
        .endm

| A time for the readout, \reg in DTCN3 counts, into its longest and its
| 64-bit sum (hi:lo). Keeps \reg.
        .macro  ST_ACC reg, max, sum
        cmp.l   \max,\reg
        bls.s   .Lsa\@
        move.l  \reg,\max
.Lsa\@:
        add.l   \reg,\sum+4
        bcc.s   .Lsb\@
        addq.l  #1,\sum
.Lsb\@:
        .endm

| A value limited to 16 bits: one compare on the common path. Uses d0.
        .macro  LIM16 reg
        move.l  \reg,%d0
        addi.l  #0x8000,%d0
        cmpi.l  #0xffff,%d0
        bls.s   .Ll16\@
        tst.l   \reg
        smi     \reg
        extb.l  \reg                        | -1 below the range, 0 above
        eori.l  #0x7fff,\reg                | 0x7fff above, -0x8000 below
.Ll16\@:
        .endm

| A value limited to 24 bits. Uses d0.
        .macro  LIM24 reg
        move.l  \reg,%d0
        addi.l  #0x800000,%d0
        cmpi.l  #0xffffff,%d0
        bls.s   .Ll24\@
        tst.l   \reg
        smi     \reg
        extb.l  \reg
        eori.l  #0x7fffff,\reg              | 0x7fffff above, -0x800000 below
.Ll24\@:
        .endm

| The ring holds every sample in its file's byte order, little-endian, so
| the writer copies whole longs (STEMS5: on the unit, single-byte stores to
| the uncached stream buffers made the copy the take's bottleneck).
|
| Four 24-bit values (right-justified, any top byte) as twelve bytes in file
| order at (a1)+, a0 a1 a2 b0 | b1 b2 c0 c1 | c2 e0 e1 e2: three long
| stores, a1 4-aligned (a file's place in its ring starts 44 bytes past a
| sector and moves by its frame, a multiple of 16 bytes; a tail moved to
| the ring's start is whole longs). PACK12A takes a, b in d1, d2 and leaves
| b's last two bytes in
| d3; PACK12B takes c, e in d1, d2. 16 instructions for the four. Uses d0,
| changes d2 and d3.
        .macro  PACK12A
        move.l  %d1,%d0
        BYTEREV 0                           | a0 a1 a2 s
        move.b  %d2,%d0                     | a0 a1 a2 b0
        move.l  %d0,(%a1)+
        move.l  %d2,%d3
        BYTEREV 3                           | b0 b1 b2 s
        lsl.l   #8,%d3                      | b1 b2 s .
        .endm
        .macro  PACK12B
        move.l  %d1,%d0
        BYTEREV 0                           | c0 c1 c2 s
        swap    %d0                         | c2 s c0 c1
        move.w  %d0,%d3                     | b1 b2 c0 c1
        move.l  %d3,(%a1)+
        andi.l  #0xff000000,%d0             | c2 . . .
        BYTEREV 2                           | e0 e1 e2 s
        lsr.l   #8,%d2                      | . e0 e1 e2
        or.l    %d0,%d2                     | c2 e0 e1 e2
        move.l  %d2,(%a1)+
        .endm

| A 16-bit stereo sample in file order at (a1)+, L low, L high, R low, R
| high: L in d1's low half, R in d2's. Changes d2.
        .macro  LE16PAIR
        swap    %d2                         | R : .
        move.w  %d1,%d2                     | R : L
        BYTEREV 2                           | L low, L high, R low, R high
        move.l  %d2,(%a1)+
        .endm

        .text

| ---- state -----------------------------------------------------------------
| The first six words are read as one 24-byte dump by verify_stems.py.
        .balign 4
        .global stems_state, stems_status, stems_task_made, stems_wr, stems_rd, stems_frames, stems_peak
stems_state:     .long   ST_IDLE
stems_status:    .long   0          | the last error, 0 = none
stems_task_made: .long   0
stems_wr:        .long   0          | frames the hook has put in the ring
stems_rd:        .long   0          | frames every file has on the card (stems_zrd)
stems_frames:    .long   0          | frames recorded (= stems_wr)
stems_peak:      .long   0          | the take's largest ring fill, frames; reset at the arm
        .global stems_tracks, stems_hold, stems_probe, stems_probe_res
        .global stems_fmt, stems_nf, stems_ftab, stems_fbytes
stems_tracks:    .long   0x01       | the sources: bits 0-7 T1-T8, 8 MAIN, 9 CUE, 10 AB, 11 CD;
                                    | 12-15 A, B, C, D left out while their pair is mono
stems_fmt:       .long   7          | bit 0 24 BIT, bit 1 AB STEREO, bit 2 CD STEREO; T1 at 24 bits
                                    | at boot (Yves, 27 Oct 2026; all eight at 16 bits before)
stems_hold:      .long   0          | test seam: non-zero pauses the writer while RECORDING
        .global stems_trace, stems_trace_buf
stems_trace:     .long   0          | test seam: 1..TRACE_N records that frame into stems_trace_buf, then counts on
stems_trace_buf: .space  TRACE_N*TRACE_B
        .global stems_gstate, stems_gq, stems_gqn, stems_gqok, stems_lvskip, stems_staged
stems_lvlast:    .long   -1         | the last page index mirrored
stems_lvskip:    .long   0          | test seam: page-index steps other than +1 or a wrap to 0
stems_gw29:      .long   -1         | the MAIN level the cached targets were computed with
stems_gm2:       .long   0          | its square
stems_gcache:    .space  8*8        | per slot: w1 << 16 | w2, then its target
stems_gfix:      .long   0          | 1: the last page left every slot's state where the same page leaves it
stems_gfixn:     .long   0          | the page in hand: 0 once a slot's new increment is non-zero
stems_gpage:     .space  64         | that page's eight slots (its bytes 2..65), while stems_gfix is 1
        .global stems_gsel
stems_gsel:      .long   0          | 0 or 96: stems_gstate + stems_gsel is the current state
stems_gstate:    .space  2*8*12     | two states, used in turn: per slot split, increment, gain
                                    | (core 0's X:0x3dd+5k words 0, 2, 4); the other is the frame before
stems_gqn:       .long   0          | frames written to stems_gq
stems_gqok:      .long   0          | frames written to stems_gq since IDLE: the start edge needs 2
        .balign 16                  | a slot's 72 bytes in five cache lines, a flat slot's 12 in one
stems_gq:        .space  GQ_N*GQ_FRAME
stems_emac_save: .space  16         | the caller's MACSR, ACC0, ACC1, ACCEXT01
stems_gemac:     .long   0          | 1 while the mirror holds the EMAC (EMAC_ON)
stems_staged:    .long   0          | 1: the next frame's tracks are in their rings
stems_tfr:       .long   0          | the take's frames, the hook's own count (stems_wr may be poked)
stems_zdone:     .long   0          | the writer's: the take's frames every file has on the card
        .include "remix.inc"        | stems_gtab: core 0's gain table, from the user's image (18.4)
        .balign 4
stems_lsrc:      .long   0          | the sources latched at the start
stems_lfmt:      .long   0          | the format latched at the start
stems_ltempo:    .long   0          | the tempo latched at the start, BPM * 24, for the .ot files
stems_fsmp:      .space  4*MAX_FILES  | per file: its samples on the card, for its .ot
stems_nf:        .long   0          | files in the take
stems_ftab:      .space  4*MAX_FILES  | per file: kind << 24 | channels << 16 | bytes per frame
        .global stems_ffn, stems_farg, stems_ntrk, stems_tbytes
stems_ffn:       .space  4*MAX_FILES  | per file: the routine that writes its frame
stems_farg:      .space  4*MAX_FILES  | per file: its d5, k * 0x80 for a track, the kind for a bus
        .global stems_rbase, stems_rsize, stems_wpos, stems_rpos, stems_zlead, stems_tfr
stems_rbase:     .space  4*MAX_FILES  | per file: its ring, through the uncached alias
stems_rsize:     .space  4*MAX_FILES  | per file: its ring's size, a multiple of 512
stems_wpos:      .space  4*MAX_FILES  | per file: the hook's next byte, an offset into its ring
stems_rpos:      .space  4*MAX_FILES  | per file: the writer's next sector, an offset into its ring
stems_ntrk:      .long   0          | the track files, first in the table
stems_tbytes:    .long   0          | their bytes in a frame
        .equ    STEMS_FN_OFF,  stems_ffn-stems_ftab-4   | from just past an ftab entry to its ffn
        .equ    STEMS_ARG_OFF, stems_farg-stems_ftab-4  | ... and to its farg
        .equ    ZC_ARG,        stems_farg-stems_ffn     | from a file's ffn entry to its farg
        .equ    ZC_BASE,       stems_rbase-stems_ffn    | ... its ring
        .equ    ZC_SIZE,       stems_rsize-stems_ffn    | ... its ring's size
        .equ    ZC_WPOS,       stems_wpos-stems_ffn     | ... the hook's next byte in it
stems_fbytes:    .long   0          | a frame of every file: the sum of the files' frames
stems_rframes:   .long   0          | the rings' capacity in frames
stems_zlead:     .long   0          | test seam: >0 puts each file's sector 0 this many sectors
                                    | before its ring's end, so a short take wraps
stems_nopen:     .long   0          | files open
stems_wfail:     .long   0          | a card write failed: finish without writing more
stems_handle:    .space  4*MAX_FILES  | one per open file, in file order
stems_fpos:      .space  4*MAX_FILES  | bytes of each file on the card: whole sectors
stems_tcb:       .space  TCB_SIZE   | zero until the one create (STEM_REC.md 3.8)
stems_probe:     .long   0          | test seam: non-zero runs stems_probe_run once
stems_probe_res: .space  28
        .global stems_took, stems_ui_bufs
stems_took:      .long   0          | a take ended since the last arm: IDLE shows its result
        .global stems_m8last
stems_m8last:    .long   0          | the MASTER TRACK byte T8's row was last drawn for

| ---- the readout, STATS.TXT (perf design 3): cleared at each arm ----------
| Times in DTCN3 counts unless named; sums of counts are 64 bits, hi:lo.
        .global stems_st, stems_st_n, stems_st_wn
stems_st:
stems_st_on:     .long   0          | 1 while this frame records: the hook times it
| The hook's marks, in order (the hook takes the four parts at its end):
stems_st_t0:     .long   0          | DTCN3 at the hook's entry
stems_st_t1:     .long   0          | after the mirror: the buses start
stems_st_t2:     .long   0          | before the gain probe
stems_st_t3:     .long   0          | before the stage
stems_st_pmax:   .space  4*4        | each part's longest: mirror, buses, gains, tracks
stems_st_psum:   .space  4*8        | each part's frames, summed
stems_st_hmax:   .long   0          | the hook's longest frame
stems_st_hsum:   .long   0, 0       | the hook's frames, summed
stems_st_fmax:   .long   0          | the hook and the stock frame routine after it, longest
stems_st_fsum:   .long   0, 0       | ... summed
stems_st_n:      .long   0          | frames timed
stems_st_wn:     .long   0          | card writes, the raw write calls
stems_st_wsum:   .long   0          | their time, microseconds
stems_st_wmax:   .long   0          | the longest
stems_st_wrec:   .long   0, 0       | the card writes while recording: microseconds, bytes
stems_st_wsav:   .long   0, 0       | ... while saving (the take stopped)
stems_st_smax:   .long   0          | the writer's longest sleep while recording (it asks TASK_SLEEP_US)
| A minimum, kept complemented so that the zeroed block means "none yet": a
| write that no interrupt or other task cut into gives the card's own speed,
| which the sums above mix with the time the writer waited.
stems_st_wfast:  .long   0          | NOT the fastest card write's counts a sector
stems_st_end:
        .equ    ST_LONGS,      (stems_st_end-stems_st)/4
ui_key:          .long   -1         | what the labels last showed, packed (stems_ui)
stems_lgen:      .long   0          | bumped after each label write by the task or the hook
stems_drawn:     .long   -1         | stems_lgen when the window was last drawn
stems_yes_t:     .long   0          | DTCN3 at the main page's last first tap of YES
stems_yes_n:     .long   0          | 1 while that first tap waits for a second
stems_yes_fire:  .long   0          | this press is a double tap that arms (stems_yes_key)
stems_yes_last:  .long   0          | DTCN3 at the last YES press the tap logic saw
stems_yes_gap:   .long   0          | ms between the last two such presses, for the log
stems_yes_fires: .long   0          | double taps that armed since boot, for the log
stems_ui_bufs:                      | two buffers for each formatted line
stat_buf0:       .space  16
stat_buf1:       .space  16
peak_buf0:       .space  16
peak_buf1:       .space  16
stems_name:      .space  16         | YYMMDD-HHMM, or YYMMDD-HHMM-<n> for take n of a minute
stems_path:      .space  PATH_MAX   | <set>/AUDIO/!STEMS/<name>/<name>: every file's prefix
stems_fpath:     .space  PATH_MAX   | <set>/AUDIO/!STEMS/<name>/<name>-<file>.wav
| The 44-byte header, little-endian as RIFF wants, sizes 0: the placeholder
| every file starts with. The real sizes go into the sector-0 copy at the end.
stems_hdr:
        .ascii  "RIFF"
        .long   0
        .ascii  "WAVEfmt "
        .byte   16,0,0,0            | fmt chunk size
        .byte   1,0                 | PCM
        .byte   2,0                 | stereo
        .byte   0x44,0xac,0,0       | 44,100
        .byte   0x10,0xb1,0x02,0    | 176,400 bytes per second
        .byte   4,0                 | block align
        .byte   16,0                | bits
        .ascii  "data"
        .long   0
fmt_take:  .asciz  "/AUDIO/!STEMS/%s/%s"    | the pool, the take's folder, its name
fmt_pool:  .asciz  "/AUDIO/!STEMS"          | one pool under AUDIO, a folder in it for every take
fmt_num:   .asciz  "-%d"                    | take n of a minute, after its 11 characters
fmt_file:  .asciz  "-T%d.wav"
probe_name: .asciz "/PROBE.BIN"
        .balign 4
bus_names:  .long   nm_main, nm_cue, nm_ab, nm_cd, nm_a, nm_b, nm_c, nm_d
nm_main:    .asciz  "-MAIN.wav"
nm_cue:     .asciz  "-CUE.wav"
nm_ab:      .asciz  "-AB.wav"
nm_cd:      .asciz  "-CD.wav"
nm_a:       .asciz  "-A.wav"
nm_b:       .asciz  "-B.wav"
nm_c:       .asciz  "-C.wav"
nm_d:       .asciz  "-D.wav"
        .balign 4
| Where each bus kind's first long is: MAIN and CUE absolute; an input, its
| offset within the ring page channel 7 filled this frame.
bus_src:    .long   BUS, BUS+0x80, IN_AB_OFF, IN_CD_OFF
            .long   IN_AB_OFF+IN_A_OFF, IN_AB_OFF+IN_B_OFF, IN_CD_OFF+IN_A_OFF, IN_CD_OFF+IN_B_OFF
        .balign 2

| ---- STEMS window (UP+REC): own WCREATE window, not MAIN MENU ----------
| Tuner-shaped: WCREATE / LPUSH, draw + key layer. No MENU_OPEN, no
| root-child YES, no PROJECT borrow. Press only — REC release with UP
| held must not toggle. Drawn as MAIN MENU draws SYSTEM > PERSONALIZE
| (Yves chose its look, 27 Oct 2026): MAIN MENU's window and title band
| (0x40064c56, 0x40064d7c), then PERSONALIZE's page (0x40068e00): the
| icon, the title at the right, a rule, five rows of a label and a value,
| the scroll arrows. A row with action 0 (PEAK) is a heading the cursor
| skips. The AB and CD rows hold their fields on one row: LEFT and RIGHT
| pick one, as on stock MIDI SYNC (stems_draw_pair).
        .equ    ROW_LEN,       24           | label, value, action, then three zero longs
        .equ    ROW_VALUE,     0x04
        .equ    ROW_ACTION,    0x08
        .equ    MENU_ROWS,     15
        .equ    MENU_VISIBLE,  5            | PERSONALIZE's
        .equ    ROW_PEAK,      1
        .equ    ROW_SRC0,      2            | T1: T1-T8, MAIN and CUE are sources 0-9
        .equ    NSRC,          10
        .equ    ROW_AB,        12           | the pair rows, AB then CD
        .equ    ROW_B24,       14
        .equ    FIELD_IN1,     0            | stems_field on a pair row: AB (or A), B, STEREO
        .equ    FIELD_IN2,     1
        .equ    FIELD_ST,      2
        .equ    LIST_SEL,      0x0c
        .equ    LIST_TOP,      0x04         | first visible row (our scroll)
        .equ    KROWS,         0x46100b18
        .equ    KUP,           0x33
        .equ    KDOWN,         0x20
        .equ    KLEFT,         0x34
        .equ    KRIGHT,        0x21
        .equ    REC_CONT,      0x4004877c
        .equ    REC_EARLY,     0x4004883a
        .equ    WCREATE,       0x4005829c   | (w, h, x, 0, class, closed) -> handle
        .equ    WDESTROY,      0x40055db4   | (&handle): destroy, SCRDIRTY, handle = 0
        .equ    WTITLE,        0x40057c84   | (window, title, 0): its frame and title band
        .equ    WINSIDE,       0x400356a8   | (surface): the inside cleared
        .equ    FONT,          0x400ba876
        .equ    TEXT,          0x40012bd8   | (font, surf, x, y, limit, str)
        .equ    TEXTW,         0x40012f30   | (font, limit, str) -> its width in pixels
        .equ    TEXTFIT,       0x40012f88   | (font, width, str) -> the characters that fit
        .equ    ICON,          0x400128a8   | (icon, surf, x, y)
        .equ    RULE,          0x40011910
        .equ    BOX,           0x40012254   | (surf, x1, y1, x2, y2, mode): -1 inverts x1..x2
        .equ    LPUSH,         0x40031494
        .equ    LPOP,          0x4003146c
        .equ    SCRDIRTY,      0x46c7c72c
        .equ    TITLE_FMT,     0x400b5dcf   | MAIN MENU's band: "%.10s/%.32s", the set, the project
        .equ    SET_NAME,      0x100f8481
        .equ    PROJ_NAME,     0x100f8378
        .equ    ARROW_UP,      0x400b4315   | the list's scroll arrows (PERSONALIZE's)
        .equ    ARROW_DOWN,    0x400b4317
        .equ    WINW,          118          | MAIN MENU's window: 118 by 64 at x -1 (0x400cbf58)
        .equ    WINH,          64
        .equ    WINX,          -1
        .equ    WINCLASS,      5            | TEMPO-like; not MAIN MENU class 1
        .equ    ROW_PITCH,     7
        .equ    ROW0_Y,        34           | the first row's bar; its text one up (PERSONALIZE)
        .equ    VALUE_X,       77
        .equ    BAR_X1,        3
        .equ    BAR_X2,        107
        .global stems_cat_label, stems_icon, stems_icon_p0, stems_icon_p1
        .global stems_list, stems_rows, stems_zero, stems_enter, stems_field
        .global stems_live, stems_win, stems_rec_key, stems_draw, stems_close
        .global stems_ud, stems_lr
        .equ    stems_zero, 0
stems_cat_label:
        .asciz  "STEMS"
        .balign 4
stems_icon:                                 | the title's icon, in PERSONALIZE's place (its record's form)
        .long   0x13, 0x09, 0x01, stems_icon_p0, stems_icon_p1
stems_icon_p0:
        .long   0, 0, 0, 0, 0, 0
        .long   0x1c000000, 0x3e000000, 0x7f000000, 0x7f000000, 0x7f000000, 0x3e000000, 0x1c000000
        .long   0, 0, 0, 0, 0, 0
stems_icon_p1:
        .rept   19
        .long   0xff800000
        .endr
stems_enter:
        moveq   #MENU_ROWS,%d0
        move.l  %d0,stems_list
        clr.l   stems_list+LIST_TOP
        clr.l   stems_list+0x08
        clr.l   stems_list+LIST_SEL
        moveq   #MENU_VISIBLE,%d0
        move.l  %d0,stems_list+0x10
        moveq   #MENU_ROWS,%d0
        move.l  %d0,stems_list+0x14
        lea     stems_rows,%a0
        move.l  %a0,stems_list+0x18
        clr.l   stems_field
        moveq   #-1,%d0             | the labels stay what the take shows; the task
        move.l  %d0,ui_key          | rewrites them on its next pass (note 2 of 26 Oct 2026)
        tst.l   stems_task_made     | no writer task yet: no take has run, and nothing
        bne.s   .Len_keep           | would rewrite a NO CARD or TASK FAILED left in row
        lea     lbl_stemrec,%a0     | 0, so it starts over
        move.l  %a0,stems_rows
        lea     lbl_ready,%a0
        move.l  %a0,stems_rows+ROW_VALUE
.Len_keep:
        rts
| ---- open / close (tuner shape) ----------------------------------------
stems_open:
        bsr.w   stems_enter
        pea     stems_close
        pea     WINCLASS
        clr.l   -(%sp)
        pea     WINX
        pea     WINH
        pea     WINW
        jsr     WCREATE
        lea     24(%sp),%sp
        move.l  %d0,stems_win
        beq.s   .Lsw_ofail
        pea     STEMS_LAYER
        jsr     LPUSH
        addq.l  #4,%sp
        moveq   #1,%d0
        move.l  %d0,stems_live
        bra.w   stems_draw
.Lsw_ofail:
        rts
stems_close:
        tst.l   stems_win
        beq.s   .Lsw_cout
        pea     stems_win
        jsr     WDESTROY
        addq.l  #4,%sp
        pea     STEMS_LAYER
        jsr     LPOP
        addq.l  #4,%sp
        clr.l   stems_live
.Lsw_cout:
        rts
| ---- UP+REC chord: press opens/toggles; release ignored ----------------
stems_rec_key:
        move.l  %d0,-(%sp)
        moveq   #0,%d0
        move.b  KROWS+(KUP>>3),%d0
        btst    #(KUP&7),%d0
        bne.s   .Lsw_chord
        move.l  (%sp)+,%d0
        tst.l   8(%sp)
        bne.s   .Lsw_stock
        jmp     REC_EARLY
.Lsw_stock:
        jmp     REC_CONT
.Lsw_chord:
        tst.l   12(%sp)
        bne.s   .Lsw_press
        move.l  (%sp)+,%d0
        rts
.Lsw_press:
        move.l  (%sp)+,%d0
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        tst.l   stems_win
        beq.s   .Lsw_ropen
        bsr.w   stems_close
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        rts
.Lsw_ropen:
        bsr.w   stems_open
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        rts
| ---- the main page's YES: a double tap arms STEM REC (note 4) ----------
| The detour at YES_SITE (MAINMENU.md 6): the handler gets (code, edge),
| edge 0 a release, on press and on release. Stock arms every track on a
| press with no track key held (ARM ALL), and does so on both taps as
| before. A second such press within 0.5 s of the first, with STEM REC
| IDLE, arms it too (or starts it, if the sequencer plays: the hook takes
| ARMED to RECORDING on the next playing frame), and the toast then reads
| STEMS ARMED over stock's ARM ALL. A double tap never stops or cancels a
| take. With a track key held, or while another screen owns YES, the key is
| stock's alone. In the UI task, as the REC row's action.
        .equ    YES_BACK,      0x4005e4d0   | the handler after its two argument loads
        .equ    YES_SCREEN,    0x460d1aec   | non-zero: another screen takes YES (stock jumps away)
        .equ    YES_GATE,      0x800000b8   | non-zero: stock returns at once
        .equ    TRK_HELD,      0x460d1736   | non-zero: a track key is held (ARM TRK)
        .equ    TOAST,         0x4005a2b8   | (text, duration): the stock message popup
        .equ    TOAST_TICKS,   48           | the duration stock gives ARM ALL
        .equ    TAP_COUNTS,    66000000     | 0.5 s of DTCN3 at 132 counts a microsecond: 0.4 s
                                            | missed Yves's double taps on his MKII (27 Oct 2026)
        .equ    COUNTS_MS,     132000       | DTCN3 counts a millisecond
        .global stems_yes_key
stems_yes_key:
        clr.l   stems_yes_fire
        tst.l   8(%sp)
        beq.s   .Lyk_stock          | a release
        tst.l   YES_SCREEN
        bne.s   .Lyk_stock
        tst.l   YES_GATE
        bne.s   .Lyk_stock
        tst.l   TRK_HELD
        bne.s   .Lyk_stock          | ARM TRK: stock's alone, and no tap
        move.l  DTCN3,%d0
        move.l  %d0,%d1             | the gap since the last such press, in ms, for the
        sub.l   stems_yes_last,%d1  | log: what the unit's double taps measure
        move.l  %d0,stems_yes_last
        move.l  #COUNTS_MS,%d0      | divu.l takes no immediate on ColdFire
        divu.l  %d0,%d1
        move.l  %d1,stems_yes_gap
        move.l  stems_yes_last,%d0  | the press's DTCN3 again
        tst.l   stems_yes_n
        beq.s   .Lyk_first          | no first tap pending
        move.l  %d0,%d1
        sub.l   stems_yes_t,%d1     | counts since the first tap (unsigned: DTCN3 wraps)
        cmpi.l  #TAP_COUNTS,%d1
        bcc.s   .Lyk_first          | too late: this press is a first tap
        clr.l   stems_yes_n         | a double tap: the pair is used up
        tst.l   stems_state
        bne.s   .Lyk_stock          | armed, recording or saving: never touched
        moveq   #1,%d1
        move.l  %d1,stems_yes_fire
        addq.l  #1,stems_yes_fires
        bra.s   .Lyk_stock
.Lyk_first:
        move.l  %d0,stems_yes_t
        moveq   #1,%d1
        move.l  %d1,stems_yes_n
.Lyk_stock:
        move.l  8(%sp),-(%sp)       | the stock handler, as a subroutine, on copies
        move.l  8(%sp),-(%sp)       | of its two arguments (it rewrites them for its toast)
        bsr.s   .Lyk_call
        addq.l  #8,%sp
        tst.l   stems_yes_fire
        beq.s   .Lyk_out
        bsr.w   stems_action        | IDLE: arms (no card or no task: its row says so)
        moveq   #ST_ARMED,%d0
        cmp.l   stems_state,%d0
        bne.s   .Lyk_out
        pea     TOAST_TICKS
        pea     lbl_yes_armed
        jsr     TOAST
        addq.l  #8,%sp
.Lyk_out:
        rts
.Lyk_call:
        move.l  4(%sp),%d1          | the stock's first two instructions, replayed
        move.l  8(%sp),%d0
        jmp     YES_BACK            | its rts, or its toast's, comes back here

| ---- keys: UP/DOWN move (skipping PEAK); LEFT/RIGHT pick a pair row's
| field; YES runs the row -------------------------------------------------
stems_ud:
        lea     -12(%sp),%sp
        movem.l %d2-%d4,(%sp)
        moveq   #1,%d0                  | DOWN
        moveq   #KUP,%d1
        cmp.l   16(%sp),%d1
        bne.s   .Lsw_udir
        moveq   #-1,%d0                 | UP
.Lsw_udir:
        move.l  stems_list+LIST_SEL,%d2 | d2: the row it leaves (and stays on at either end)
        move.l  %d2,%d1
        add.l   %d0,%d1
        bmi.s   .Lsw_udone
        moveq   #MENU_ROWS,%d3
        cmp.l   %d3,%d1
        bge.s   .Lsw_udone
        cmpi.l  #ROW_PEAK,%d1
        bne.s   .Lsw_uok
        add.l   %d0,%d1                 | PEAK has no action: the row past it (STEM REC, T1)
.Lsw_uok:
        move.l  %d1,stems_list+LIST_SEL
        move.l  stems_list+LIST_TOP,%d0
        cmp.l   %d0,%d1
        bge.s   .Lsw_ubot
        move.l  %d1,stems_list+LIST_TOP     | above the pane: the new top
        bra.s   .Lsw_ufield
.Lsw_ubot:
        addq.l  #MENU_VISIBLE-1,%d0
        cmp.l   %d0,%d1
        ble.s   .Lsw_ufield
        move.l  %d1,%d0
        subq.l  #MENU_VISIBLE-1,%d0
        move.l  %d0,stems_list+LIST_TOP     | below it: the new bottom
| The field, from one pair row onto the other: kept where that one has it
| (STEREO always, B only in mono), else the first; any other row, the first.
.Lsw_ufield:
        move.l  %d2,%d3
        subi.l  #ROW_AB,%d3
        moveq   #2,%d4
        cmp.l   %d4,%d3
        bcc.s   .Lsw_ufirst             | from a row that isn't a pair (unsigned: above it too)
        move.l  %d1,%d3
        subi.l  #ROW_AB,%d3
        cmp.l   %d4,%d3
        bcc.s   .Lsw_ufirst             | onto one that isn't
        moveq   #FIELD_IN2,%d0
        cmp.l   stems_field,%d0
        bne.s   .Lsw_udone
        addq.l  #1,%d3                  | the new pair's format bit: 1 AB, 2 CD
        move.l  stems_fmt,%d0
        btst    %d3,%d0
        beq.s   .Lsw_udone              | in mono: it has a second input
.Lsw_ufirst:
        clr.l   stems_field
.Lsw_udone:
        movem.l (%sp),%d2-%d4
        lea     12(%sp),%sp
        bra.w   stems_draw
| LEFT and RIGHT: on a pair row the field before or after, through the ones
| it has (AB and STEREO in stereo; A, B and STEREO in mono), stopping at
| either end; on any other row, nothing.
stems_lr:
        lea     -8(%sp),%sp
        movem.l %d2-%d3,(%sp)
        move.l  stems_list+LIST_SEL,%d2
        subi.l  #ROW_AB,%d2
        moveq   #2,%d0
        cmp.l   %d0,%d2
        bcc.s   .Llr_out                | not a pair row
        addq.l  #1,%d2                  | its format bit: 1 AB, 2 CD
        move.l  stems_field,%d3         | d3: the field now
        move.l  %d3,%d0
        moveq   #KRIGHT,%d1
        cmp.l   12(%sp),%d1
        bne.s   .Llr_left
        addq.l  #1,%d0                  | RIGHT: the next field
        moveq   #FIELD_ST,%d1
        cmp.l   %d1,%d0
        bgt.s   .Llr_out                | STEREO, the last, already
        bra.s   .Llr_has
.Llr_left:
        subq.l  #1,%d0                  | LEFT: the one before
        bmi.s   .Llr_out                | the first already
.Llr_has:
        move.l  stems_fmt,%d1
        btst    %d2,%d1
        beq.s   .Llr_set                | mono: A, B, STEREO
        moveq   #FIELD_IN2,%d1
        cmp.l   %d1,%d0
        bne.s   .Llr_set
        moveq   #FIELD_ST,%d0           | stereo has no B: RIGHT from AB is STEREO,
        moveq   #FIELD_ST,%d1
        cmp.l   %d1,%d3
        bne.s   .Llr_set
        moveq   #FIELD_IN1,%d0          | LEFT from STEREO is AB
.Llr_set:
        move.l  %d0,stems_field
        movem.l (%sp),%d2-%d3
        lea     8(%sp),%sp
        bra.w   stems_draw
.Llr_out:
        movem.l (%sp),%d2-%d3
        lea     8(%sp),%sp
        rts
stems_yes:
        move.l  stems_list+LIST_SEL,%d0
        mulu.w  #ROW_LEN,%d0
        lea     stems_rows,%a0
        move.l  ROW_ACTION(%a0,%d0.l),%d1
        beq.s   .Lsw_ydraw
        move.l  %d1,%a0
        jsr     (%a0)
.Lsw_ydraw:
        bra.w   stems_draw
| ---- draw --------------------------------------------------------------
| d0=x d1=y a0=str a5=surface
stems_text:
        move.l  %a0,-(%sp)
        pea     -1
        move.l  %d1,-(%sp)
        move.l  %d0,-(%sp)
        move.l  %a5,-(%sp)
        pea     FONT
        jsr     TEXT
        lea     24(%sp),%sp
        rts
| d0 = x1, d1 = x2, d3 = a row's bar (its bottom); a5 = surface: invert
| x1..x2 over the row, as PERSONALIZE's bar does. Before 27 Oct 2026 the
| bar reached w-3, a column no clear reset, and it flickered with each new
| second (Yves's MKII); PERSONALIZE's stops at 107.
stems_invert:
        pea     -1
        move.l  %d3,-(%sp)
        addq.l  #6,(%sp)                | y2: the glyph's top
        move.l  %d1,-(%sp)
        move.l  %d3,-(%sp)
        move.l  %d0,-(%sp)
        move.l  %a5,-(%sp)
        jsr     BOX
        lea     24(%sp),%sp
        rts
stems_draw:
        lea     -44(%sp),%sp
        movem.l %d2-%d7/%a2-%a5,(%sp)
        move.l  stems_win,%d0
        beq.w   .Lsw_dout
        move.l  stems_lgen,%d2          | the labels this draw shows (stems_ui_tick)
        move.l  %d2,stems_drawn
        movea.l %d0,%a4                 | the window
        lea     36(%a4),%a5             | its surface
| MAIN MENU's frame (0x40064d7c): the band reads <set>/<project>, cut to
| what fits, then the inside is cleared.
        pea     PROJ_NAME
        pea     SET_NAME
        pea     TITLE_FMT
        pea     stems_title
        jsr     SPRINTF
        lea     16(%sp),%sp
        pea     stems_title
        pea     WINW-6
        pea     FONT
        jsr     TEXTFIT
        lea     12(%sp),%sp
        lea     stems_title,%a0
        clr.b   (%a0,%d0.l)
        clr.l   -(%sp)
        pea     stems_title
        move.l  %a4,-(%sp)
        jsr     WTITLE
        lea     12(%sp),%sp
        move.l  %a5,-(%sp)
        jsr     WINSIDE
        addq.l  #4,%sp
| PERSONALIZE's page (0x40068e00). Elektron y: 0 at the bottom. The title
| right-aligned 6 from the edge and the icon at 6, both 20 under the top;
| a rule beneath them; the scroll arrows beside the first and last row.
        move.l  (%a5),%d7               | d7: w
        move.l  4(%a5),%d6
        subi.l  #20,%d6                 | d6: h - 20
        pea     stems_cat_label
        pea     -1
        pea     FONT
        jsr     TEXTW
        lea     12(%sp),%sp
        move.l  %d7,%d1
        subq.l  #6,%d1
        sub.l   %d0,%d1
        move.l  %d1,%d0
        move.l  %d6,%d1
        addq.l  #2,%d1
        lea     stems_cat_label,%a0
        bsr.w   stems_text
        move.l  %d6,-(%sp)
        pea     6
        move.l  %a5,-(%sp)
        pea     stems_icon
        jsr     ICON
        lea     16(%sp),%sp
        pea     1
        move.l  %d7,%d0
        subq.l  #6,%d0
        move.l  %d0,-(%sp)
        move.l  %d6,%d0
        subq.l  #1,%d0
        move.l  %d0,-(%sp)
        pea     4
        move.l  %a5,-(%sp)
        jsr     RULE
        lea     20(%sp),%sp
        move.l  stems_list+LIST_TOP,%d5 | d5: the first row shown
        tst.l   %d5
        ble.s   .Lsw_dnoup
        pea     ARROW_UP
        pea     1
        pea     ROW0_Y+1
        move.l  %d7,%d0
        subq.l  #8,%d0
        move.l  %d0,-(%sp)
        move.l  %a5,-(%sp)
        pea     FONT
        jsr     TEXT
        lea     24(%sp),%sp
.Lsw_dnoup:
        moveq   #MENU_ROWS-MENU_VISIBLE,%d0
        cmp.l   %d0,%d5
        bge.s   .Lsw_dnodown
        pea     ARROW_DOWN
        pea     1
        pea     ROW0_Y+1-(MENU_VISIBLE-1)*ROW_PITCH
        move.l  %d7,%d0
        subq.l  #8,%d0
        move.l  %d0,-(%sp)
        move.l  %a5,-(%sp)
        pea     FONT
        jsr     TEXT
        lea     24(%sp),%sp
.Lsw_dnodown:
| Five rows: the label at 4, the value at 77, the bar from 3 to 107 on the
| cursor's row; a pair row draws its own fields (stems_draw_pair).
        move.l  stems_list+LIST_SEL,%d6 | d6: the cursor's row
        moveq   #0,%d4                  | d4: the rows drawn
        moveq   #ROW0_Y,%d3             | d3: this row's bar
.Lsw_drow:
        move.l  %d5,%d2
        add.l   %d4,%d2                 | d2: the row
        moveq   #MENU_ROWS,%d0
        cmp.l   %d0,%d2
        bge.s   .Lsw_ddirty
        move.l  %d2,%d0
        subi.l  #ROW_AB,%d0
        moveq   #2,%d1
        cmp.l   %d1,%d0
        bcc.s   .Lsw_dplain
        bsr.w   stems_draw_pair
        bra.s   .Lsw_dnext
.Lsw_dplain:
        lea     stems_rows,%a2
        move.l  %d2,%d0
        mulu.w  #ROW_LEN,%d0
        adda.l  %d0,%a2
        moveq   #4,%d0
        move.l  %d3,%d1
        addq.l  #1,%d1
        movea.l (%a2),%a0
        bsr.w   stems_text              | the label
        move.l  ROW_VALUE(%a2),%d0
        beq.s   .Lsw_dbar
        movea.l %d0,%a0
        moveq   #VALUE_X,%d0
        move.l  %d3,%d1
        addq.l  #1,%d1
        bsr.w   stems_text              | the value
.Lsw_dbar:
        cmp.l   %d6,%d2
        bne.s   .Lsw_dnext
        moveq   #BAR_X1,%d0
        moveq   #BAR_X2,%d1
        bsr.w   stems_invert
.Lsw_dnext:
        subq.l  #ROW_PITCH,%d3
        addq.l  #1,%d4
        moveq   #MENU_VISIBLE,%d0
        cmp.l   %d0,%d4
        blt.s   .Lsw_drow
.Lsw_ddirty:
        moveq   #1,%d0
        move.l  %d0,SCRDIRTY
.Lsw_dout:
        movem.l (%sp),%d2-%d7/%a2-%a5
        lea     44(%sp),%sp
        rts
| ---- a pair row, from stems_draw: d2 = the row, d3 = its bar, d6 = the
| cursor's row; a5 = surface. In stereo: AB and its box, STEREO and its
| box. In mono: A and B, each with its box, then STEREO. The boxes stand on
| fixed columns, so both rows' first boxes line up whatever each pair is
| (Yves, 27 Oct 2026); STEREO's is on the value column. With the cursor on
| the row, its field's name is inverted, as stock MIDI SYNC marks the one
| under its cursor. The columns are the small UI font's widths (TEXTW): AB
| 7 pixels, A to D 3, STEREO 23, a space 2, and 1 between characters.
stems_draw_pair:
        lea     -32(%sp),%sp
        movem.l %d2-%d7/%a2-%a3,(%sp)
        move.l  %d2,%d4
        subi.l  #ROW_AB,%d4             | d4: the pair, 0 AB, 1 CD
        moveq   #3,%d5                  | d5: the inputs off, bit 0 the first, bit 1 the second
        move.l  stems_tracks,%d0
        moveq   #K_AB,%d1
        add.l   %d4,%d1
        btst    %d1,%d0
        beq.s   .Ldp_mode               | the pair off: both
        moveq   #0,%d5
        lea     pair_stereo,%a2
        moveq   #1,%d1
        add.l   %d4,%d1
        move.l  stems_fmt,%d0
        btst    %d1,%d0
        bne.s   .Ldp_fields             | stereo: on, whatever was left out
        move.l  stems_tracks,%d0
        moveq   #12,%d1
        add.l   %d4,%d1
        add.l   %d4,%d1
        lsr.l   %d1,%d0
        moveq   #3,%d1
        and.l   %d1,%d0                 | the inputs left out
        cmp.l   %d1,%d0
        beq.s   .Ldp_mode               | both reads as neither (stems_layout)
        move.l  %d0,%d5
.Ldp_mode:
        lea     pair_mono,%a2
        moveq   #1,%d1
        add.l   %d4,%d1
        move.l  stems_fmt,%d0
        btst    %d1,%d0
        beq.s   .Ldp_fields
        lea     pair_stereo,%a2
.Ldp_fields:
        move.l  (%a2)+,%d7              | d7: the fields; a2: the first
.Ldp_field:
        movea.l 4(%a2),%a0              | its name on the AB row
        tst.l   %d4
        beq.s   .Ldp_name
        movea.l 8(%a2),%a0              | on the CD row
.Ldp_name:
        move.l  12(%a2),%d0
        move.l  %d3,%d1
        addq.l  #1,%d1
        bsr.w   stems_text
        lea     box_off,%a0
        move.l  (%a2),%d0               | which field
        cmpi.l  #FIELD_ST,%d0
        bne.s   .Ldp_input
        moveq   #1,%d1
        add.l   %d4,%d1
        move.l  stems_fmt,%d0
        btst    %d1,%d0
        beq.s   .Ldp_box
        lea     box_on,%a0
        bra.s   .Ldp_box
.Ldp_input:
        btst    %d0,%d5
        bne.s   .Ldp_box
        lea     box_on,%a0
.Ldp_box:
        move.l  20(%a2),%d0
        move.l  %d3,%d1
        addq.l  #1,%d1
        bsr.w   stems_text
        cmp.l   %d6,%d2
        bne.s   .Ldp_next               | the cursor is on another row
        move.l  stems_field,%d0
        cmp.l   (%a2),%d0
        bne.s   .Ldp_next
        move.l  12(%a2),%d0
        move.l  %d0,%d1
        add.l   16(%a2),%d1             | to the name's last column, one past it
        subq.l  #1,%d0                  | from one before
        bsr.w   stems_invert
.Ldp_next:
        lea     24(%a2),%a2
        subq.l  #1,%d7
        bne.s   .Ldp_field
        movem.l (%sp),%d2-%d7/%a2-%a3
        lea     32(%sp),%sp
        rts
| ---- the UI task's loop, after each message: redraw STEMS if it's stale -
| The detour at UI_RECV_SITE replaces the three stock instructions after
| the loop's queue_receive returns (d0 = the message). TUNER and SCOPE
| claim the loop's head, 0x40056c72; this is the site after it. Only the
| UI task draws: the writer task and the hook rewrite labels and bump
| stems_lgen after, and a draw records the stems_lgen it shows. So a
| change shows at the UI task's next message, never into a closed window
| (WDESTROY zeroes stems_win). d0 is the stock's from mvs.b on; a0 is the
| message, kept.
        .equ    UI_RECV_BACK,  0x40056c82   | the stock's moveq #1,%d1 after the three
        .global stems_ui_tick
stems_ui_tick:
        movea.l %d0,%a0             | stock: the message
        addq.l  #4,%sp              | stock: queue_receive's argument
        tst.l   stems_yes_n         | a first tap of YES waiting (stems_yes_key)
        beq.s   .Lut_win
        move.l  DTCN3,%d0
        sub.l   stems_yes_t,%d0
        cmpi.l  #TAP_COUNTS,%d0
        bcs.s   .Lut_win
        clr.l   stems_yes_n         | its 0.4 s are over: DTCN3 wraps every 32.5 s, so a
.Lut_win:                           | tap left waiting would pair with a much later press
        tst.l   stems_win
        beq.s   .Lut_stock          | STEMS closed: nothing to draw
        move.l  stems_lgen,%d0
        cmp.l   stems_drawn,%d0
        beq.s   .Lut_stock          | the screen shows these labels already
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        bsr.w   stems_draw
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
.Lut_stock:
        mvs.b   (%a0),%d0           | stock: the message's kind
        jmp     UI_RECV_BACK
| Input layer: {0, keys, encoders, 0, 0, -1, -1}. Key record 26 B.
        .balign 4
STEMS_LAYER:
        .long   0, STEMS_KEYS, STEMS_ENCS, 0, 0, -1, -1
STEMS_KEYS:
        .byte   0x33, 0                 | UP
        .long   stems_ud, 0, stems_ud, 0, 0
        .word   15, 5
        .byte   0x20, 0                 | DOWN
        .long   stems_ud, 0, stems_ud, 0, 0
        .word   15, 5
        .byte   0x34, 0                 | LEFT
        .long   stems_lr, 0, 0, 0, 0
        .word   0, 0
        .byte   0x21, 0                 | RIGHT
        .long   stems_lr, 0, 0, 0, 0
        .word   0, 0
        .byte   0x31, 0                 | YES
        .long   stems_yes, 0, 0, 0, 0
        .word   0, 0
        .byte   0x32, 0                 | NO
        .long   stems_close, 0, 0, 0, 0
        .word   0, 0
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0
        .word   0, 0
STEMS_ENCS:
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0
        .balign 4
stems_win:  .long 0
stems_live: .long 0
stems_field: .long 0                        | on a pair row: FIELD_IN1, FIELD_IN2 or FIELD_ST
stems_list:
        .long   MENU_ROWS, 0, 0, 0, MENU_VISIBLE, MENU_ROWS, stems_rows
stems_rows:                                 | label, value, action; a pair row's value is its fields
        .long   lbl_stemrec, lbl_ready, stems_action, 0, 0, 0
        .long   lbl_peak, lbl_pct0, 0, 0, 0, 0              | PEAK: no action, the cursor skips it
        .long   lbl_t1, box_on, stems_source_action, 0, 0, 0
        .long   lbl_t2, box_off, stems_source_action, 0, 0, 0
        .long   lbl_t3, box_off, stems_source_action, 0, 0, 0
        .long   lbl_t4, box_off, stems_source_action, 0, 0, 0
        .long   lbl_t5, box_off, stems_source_action, 0, 0, 0
        .long   lbl_t6, box_off, stems_source_action, 0, 0, 0
        .long   lbl_t7, box_off, stems_source_action, 0, 0, 0
        .long   lbl_t8, box_off, stems_source_action, 0, 0, 0
        .long   lbl_main, box_off, stems_source_action, 0, 0, 0
        .long   lbl_cue, box_off, stems_source_action, 0, 0, 0
        .long   lbl_ab, 0, stems_pair_action, 0, 0, 0
        .long   lbl_cd, 0, stems_pair_action, 0, 0, 0
        .long   lbl_b24, box_on, stems_switch_action, 0, 0, 0
| A pair row's fields (stems_draw_pair): their count, then each: its field
| (stems_field), its name on the AB row and on the CD row, the name's x and
| width, its box's x
pair_stereo:
        .long   2
        .long   FIELD_IN1, lbl_ab, lbl_cd, 4, 7, 15
        .long   FIELD_ST, lbl_stereo, lbl_stereo, 50, 23, VALUE_X
pair_mono:
        .long   3
        .long   FIELD_IN1, lbl_a, lbl_c, 4, 3, 15
        .long   FIELD_IN2, lbl_b, lbl_d, 28, 3, 35
        .long   FIELD_ST, lbl_stereo, lbl_stereo, 50, 23, VALUE_X
st_by_state:    .long   lbl_ready, lbl_armed, 0, lbl_saving             | STEM REC's value; RECORDING is the task's
err_names:      .long   0, err_ring, err_path, err_open, err_exists, err_write, err_seek, err_close, err_task
stems_title:    .space  64          | the title band: <set>/<project>
lbl_stemrec:    .asciz  "STEM REC"
lbl_saving:     .asciz  "SAVING"
lbl_ready:      .asciz  "READY"
lbl_armed:      .asciz  "ARMED"
lbl_done:       .asciz  "DONE"
lbl_nocard:     .asciz  "NO CARD"
lbl_empty:      .asciz  ""
lbl_peak:       .asciz  "PEAK"
lbl_pct0:       .asciz  "0%"
err_ring:       .asciz  "RING FULL"         | ERR_OVERFLOW
err_path:       .asciz  "PATH FAILED"       | ERR_PATH
err_open:       .asciz  "OPEN FAILED"       | ERR_OPEN
err_exists:     .asciz  "SAME MINUTE"       | ERR_EXISTS: 99 takes in the minute
lbl_yes_armed:  .asciz  "STEMS ARMED"       | the main page's toast after a double tap of YES
err_write:      .asciz  "WRITE FAILED"      | ERR_WRITE
err_seek:       .asciz  "SEEK FAILED"       | ERR_SEEK
err_close:      .asciz  "CLOSE FAILED"      | ERR_CLOSE
err_task:       .asciz  "TASK FAILED"       | ERR_TASK
lbl_t1:         .asciz  "T1"
lbl_t2:         .asciz  "T2"
lbl_t3:         .asciz  "T3"
lbl_t4:         .asciz  "T4"
lbl_t5:         .asciz  "T5"
lbl_t6:         .asciz  "T6"
lbl_t7:         .asciz  "T7"
lbl_t8:         .asciz  "T8"
lbl_master:     .asciz  "MASTER"            | T8's value with MASTER TRACK on: T8 is MAIN, not a source
lbl_main:       .asciz  "MAIN"
lbl_cue:        .asciz  "CUE"
lbl_ab:         .asciz  "AB"
lbl_cd:         .asciz  "CD"
lbl_a:          .asciz  "A"
lbl_b:          .asciz  "B"
lbl_c:          .asciz  "C"
lbl_d:          .asciz  "D"
lbl_stereo:     .asciz  "STEREO"
lbl_b24:        .asciz  "24 BIT"
box_off:        .byte   0x15, 0             | the small UI font's checkboxes, as PERSONALIZE's
box_on:         .byte   0x16, 0
fmt_rec:        .asciz  "%02d:%02d"
fmt_peak:       .asciz  "%d%s"              | "%" as an argument: %% is untested in the stock sprintf
| The take's log (perf design 3), a line each, where BRAIN keeps its files
fmt_log:        .asciz  "/BRAIN/STEMS/%s.TXT"
nm_brain:       .asciz  "/BRAIN"
nm_logdir:      .asciz  "/BRAIN/STEMS"
| The .ot's first 23 bytes: FORM, a zero size, DPS1SMPA, then 00 00 00 00 00 02 00
ot_hdr:         .ascii  "FORM"
                .byte   0,0,0,0
                .ascii  "DPS1SMPA"
                .byte   0,0,0,0,0,2,0
lbl_ok:         .asciz  "OK"
st_f_take:      .asciz  "STEM REC STATS %s\r\n"
st_f_status:    .asciz  "status %s\r\n"
st_f_take2:     .asciz  "%d frames, %d s, %d files, %d bits\r\n"
st_f_ring:      .asciz  "ring peak %d of %d frames\r\n"
st_f_writes:    .asciz  "card writes %d, %d ms in all, longest %d us\r\n"
st_f_wfast:     .asciz  "card fastest write %d KB/s\r\n"
st_f_wrec:      .asciz  "card rec %d ms %d KB %d us/KB\r\n"
st_f_wsav:      .asciz  "card save %d ms %d KB %d us/KB\r\n"
st_f_sleep:     .asciz  "writer longest sleep %d us, asks %d\r\n"
st_f_hook:      .asciz  "hook mean %d us, longest %d us\r\n"
st_f_pmean:     .asciz  "hook parts mean ns: mirror %d, buses %d, gains %d, tracks %d\r\n"
st_f_plong:     .asciz  "hook parts longest ns: mirror %d, buses %d, gains %d, tracks %d\r\n"
st_f_frame:     .asciz  "hook and frame routine mean %d us, longest %d us, %d frames\r\n"
st_f_card:      .asciz  "card udma %d mwdma %d, cluster %d sectors\r\n"
st_f_yes:       .asciz  "yes gap %d ms, double taps %d\r\n"
        .even
pct_sign:       .asciz  "%"
        .balign 2

| ---- the menu action: action(0), in the UI task ------------------------
| IDLE arms: the hook starts the take at the first playing frame, which is
| the next frame if the sequencer already plays. ARMED cancels. RECORDING
| stops. FINISHING is ignored. Arming resets the counters and the ring's
| offsets; a test may poke them afterwards (the port's pokes land after
| this call).
        .global stems_action
stems_action:
        lea     -8(%sp),%sp
        movem.l %d2-%d3,(%sp)
        tst.l   CARD_MOUNTED        | no card: say so, and change nothing else
        beq.w   .La_nocard
        tst.l   stems_task_made     | the writer task, created once (STEM_REC.md 3.8)
        bne.s   .La_made
        bsr.w   stems_task_create   | d0 = 1 when the task exists
        tst.l   %d0
        beq.w   .La_notask          | could not create it: stay IDLE, say so
        moveq   #1,%d0
        move.l  %d0,stems_task_made
.La_made:
        move.w  %sr,%d2
        move.w  #0x2700,%sr         | no frame hook between read and write
        move.l  stems_state,%d0
        tst.l   %d0
        bne.s   .La_busy
        clr.l   stems_wr            | IDLE: a fresh take
        clr.l   stems_rd
        clr.l   stems_frames
        clr.l   stems_peak
        clr.l   stems_status
        clr.l   stems_took          | the new take's result replaces the last one's
        lea     stems_st,%a0        | the readout starts over
        moveq   #ST_LONGS,%d1
.La_st:
        clr.l   (%a0)+
        subq.l  #1,%d1
        bne.s   .La_st
        moveq   #ST_ARMED,%d1
        bra.s   .La_set
.La_busy:
        moveq   #ST_ARMED,%d1
        cmp.l   %d1,%d0
        bne.s   .La_notarmed
        moveq   #ST_IDLE,%d1        | ARMED: cancel
        bra.s   .La_set
.La_notarmed:
        moveq   #ST_RECORDING,%d1
        cmp.l   %d1,%d0
        bne.s   .La_unmask          | FINISHING: ignored
        moveq   #ST_FINISHING,%d1   | RECORDING: stop
.La_set:
        move.l  %d1,stems_state
.La_unmask:
        move.w  %d2,%sr
        bsr.w   stems_ui_state      | STEM REC's row, at once
.La_out:
        movem.l (%sp),%d2-%d3
        lea     8(%sp),%sp
        rts
.La_nocard:                         | no card: say so, and change nothing else
        lea     lbl_nocard,%a0
        lea     lbl_stemrec,%a1
        bra.s   .La_say
.La_notask:                         | the task couldn't be made: stay IDLE, say so,
        lea     lbl_empty,%a0       | as a take's failure is said: in the label
        lea     err_task,%a1
.La_say:
        move.l  %a1,stems_rows
        move.l  %a0,stems_rows+ROW_VALUE
        bra.s   .La_out

| ---- STEM REC's row from the state, at once (the actions) ---------------
| Fixed strings only, in the UI task. The action never leaves the state
| RECORDING (the hook makes it), so st_by_state's RECORDING entry is 0: the
| task's time, left alone. The label is STEM REC again (a failure's name
| goes with the next take). Arming also shows a new take's PEAK 0%.
stems_ui_state:
        move.l  stems_state,%d0
        lea     lbl_stemrec,%a0
        move.l  %a0,stems_rows
        lea     st_by_state,%a0
        move.l  (%a0,%d0.l*4),%d1
        beq.s   .Lv_peak
        move.l  %d1,stems_rows+ROW_VALUE
.Lv_peak:
        moveq   #ST_ARMED,%d1
        cmp.l   %d1,%d0
        bne.s   .Lv_out
        lea     lbl_pct0,%a0
        move.l  %a0,stems_rows+ROW_PEAK*ROW_LEN+ROW_VALUE
.Lv_out:
        rts

| ---- a source row's action (T1-T8, MAIN, CUE): action(0), in the UI
| task. The row under the cursor names the source (the list's absolute
| selection, less T1's row, as octalab's checkbox rows do). Locked while a
| take records or saves: the take keeps the sources it latched at its
| start, and the rows show what records. The last source that's on stays
| on, so a take always has a file the rows show. The test and the flip run
| with interrupts masked, so the hook can't latch between them. With
| MASTER TRACK on, T8's value reads MASTER (stems_m8check) and its row does
| nothing: T8 is MAIN then, and a take doesn't record it (stems_layout).
        .global stems_source_action, stems_pair_action
stems_source_action:
        lea     -8(%sp),%sp
        movem.l %d2-%d3,(%sp)
        move.l  stems_list+LIST_SEL,%d3
        subq.l  #ROW_SRC0,%d3               | source k, 0..9
        moveq   #NSRC,%d0
        cmp.l   %d0,%d3
        bcc.s   .Lk_out                     | not a source row (unsigned: below T1 too)
        move.w  %sr,%d2
        move.w  #0x2700,%sr
        move.l  stems_state,%d1
        moveq   #ST_RECORDING,%d0
        cmp.l   %d0,%d1
        bcc.s   .Lk_keep                    | RECORDING or FINISHING: locked
        moveq   #7,%d0
        cmp.l   %d0,%d3
        bne.s   .Lk_flip
        tst.b   MASTER_TRK
        bne.s   .Lk_keep                    | T8 with MASTER TRACK on: MAIN, not a source
.Lk_flip:
        moveq   #1,%d0
        lsl.l   %d3,%d0                     | the source's bit
        move.l  stems_tracks,%d1
        eor.l   %d0,%d1
        movea.l %d1,%a0                     | the new word
        andi.l  #SRC_BITS,%d1
        beq.s   .Lk_keep                    | the last source on: it stays on
        move.l  %a0,stems_tracks
        move.w  %d2,%sr
        move.l  %a0,%d1
        lea     box_off,%a0
        and.l   %d0,%d1
        beq.s   .Lk_value
        lea     box_on,%a0
.Lk_value:
        move.l  %d3,%d1
        addq.l  #ROW_SRC0,%d1
        moveq   #ROW_LEN,%d0
        mulu.l  %d0,%d1
        movea.l %d1,%a1
        adda.l  #stems_rows,%a1
        move.l  %a0,ROW_VALUE(%a1)          | the row's checkbox
        bra.s   .Lk_out
.Lk_keep:
        move.w  %d2,%sr
.Lk_out:
        movem.l (%sp),%d2-%d3
        lea     8(%sp),%sp
        rts

| ---- a pair row's action (AB, CD): action(0), in the UI task, on the
| field under the cursor (stems_field). In stereo, AB turns the pair on or
| off. STEREO off splits it, A and B both as AB was (nothing left out);
| STEREO on joins them, on if either was (the pair's bit already says so).
| In mono, A and B are each on or off: the pair's bit is on while either
| is, and OUT_BITS name the one left out (both left out is the pair off).
| Locked, and the last source kept on, as the source rows are.
stems_pair_action:
        lea     -24(%sp),%sp
        movem.l %d2-%d7,(%sp)
        move.l  stems_list+LIST_SEL,%d3
        subi.l  #ROW_AB,%d3                 | d3: the pair, 0 AB, 1 CD
        moveq   #2,%d0
        cmp.l   %d0,%d3
        bcc.w   .Lp_out                     | not a pair row (unsigned: above it too)
        move.w  %sr,%d2
        move.w  #0x2700,%sr
        move.l  stems_state,%d1
        moveq   #ST_RECORDING,%d0
        cmp.l   %d0,%d1
        bcc.w   .Lp_keep                    | RECORDING or FINISHING: locked
        move.l  stems_tracks,%d4
        move.l  stems_fmt,%d5
        moveq   #12,%d1
        add.l   %d3,%d1
        add.l   %d3,%d1                     | d1: its first input's left-out bit, 12 or 14
        moveq   #1,%d0
        add.l   %d3,%d0                     | d0: its format bit, 1 or 2
        moveq   #FIELD_ST,%d6
        cmp.l   stems_field,%d6
        bne.s   .Lp_input
        bchg    %d0,%d5                     | STEREO
        beq.s   .Lp_set                     | on: joined, as the pair's bit says
        bclr    %d1,%d4                     | off: split, nothing left out
        addq.l  #1,%d1
        bclr    %d1,%d4
        bra.s   .Lp_set
.Lp_input:
        btst    %d0,%d5
        beq.s   .Lp_mono
        tst.l   stems_field                 | stereo: AB alone (no second input)
        bne.s   .Lp_keep
        moveq   #K_AB,%d0
        add.l   %d3,%d0
        bchg    %d0,%d4
        bra.s   .Lp_check
.Lp_mono:
        moveq   #K_AB,%d0
        add.l   %d3,%d0                     | d0: the pair's bit
        move.l  %d4,%d6
        lsr.l   %d1,%d6
        moveq   #3,%d7
        and.l   %d7,%d6                     | d6: the inputs off, bit 0 the first, bit 1 the second
        cmp.l   %d7,%d6
        bne.s   .Lp_on
        moveq   #0,%d6                      | both left out reads as neither (stems_layout)
.Lp_on:
        btst    %d0,%d4
        bne.s   .Lp_flip
        moveq   #3,%d6                      | the pair off: both off
.Lp_flip:
        move.l  stems_field,%d7
        bchg    %d7,%d6                     | that input
        bclr    %d0,%d4                     | the bits again, from d6
        bclr    %d1,%d4
        addq.l  #1,%d1
        bclr    %d1,%d4
        subq.l  #1,%d1
        moveq   #3,%d7
        cmp.l   %d7,%d6
        beq.s   .Lp_check                   | both off: the pair off, nothing left out
        bset    %d0,%d4
        lsl.l   %d1,%d6
        or.l    %d6,%d4
.Lp_check:
        move.l  %d4,%d0
        andi.l  #SRC_BITS,%d0
        beq.s   .Lp_keep                    | the last source on: it stays on
.Lp_set:
        move.l  %d4,stems_tracks
        move.l  %d5,stems_fmt
.Lp_keep:
        move.w  %d2,%sr
.Lp_out:
        movem.l (%sp),%d2-%d7
        lea     24(%sp),%sp
        rts

| ---- 24 BIT's action: action(0) ------------------------------------------
| Flips bit 0 of stems_fmt; locked while a take records or saves, as the
| source rows are.
        .global stems_switch_action
stems_switch_action:
        move.l  %d2,-(%sp)
        moveq   #ROW_B24,%d0
        cmp.l   stems_list+LIST_SEL,%d0
        bne.s   .Lw_out
        move.w  %sr,%d2
        move.w  #0x2700,%sr
        move.l  stems_state,%d1
        moveq   #ST_RECORDING,%d0
        cmp.l   %d0,%d1
        bcc.s   .Lw_keep                    | locked while a take records or saves
        move.l  stems_fmt,%d1
        bchg    #0,%d1
        move.l  %d1,stems_fmt
        move.w  %d2,%sr
        lea     box_off,%a0
        btst    #0,%d1
        beq.s   .Lw_value
        lea     box_on,%a0
.Lw_value:
        move.l  %a0,stems_rows+ROW_B24*ROW_LEN+ROW_VALUE
        bra.s   .Lw_out
.Lw_keep:
        move.w  %d2,%sr
.Lw_out:
        move.l  (%sp)+,%d2
        rts

| ---- the frame hook: in the audio interrupt, IPL 5 ---------------------
| Reached by `jsr` from 0x40004b12. Calls nothing but the routine it
| displaced; uses no RTOS service; loops are bounded (8 tracks). Every
| frame it mirrors core 0's gains (stems_mirror); in IDLE that and two
| tests are its whole cost. The copy runs BEFORE the stock routine, which
| reads the same block.
|
| While recording, frame f finishes frame f, whose tracks frame f-1 staged
| into their rings: MAIN, CUE and the inputs of frame f go into theirs, and
| the frame is published. Then the tracks of frame f+1 are staged
| (GAIN_LAG). Staging reserves that frame, so the room test comes before
| it: a take stops when the next frame doesn't fit, at the last whole
| frame. A staged frame of a take that stops is never published. Every
| ring is written through the uncached alias, so the card reads the hook's
| bytes where they are (zero copy, STEM_REC.md 20.7).
|
| A recording frame is timed on DTCN3 for the readout: the hook from its
| entry, and the hook with the stock frame routine after it (stems_st_on).
| Four marks split the hook into parts that add up to it: the mirror, the
| buses (the state, this frame's buses and the publish), the gain probe
| and the tracks (the stage). A frame without a stage (the take's last)
| counts what follows the mirror as buses.
        .global stems_frame_hook
stems_frame_hook:
        tst.l   stems_state
        beq.w   .Lh_idle            | IDLE: the mirror only, and stock
        move.l  %d0,-(%sp)
        move.l  DTCN3,%d0
        move.l  %d0,stems_st_t0
        move.l  (%sp)+,%d0
        clr.l   stems_st_on
        bsr.w   stems_mirror
        tst.l   stems_trace
        beq.s   .Lh_notrace
        bsr.w   stems_trace_frame
.Lh_notrace:
        bsr.w   stems_m8check
        lea     -56(%sp),%sp
        movem.l %d0-%d7/%a0-%a5,(%sp)
        move.l  DTCN3,%d0           | the mirror's end (a timed frame sets the other marks
        move.l  %d0,stems_st_t1     | at .Lh_stage or .Lh_fin)
        move.l  stems_state,%d0
        moveq   #ST_FINISHING,%d1
        cmp.l   %d1,%d0
        beq.w   .Lh_out             | FINISHING: the hook adds nothing
        move.l  TRANSPORT,%d2       | running iff exactly 1 (Task 2)
        subq.l  #TRANSPORT_RUNNING,%d2   | Z set while the sequencer plays
        moveq   #ST_ARMED,%d1
        cmp.l   %d1,%d0
        bne.s   .Lh_rec
        tst.l   %d2                 | ARMED
        bne.w   .Lh_out             | still stopped (0 or 2)
        bsr.w   stems_layout        | latch the layout
        moveq   #ST_RECORDING,%d0
        move.l  %d0,stems_state
        clr.l   stems_staged
        moveq   #2,%d0
        cmp.l   stems_gqok,%d0
        bhi.w   .Lh_out             | the page before this one has no gains (REC while
                                    | playing): stage on the next frame, one frame later
        bra.w   .Lh_stage           | the take's first frame is the next one, as before
.Lh_rec:                            | RECORDING
        tst.l   %d2
        beq.s   .Lh_play
        moveq   #ST_FINISHING,%d0   | the sequencer stopped: 0 (STOP, end, rewind) or 2 (pause)
        move.l  %d0,stems_state
        bra.w   .Lh_out
.Lh_play:
        moveq   #1,%d0
        move.l  %d0,stems_st_on     | a recording frame: time it
        tst.l   stems_staged
        beq.s   .Lh_stage           | nothing staged yet: the take starts at the next frame
        bsr.w   stems_bus_frame     | this frame's buses, into their rings
        move.l  stems_wr,%d0
        addq.l  #1,%d0
        move.l  %d0,stems_wr        | publish after the data
        addq.l  #1,stems_tfr        | the take's own count: what the writer may take
        move.l  %d0,stems_frames
        move.l  %d0,%d1
        sub.l   stems_rd,%d0        | frames in the ring, this one included
        cmp.l   stems_peak,%d0
        bls.s   .Lh_nopeak
        move.l  %d0,stems_peak      | the take's largest fill (the menu's PEAK row)
.Lh_nopeak:
        cmpi.l  #MAX_FRAMES,%d1
        bcc.s   .Lh_fin             | the 60-minute cap
        cmp.l   stems_rframes,%d0
        bcs.s   .Lh_stage           | fewer than capacity: the next frame fits
        moveq   #ERR_OVERFLOW,%d0   | the card fell behind: stop at the last whole frame
        move.l  %d0,stems_status
.Lh_fin:
        move.l  DTCN3,%d0           | no stage: the buses end here
        move.l  %d0,stems_st_t2
        move.l  %d0,stems_st_t3
        moveq   #ST_FINISHING,%d0
        move.l  %d0,stems_state
        bra.s   .Lh_out
.Lh_stage:
        move.l  DTCN3,%d0
        move.l  %d0,stems_st_t2
        bsr.w   stems_gprobe        | the gains the stage reads, into the cache
        move.l  DTCN3,%d0
        move.l  %d0,stems_st_t3
        bsr.w   stems_stage         | the tracks of the next frame, into their rings
        moveq   #1,%d0
        move.l  %d0,stems_staged
.Lh_out:
        tst.l   stems_st_on
        beq.w   .Lh_rest
        move.l  DTCN3,%d1           | the hook's end
        move.l  %d1,%d0
        sub.l   stems_st_t0,%d0     | the hook's own time this frame
        ST_ACC  %d0, stems_st_hmax, stems_st_hsum
        move.l  stems_st_t1,%d0     | and its four parts, mark to mark, so they add up to it
        sub.l   stems_st_t0,%d0
        ST_ACC  %d0, stems_st_pmax, stems_st_psum
        move.l  stems_st_t2,%d0
        sub.l   stems_st_t1,%d0
        ST_ACC  %d0, stems_st_pmax+4, stems_st_psum+8
        move.l  stems_st_t3,%d0
        sub.l   stems_st_t2,%d0
        ST_ACC  %d0, stems_st_pmax+8, stems_st_psum+16
        sub.l   stems_st_t3,%d1
        ST_ACC  %d1, stems_st_pmax+12, stems_st_psum+24
.Lh_rest:
        movem.l (%sp),%d0-%d7/%a0-%a5
        lea     56(%sp),%sp
        jsr     FRAME_ROUTINE
        move.w  #0x2700,%sr
        tst.l   stems_st_on
        beq.s   .Lh_ret
        move.l  %d0,-(%sp)
        move.l  DTCN3,%d0
        sub.l   stems_st_t0,%d0     | with the stock frame routine
        ST_ACC  %d0, stems_st_fmax, stems_st_fsum
        addq.l  #1,stems_st_n
        move.l  (%sp)+,%d0
.Lh_ret:
        rts
.Lh_idle:
        bsr.w   stems_mirror
        tst.l   stems_trace
        beq.s   .Lh_m8
        bsr.w   stems_trace_frame
.Lh_m8:
        bsr.w   stems_m8check
.Lh_stock:
        jsr     FRAME_ROUTINE
        move.w  #0x2700,%sr
        rts

| ---- T8's row against MASTER TRACK, from the hook every frame -----------
| On a change of the MASTER TRACK byte, T8's value becomes MASTER, or its
| checkbox by its bit, which the row keeps underneath. The hook runs from
| boot, so the row is right before the writer task exists.
| Every register is kept.
stems_m8check:
        move.l  %d0,-(%sp)
        moveq   #0,%d0
        move.b  MASTER_TRK,%d0
        cmp.l   stems_m8last,%d0
        beq.s   .Lm8_out            | no change
        move.l  %d0,stems_m8last
        move.l  %a0,-(%sp)
        lea     lbl_master,%a0
        tst.l   %d0
        bne.s   .Lm8_set
        lea     box_off,%a0
        move.l  stems_tracks,%d0
        btst    #7,%d0
        beq.s   .Lm8_set
        lea     box_on,%a0
.Lm8_set:
        move.l  %a0,stems_rows+(ROW_SRC0+7)*ROW_LEN+ROW_VALUE
        addq.l  #1,stems_lgen       | after the label: the UI task redraws (stems_ui_tick)
        movea.l (%sp)+,%a0
.Lm8_out:
        move.l  (%sp)+,%d0
        rts

| ---- the layout, latched at the start edge (in the hook) ---------------
| The sources (with MASTER TRACK on, T8 left out, or MAIN for T8 alone)
| and the format, then the file table in file order (T1..T8,
| MAIN, CUE, AB or A B, CD or C D: a mono pair's inputs but those
| OUT_BITS leave out), a frame of every file and the rings'
| capacity; then each file's ring (stems_zlayout), its routine and argument
| (stems_ffn, stems_farg), the track files' count and their bytes in a
| frame. stems_lsrc's T1-T8 bits are exactly the track files, a file each:
| stems_mirror writes the gains of those slots only. Uses d0-d4 and a0-a2.
stems_layout:
        clr.l   stems_tfr           | the take's frames, counted by the hook from here
        move.l  TEMPO_PUB,%d0       | the tempo at the start edge, for the .ot files
        move.l  %d0,stems_ltempo
        move.l  stems_tracks,%d0
        move.l  %d0,%d4
        andi.l  #OUT_BITS,%d4       | the inputs a mono pair leaves out, latched beside
        andi.l  #SRC_BITS,%d0
        tst.b   MASTER_TRK
        beq.s   .Ll_any
        andi.l  #SRC_BITS-0x80,%d0  | MASTER TRACK on: T8 is MAIN (T8.wav would equal MAIN.wav)
        bne.s   .Ll_some
        move.l  #0x100,%d0          | T8 alone: MAIN, the same audio
        bra.s   .Ll_some
.Ll_any:
        tst.l   %d0
        bne.s   .Ll_some
        moveq   #1,%d0              | no source: T1
.Ll_some:
        or.l    %d4,%d0
        move.l  %d0,stems_lsrc
        move.l  stems_fmt,%d2
        andi.l  #7,%d2
        move.l  %d2,stems_lfmt
        moveq   #32,%d3             | one channel's frame: 16 samples of 2 bytes,
        btst    #0,%d2
        beq.s   .Ll_w
        moveq   #48,%d3             | or of 3 with 24 BIT
.Ll_w:
        lea     stems_ftab,%a0
        moveq   #0,%d1              | the kind
.Ll_src:
        btst    %d1,%d0
        beq.s   .Ll_next
        cmpi.l  #K_AB,%d1
        bcs.s   .Ll_stereo          | a track, MAIN or CUE: stereo
        move.l  %d1,%d2
        subi.l  #K_AB-1,%d2         | the format bit: 1 for AB, 2 for CD
        btst    %d2,stems_lfmt+3
        bne.s   .Ll_stereo          | the pair as one stereo file
        move.l  %d1,%d2             | two mono files: A B (or C D)
        subi.l  #K_AB,%d2
        add.l   %d2,%d2             | 0 for AB, 2 for CD
        move.l  %d0,%d4
        lsr.l   #8,%d4
        lsr.l   #4,%d4              | the left-out bits: A B C D
        lsr.l   %d2,%d4
        andi.l  #3,%d4              | this pair's: bit 0 its first input, bit 1 its second
        cmpi.l  #3,%d4
        bne.s   .Ll_out
        moveq   #0,%d4              | both left out reads as neither: a pair that's on has a file
.Ll_out:
        addi.l  #K_A,%d2
        swap    %d2
        lsl.l   #8,%d2
        ori.l   #0x10000,%d2
        add.l   %d3,%d2
        btst    #0,%d4
        bne.s   .Ll_second
        move.l  %d2,(%a0)+
.Ll_second:
        addi.l  #0x01000000,%d2     | the pair's second input
        btst    #1,%d4
        bne.s   .Ll_next
        move.l  %d2,(%a0)+
        bra.s   .Ll_next
.Ll_stereo:
        move.l  %d1,%d2
        swap    %d2
        lsl.l   #8,%d2              | kind << 24
        ori.l   #0x20000,%d2        | two channels
        add.l   %d3,%d2
        add.l   %d3,%d2
        move.l  %d2,(%a0)+
.Ll_next:
        addq.l  #1,%d1
        cmpi.l  #K_AB+2,%d1
        bne.w   .Ll_src
        move.l  %a0,%d0
        subi.l  #stems_ftab,%d0
        lsr.l   #2,%d0
        move.l  %d0,stems_nf
        moveq   #0,%d2              | a frame of every file
        lea     stems_ftab,%a0
.Ll_sum:
        moveq   #0,%d1
        move.w  2(%a0),%d1
        add.l   %d1,%d2
        addq.l  #4,%a0
        subq.l  #1,%d0
        bne.s   .Ll_sum
        move.l  %d2,stems_fbytes
        move.l  stems_nf,%d0        | the capacity: the ring less each file's slack, in frames
        move.l  #ZC_SLACK,%d1
        mulu.l  %d1,%d0
        neg.l   %d0
        addi.l  #RING_SIZE,%d0
        divu.l  %d2,%d0
        move.l  %d0,stems_rframes
        bsr.w   stems_zlayout       | each file's ring
.Ll_rd:                             | each file's routine and argument; the tracks' part
        movea.l #stems_track16,%a1
        movea.l #stems_bus16,%a2
        move.l  stems_lfmt,%d0
        btst    #0,%d0
        beq.s   .Ll_16
        movea.l #stems_track24,%a1
        movea.l #stems_bus24,%a2
.Ll_16:
        lea     stems_ftab,%a0
        moveq   #0,%d0              | track files
        moveq   #0,%d3              | their bytes in a frame
        move.l  stems_nf,%d2
.Ll_fn:
        move.l  (%a0)+,%d1          | kind << 24 | channels << 16 | bytes
        moveq   #0,%d4
        move.w  %d1,%d4             | the file's bytes in a frame
        swap    %d1
        andi.l  #0xff00,%d1
        lsr.l   #8,%d1              | the kind
        cmpi.l  #K_MAIN,%d1
        bcc.s   .Ll_bus
        addq.l  #1,%d0
        add.l   %d4,%d3
        lsl.l   #7,%d1              | k * 0x80: the track's block, and its gains' slot
        move.l  %a1,(STEMS_FN_OFF,%a0)
        bra.s   .Ll_arg
.Ll_bus:
        move.l  %a2,(STEMS_FN_OFF,%a0)
.Ll_arg:
        move.l  %d1,(STEMS_ARG_OFF,%a0)
        subq.l  #1,%d2
        bne.s   .Ll_fn
        move.l  %d0,stems_ntrk
        move.l  %d3,stems_tbytes
        rts

| ---- each file's ring, from stems_layout --------------------------------
| In file order from the region's first 512-byte boundary, each ring 512-
| aligned and followed by its margin:
| the capacity's bytes of the file and its header, in whole sectors, so
| that rframes x bytes a frame <= size - 44 and the hook never reaches a
| byte the card hasn't taken (STEM_REC.md 20.7). Sector 0 sits at the
| ring's start, or stems_zlead sectors before its end (a test seam: the
| take wraps soon). The writer's place is sector 0's; the hook's is past
| the header. Uses d0-d4 and a0-a1.
        .equ    ZR_SIZE,       stems_rsize-stems_rbase  | from a file's rbase entry to its rsize,
        .equ    ZR_WPOS,       stems_wpos-stems_rbase   | its wpos
        .equ    ZR_RPOS,       stems_rpos-stems_rbase   | and its rpos
stems_zlayout:
        lea     stems_ftab,%a0
        lea     stems_rbase,%a1
        move.l  #stems_ring+UNCACHED+511,%d4
        andi.l  #-512,%d4                   | this ring's base, 512-aligned
        move.l  stems_rframes,%d2
        move.l  stems_nf,%d3
.Lzl_file:
        moveq   #0,%d0
        move.w  2(%a0),%d0          | the file's bytes a frame
        mulu.l  %d2,%d0
        addi.l  #HDR_SIZE+511,%d0
        andi.l  #-512,%d0           | the ring's size
        move.l  %d4,(%a1)
        move.l  %d0,(ZR_SIZE,%a1)
        move.l  stems_zlead,%d1     | sector 0's place
        lsl.l   #8,%d1
        add.l   %d1,%d1             | the lead in bytes
        cmp.l   %d0,%d1
        bcs.s   .Lzl_lead
        moveq   #0,%d1              | no lead, or one past the ring: its start
.Lzl_lead:
        neg.l   %d1
        beq.s   .Lzl_ph
        add.l   %d0,%d1             | size - lead
.Lzl_ph:
        move.l  %d1,(ZR_RPOS,%a1)   | the writer starts at sector 0
        addi.l  #HDR_SIZE,%d1
        move.l  %d1,(ZR_WPOS,%a1)   | the hook, past the header
        add.l   %d0,%d4
        addi.l  #ZC_MARGIN,%d4      | the next ring's base
        addq.l  #4,%a0
        addq.l  #4,%a1
        subq.l  #1,%d3
        bne.s   .Lzl_file
        rts

| ---- the caller's EMAC state, saved and put back ---------------------------
| The moves run in integer mode, as the frame interrupt's own save does
| (0x4000ac96, 0x4000d968); the work runs in MACSR_FRAC. The hook runs
| before that save, inside whatever code the interrupt stopped, so ACC0
| and ACC1 hold that code's sums: they are cleared after the save, or
| the first mac.l into each adds into them. MACSR is read into an address register: stock never
| reads it into a data register (0x400031ac, 0x4000ac98). d0 and a0 are
| preserved.
stems_emac_in:
        move.l  %d0,-(%sp)
        move.l  %a0,-(%sp)
        move.l  %macsr,%a0
        move.l  %a0,stems_emac_save
        movea.l (%sp)+,%a0
        moveq   #0,%d0
        move.l  %d0,%macsr
        move.l  %acc0,%d0
        move.l  %d0,stems_emac_save+4
        move.l  %acc1,%d0
        move.l  %d0,stems_emac_save+8
        move.l  %accext01,%d0
        move.l  %d0,stems_emac_save+12
        moveq   #0,%d0
        move.l  %d0,%acc0
        move.l  %d0,%acc1
        move.l  %d0,%accext01
        moveq   #MACSR_FRAC,%d0
        move.l  %d0,%macsr
        move.l  (%sp)+,%d0
        rts
stems_emac_out:
        move.l  %d0,-(%sp)
        moveq   #0,%d0
        move.l  %d0,%macsr
        move.l  stems_emac_save+4,%d0
        move.l  %d0,%acc0
        move.l  stems_emac_save+8,%d0
        move.l  %d0,%acc1
        move.l  stems_emac_save+12,%d0
        move.l  %d0,%accext01
        move.l  stems_emac_save,%d0
        move.l  %d0,%macsr
        move.l  (%sp)+,%d0
        rts

| ---- the gain mirror: core 0's MAIN gains from the level pages -----------
| Every frame: the page channel 0 sends (LV_SENT), through core 0's
| arithmetic (docs/firmware/STEM_REC.md 18.2-18.3), so the current state
| (stems_gstate + stems_gsel) equals core 0's MAIN ramp state; each page
| reads one of the two states and writes the other. While a take is armed,
| recording or saving, and while the sequencer is stopped (so the frame
| before a take's first playing frame always has them, however late it was
| armed: the take starts as it did before the perf round), also each track
| slot's 16 gains into stems_gq, after a flag and
| their bound: the largest end of the three parts that write them, unsigned.
| A slot with no slope before its split and none after it is flat (its
| fader rests): the flag is set and only the first gain is written, with
| the bound equal to it (STEM_REC.md 20.10).
| While a take records or finishes, only the slots its track files read
| (stems_lsrc's T1-T8); the others advance their state in closed form, as IDLE's
| do (a take of T1 alone wrote seven slots no one read until 29 Oct 2026:
| about 520 instructions a frame under the port).
| Each part is linear, so the bound is at most LIM_FREE only when every gain
| is in 0..LIM_FREE (an end below 0 reads as large). stems_gqok counts
| those frames; IDLE while playing sets it to 0. An index above 3 is the
| increment before its wrap (18.1), not a page. In the audio interrupt;
| every register is preserved.
stems_mirror:
        move.l  %d0,-(%sp)
        move.l  LV_SENT,%d0
        cmpi.l  #LV_NPAGES-1,%d0
        bhi.s   .Lg_none                    | 4: the wrap's transient
        cmp.l   stems_lvlast,%d0
        bne.s   .Lg_new
.Lg_none:
        move.l  (%sp)+,%d0
        rts                                 | no new page this frame
.Lg_new:
        lea     -56(%sp),%sp
        movem.l %d1-%d7/%a0-%a6,(%sp)
        move.l  stems_lvlast,%d1
        move.l  %d0,stems_lvlast
        tst.l   %d1
        bmi.s   .Lg_seq                     | the first page
        addq.l  #1,%d1
        cmp.l   %d1,%d0
        beq.s   .Lg_seq
        tst.l   %d0
        beq.s   .Lg_seq                     | the ring wrapped to page 0
        addq.l  #1,stems_lvskip
.Lg_seq:
        lsl.l   #7,%d0
        movea.l %d0,%a0
        adda.l  #LV_PAGES,%a0               | a0: the page
        moveq   #0,%d0
        move.w  0x52(%a0),%d0               | the MAIN level, halfword 0x29
        cmp.l   stems_gw29,%d0
        beq.s   .Lg_m2
        move.l  %d0,stems_gw29
        EMAC_ON
        andi.l  #0xff,%d0
        moveq   #24,%d1
        lsl.l   %d1,%d0                     | m << 8: (W29 & 0xff) << 24
        cmpi.l  #0x80000000,%d0
        beq.s   .Lg_m2one                   | -1.0: its square overflows the EMAC's read-out
        mac.l   %d0,%d0,%acc0
        movclr.l %acc0,%d0
        asr.l   #8,%d0                      | M2 = floor(m*m / 2^23)
        bra.s   .Lg_m2ok
.Lg_m2one:
        move.l  #0x7fffff,%d0               | core 0's limited 1.0
.Lg_m2ok:
        move.l  %d0,stems_gm2
        clr.l   stems_gfix                  | new targets: no fixed point to skip to
        lea     stems_gcache,%a1            | every target is stale
        moveq   #-1,%d2
        moveq   #8,%d1
.Lg_inval:
        move.l  %d2,(%a1)
        addq.l  #8,%a1
        subq.l  #1,%d1
        bne.s   .Lg_inval
.Lg_m2:
        suba.l  %a4,%a4                     | a4: where the gains go, 0 = nowhere
        tst.l   stems_state
        bne.s   .Lg_q                       | armed, recording or saving: the gains
        moveq   #TRANSPORT_RUNNING,%d0
        cmp.l   TRANSPORT,%d0
        bne.s   .Lg_q                       | stopped: the gains (the frame before a take's first has them)
.Lg_idlep:                                  | IDLE while the sequencer plays: the state only, and
        tst.l   stems_gfix                  | none at all when the page is the one that left every
        beq.s   .Lg_noq                     | slot at its fixed point (stems_gfix)
        movem.l 2(%a0),%d0-%d7
        lea     stems_gpage,%a1
        cmp.l   (%a1)+,%d0
        bne.s   .Lg_noq
        cmp.l   (%a1)+,%d1
        bne.s   .Lg_noq
        cmp.l   (%a1)+,%d2
        bne.s   .Lg_noq
        cmp.l   (%a1)+,%d3
        bne.s   .Lg_noq
        cmp.l   (%a1)+,%d4
        bne.s   .Lg_noq
        cmp.l   (%a1)+,%d5
        bne.s   .Lg_noq
        cmp.l   (%a1)+,%d6
        bne.s   .Lg_noq
        cmp.l   (%a1)+,%d7
        bne.s   .Lg_noq
        movem.l 34(%a0),%d0-%d7
        cmp.l   (%a1)+,%d0
        bne.s   .Lg_noq
        cmp.l   (%a1)+,%d1
        bne.s   .Lg_noq
        cmp.l   (%a1)+,%d2
        bne.s   .Lg_noq
        cmp.l   (%a1)+,%d3
        bne.s   .Lg_noq
        cmp.l   (%a1)+,%d4
        bne.s   .Lg_noq
        cmp.l   (%a1)+,%d5
        bne.s   .Lg_noq
        cmp.l   (%a1)+,%d6
        bne.s   .Lg_noq
        cmp.l   (%a1)+,%d7
        bne.s   .Lg_noq
        bra.w   .Lg_idle                    | the same page: the state stays as it is
.Lg_q:                                      | (stopped, the frame before a take's first has them)
        move.l  stems_gqn,%d0
        moveq   #GQ_N-1,%d1
        and.l   %d1,%d0
        moveq   #10,%d1
        lsl.l   %d1,%d0                     | * GQ_FRAME
        movea.l %d0,%a4
        adda.l  #stems_gq,%a4
.Lg_noq:
        moveq   #1,%d0
        move.l  %d0,stems_gfixn
        move.l  stems_gsel,%d0              | a2: the state now, a1: the one this page makes
        lea     stems_gstate,%a2
        adda.l  %d0,%a2
        eori.l  #96,%d0
        lea     stems_gstate,%a1
        adda.l  %d0,%a1
        lea     stems_gcache,%a3
        lea     2(%a0),%a5                  | slot 0's w1
        move.l  #0x100,%d6                  | d6: the slots whose gains go to the queue, slot 0
        move.l  %a4,%d0                     | in bit 0; bit 8 ends the loop. No queue: none
        beq.s   .Lg_sel
        moveq   #ST_RECORDING,%d0
        cmp.l   stems_state,%d0
        bls.s   .Lg_take
        move.l  #0x1ff,%d6                  | stopped or armed: every slot, the take's first
        bra.s   .Lg_sel                     | stage reads them before the layout latches
.Lg_take:                                   | recording or finishing: the take's track slots
        moveq   #0,%d0
        move.b  stems_lsrc+3,%d0            | T1-T8 as stems_layout latched them
        or.l    %d0,%d6
.Lg_sel:
.Lg_slot:
        moveq   #0,%d1
        move.w  (%a5),%d1                   | w1: the track level
        moveq   #0,%d2
        move.w  2(%a5),%d2                  | w2: the MAIN table index
        moveq   #0,%d3
        move.w  4(%a5),%d3
        moveq   #15,%d7
        and.l   %d7,%d3                     | s: the split sample
        move.l  %d1,%d4
        swap    %d4
        or.l    %d2,%d4                     | the cache key: w1 << 16 | w2
        cmp.l   (%a3),%d4
        bne.s   .Lg_miss
        moveq   #-1,%d7
        cmp.l   %d7,%d4
        bne.w   .Lg_cached                  | a hit, unless the key is the stale mark itself
.Lg_miss:
        EMAC_ON
        move.l  %d4,(%a3)
        move.l  %d1,%d0
        swap    %d0                         | x << 8 = w1 << 16, signed
        cmpi.l  #0x80000000,%d0
        beq.s   .Lg_sqone                   | -1.0: its square overflows the EMAC's read-out
        mac.l   %d0,%d0,%acc0
        movclr.l %acc0,%d0
        asr.l   #8,%d0                      | w1sq = floor(x*x / 2^23)
        bra.s   .Lg_sqok
.Lg_sqone:
        move.l  #0x7fffff,%d0               | core 0's limited 1.0
.Lg_sqok:
        move.l  %d2,%d5
        swap    %d5
        moveq   #23,%d4
        asr.l   %d4,%d5                     | idx = sext24(w2 << 8) >> 15
        moveq   #0,%d4                      | T = 0 below the table (a w2 of 0x8000 or more)
        tst.l   %d5
        bmi.s   .Lg_t
        movea.l %d5,%a6
        adda.l  %d5,%a6
        adda.l  %d5,%a6                     | 3 * idx
        adda.l  #stems_gtab,%a6
        move.b  2(%a6),%d4
        lsl.l   #8,%d4
        move.b  1(%a6),%d4
        lsl.l   #8,%d4
        move.b  (%a6),%d4                   | T: 24 bits, little-endian as in the image
.Lg_t:
        move.l  stems_gm2,%d5
        lsl.l   #8,%d5
        lsl.l   #8,%d4
        mac.l   %d5,%d4,%acc0
        movclr.l %acc0,%d4
        asr.l   #8,%d4                      | tM = floor(M2 * T / 2^23)
        lsl.l   #8,%d0
        lsl.l   #8,%d4
        mac.l   %d0,%d4,%acc0
        movclr.l %acc0,%d0
        asr.l   #8,%d0                      | the target = floor(w1sq * tM / 2^23)
        move.l  %d0,4(%a3)
.Lg_cached:
        move.l  4(%a3),%d0                  | d0: the target
        movem.l (%a2),%d1/%d4-%d5           | d1: last split, d4: increment, d5: gain
        cmp.l   %d1,%d3
        bcc.s   .Lg_m                       | s >= last split: m = last split
        move.l  %d3,%d1                     | m = s
.Lg_m:
        lsr.l   #1,%d6
        bcs.s   .Lg_wr                      | this slot's gains go to the queue
        move.l  %a4,%d2
        beq.s   .Lg_fast                    | no queue
        lea     GQ_SLOT(%a4),%a4            | a slot the take doesn't read: the state only
        bra.s   .Lg_fast
.Lg_wr:                                     | flat: no slope before the split, none after it
        move.l  %d4,%d2
        beq.s   .Lg_fl0                     | no old increment
        tst.l   %d1
        bne.s   .Lg_rmp                     | m samples of a sloping old ramp
.Lg_fl0:
        move.l  %d0,%d2
        sub.l   %d5,%d2
        asr.l   #4,%d2                      | the new increment, from the gain as it is
        bne.s   .Lg_rmp
        moveq   #1,%d7                      | a flat slot: every gain is d5, and so is the bound
        move.l  %d7,(%a4)+                  | GQ_FLAT
        move.l  %d5,(%a4)+                  | GQ_BOUND
        move.l  %d5,(%a4)                   | GQ_GAINS: the first, the only one written
        lea     GQ_SLOT-GQ_GAINS(%a4),%a4   | the next slot
        moveq   #0,%d4                      | the increment: none
        bra.s   .Lg_store
.Lg_rmp:
        clr.l   (%a4)+                      | GQ_FLAT: a ramp
        addq.l  #4,%a4                      | GQ_BOUND, below
        move.l  %d5,%d7                     | d7: the largest end so far, unsigned. Each part is
                                            | linear, so its ends bound it: the old ramp and the
                                            | hold lie between d5 now and d5 after them, the new
                                            | ramp between that and d5 after it
        move.l  %d1,%d2                     | the old ramp: m samples
        beq.s   .Lg_h0
.Lg_old:
        move.l  %d5,(%a4)+
        add.l   %d4,%d5
        subq.l  #1,%d2
        bne.s   .Lg_old
.Lg_h0:
        move.l  %d3,%d2
        sub.l   %d1,%d2                     | the hold: s - m samples
        beq.s   .Lg_new2
.Lg_hold:
        move.l  %d5,(%a4)+
        subq.l  #1,%d2
        bne.s   .Lg_hold
.Lg_new2:
        cmp.l   %d5,%d7
        bcc.s   .Lg_mx1
        move.l  %d5,%d7
.Lg_mx1:
        move.l  %d0,%d4
        sub.l   %d5,%d4
        asr.l   #4,%d4                      | the new increment
        moveq   #16,%d2
        sub.l   %d3,%d2                     | the new ramp: 16 - s samples, 1..16
.Lg_ramp:
        move.l  %d5,(%a4)+
        add.l   %d4,%d5
        subq.l  #1,%d2
        bne.s   .Lg_ramp
        cmp.l   %d5,%d7
        bcc.s   .Lg_mx2
        move.l  %d5,%d7
.Lg_mx2:
        move.l  %d7,GQ_BOUND-GQ_GAINS-64(%a4) | the slot's bound
        lea     GQ_SLOT-GQ_GAINS-64(%a4),%a4 | the next slot
        bra.s   .Lg_store
.Lg_fast:                                   | the state only: the same sums, multiplied
        move.l  %d4,%d2
        muls.l  %d1,%d2
        add.l   %d2,%d5                     | gain += m * increment
        move.l  %d0,%d4
        sub.l   %d5,%d4
        asr.l   #4,%d4
        moveq   #16,%d2
        sub.l   %d3,%d2
        muls.l  %d4,%d2
        add.l   %d2,%d5                     | gain += (16 - s) * the new increment
.Lg_store:
        tst.l   %d4
        beq.s   .Lg_inc0
        clr.l   stems_gfixn                 | a slope: the next page moves this slot
.Lg_inc0:
        movem.l %d3-%d5,(%a1)               | split, increment, gain
        lea     12(%a1),%a1
        lea     12(%a2),%a2
        addq.l  #8,%a3
        addq.l  #8,%a5
        cmpi.l  #1,%d6
        bne.w   .Lg_slot                    | until the end bit reaches bit 0: eight slots
        move.l  stems_gsel,%d0
        eori.l  #96,%d0
        move.l  %d0,stems_gsel              | the state this page made is the current one
        move.l  stems_gfixn,%d0
        move.l  %d0,stems_gfix
        beq.s   .Lg_nofix                   | every new increment 0: the same page again
        movem.l 2(%a0),%d0-%d7              | changes nothing, so keep this one to compare
        lea     stems_gpage,%a1
        movem.l %d0-%d7,(%a1)
        movem.l 34(%a0),%d0-%d7
        movem.l %d0-%d7,32(%a1)
.Lg_nofix:
        move.l  %a4,%d0
        beq.s   .Lg_idle
        addq.l  #1,stems_gqn
        addq.l  #1,stems_gqok
        bra.s   .Lg_done
.Lg_idle:
        clr.l   stems_gqok
.Lg_done:
        tst.l   stems_gemac
        beq.s   .Lg_noemac                  | no multiply this page: the EMAC was never touched
        clr.l   stems_gemac
        bsr.w   stems_emac_out
.Lg_noemac:
        movem.l (%sp),%d1-%d7/%a0-%a6
        lea     56(%sp),%sp
        move.l  (%sp)+,%d0
        rts

| ---- d4 = T1's block in the read-back half PING names (Task 3 of piece 1) --
stems_half:
        move.l  PING,%d4
        eori.l  #PING_XOR,%d4
        andi.l  #1,%d4
        moveq   #10,%d0
        lsl.l   %d0,%d4
        addi.l  #READBACK,%d4
        rts

| ---- a track's inputs: d4 = stems_half's, d5 = k * 0x80, d7 = the gains'
| frame in stems_gq. a2 = the 16 samples core 0 mixes for track k (the half
| PING doesn't name, TRACK_HALF), a0 = their end, a3 = the slot's 16 gains,
| d0 = their bound (stems_mirror writes it): at most LIM_FREE only when
| every gain is in 0..LIM_FREE; d1 = the slot's flag, non-zero when it is
| flat (every gain the first).
        .macro  TRACK_IN
        move.l  %d4,%d0
        .if     TRACK_HALF
        eori.l  #0x400,%d0
        .endif
        add.l   %d5,%d0
        movea.l %d0,%a2
        lea     0x80(%a2),%a0
        movea.l %d7,%a3
        adda.l  %d5,%a3
        move.l  (%a3)+,%d1                  | GQ_FLAT
        move.l  (%a3)+,%d0                  | GQ_BOUND; a3 at GQ_GAINS
        .endm

| A flat slot's gain, g << 8, into a3, where the loops' multiplies take it
| (mac.l takes an address register, as tapeecho's and waveload's do). The
| other 15 gains aren't read: the mirror didn't write them.
        .macro  FLAT_IN
        move.l  (%a3),%d0
        lsl.l   #8,%d0
        movea.l %d0,%a3
        .endm

| One sample, L and R from (a2)+, after the fader: d1, d2 =
| floor(g*x / 2^15) on the EMAC (MACSR_FRAC, set by the caller), from the
| top 24 bits only (18.5). \g holds g << 8: %d0, loaded from the slot's
| next gain, or %a3 for a flat slot.
        .macro  T_MUL g
        .ifc    \g,%d0
        move.l  (%a3)+,%d0
        lsl.l   #8,%d0                      | g << 8
        .endif
        move.l  (%a2)+,%d1                  | L, left-justified 24 bits
        move.l  (%a2)+,%d2                  | R
        clr.b   %d1                         | the DSP takes the top 24 bits; the half core 0
        clr.b   %d2                         | mixes has 0xff here on positive samples (18.5)
        mac.l   \g,%d1,%acc0
        mac.l   \g,%d2,%acc1
        movclr.l %acc0,%d1
        movclr.l %acc1,%d2
        .endm

| 16-bit: floor(g*x / 2^29), the top 16 bits (d3 = 14), \lim 1 to limit
| it to 16 bits as core 0 limits MAIN to 24 (STEM_REC.md 18.2).
        .macro  T16 g, lim
        T_MUL   \g
        asr.l   %d3,%d1
        asr.l   %d3,%d2
        .if     \lim
        LIM16   %d1
        LIM16   %d2
        .endif
        .endm

| 24-bit: the whole 24-bit share, floor(g*x / 2^21), \lim as T16's.
        .macro  T24 g, lim
        T_MUL   \g
        asr.l   #6,%d1
        asr.l   #6,%d2
        .if     \lim
        LIM24   %d1
        LIM24   %d2
        .endif
        .endm

| One track loop and its return: two samples a pass into the ring at (a1)+
| until a2 reaches a0. \fam 16 or 24; \g and \lim as T16 and T24 take
| them. With every gain in 0..LIM_FREE the limit can't act, so that loop
| has none.
        .macro  TRACK_LOOP fam, g, lim
.Ltl\@:
        .if     \fam == 16
        T16     \g, \lim
        LE16PAIR                            | L, R in file order
        T16     \g, \lim                    | the next sample, the same
        LE16PAIR
        .else
        T24     \g, \lim
        PACK12A
        T24     \g, \lim
        PACK12B
        .endif
        cmpa.l  %a0,%a2
        bcs.w   .Ltl\@
        rts
        .endm

| ---- one track's frame after the fader, 16-bit (d4, d5, d7 as
| TRACK_IN takes them; a1 = its place in the ring). Each sample's top 16
| bits of g*x, limited when a gain can push it past them. Four loops: the
| slot's 16 gains or a flat slot's one, each with and without the limit.
| Uses d0-d3, a0, a2, a3.
        .global stems_track16
stems_track16:
        TRACK_IN
        moveq   #14,%d3                     | floor(g*x / 2^15) to floor(g*x / 2^29)
        cmpi.l  #LIM_FREE,%d0
        bhi.w   .Lp_lim                     | a gain above a quarter, or below 0
        tst.l   %d1
        bne.w   .Lp_ff
        TRACK_LOOP 16, %d0, 0
.Lp_ff:
        FLAT_IN
        TRACK_LOOP 16, %a3, 0
.Lp_lim:
        tst.l   %d1
        bne.w   .Lp_fl
        TRACK_LOOP 16, %d0, 1
.Lp_fl:
        FLAT_IN
        TRACK_LOOP 16, %a3, 1

| ---- MAIN, CUE or an input, 16-bit: d5 = the kind (8-15), a1 = its place.
| MAIN and CUE from channel 6's buffer (STEM_REC.md 18.6); the inputs from
| the page of channel 7's ring that IN_IDX names this frame, complete at
| hook time (18.7). 16 samples of left-justified 24-bit longs, L then R (A
| then B, C then D). Uses d0-d3, a0, a2.
| ---- a2 = the first long of bus kind d5 this frame. Uses d0, d1, a0. -----
stems_bus_src:
        move.l  %d5,%d0
        subq.l  #K_MAIN,%d0
        lsl.l   #2,%d0
        lea     bus_src,%a0
        movea.l (%a0,%d0.l),%a2             | MAIN, CUE: the long; an input: its offset in the page
        cmpi.l  #K_AB,%d5
        bcs.s   .Lbs_out
        move.l  IN_IDX,%d0                  | this frame's page
        moveq   #7,%d1
        and.l   %d1,%d0
        lsl.l   #8,%d0
        adda.l  %d0,%a2
        adda.l  #IN_RING,%a2
.Lbs_out:
        rts

        .global stems_bus16
stems_bus16:
        bsr.w   stems_bus_src
        moveq   #16,%d3
        cmpi.l  #K_A,%d5
        bcc.s   .Lb_mono
.Lb_st:
        move.l  (%a2)+,%d1                  | L
        move.l  (%a2)+,%d2                  | R
        swap    %d1                         | L's top 16 in the low half
        move.w  %d1,%d2                     | R's top 16 : L's top 16
        BYTEREV 2                           | in file order
        move.l  %d2,(%a1)+
        subq.l  #1,%d3
        bne.s   .Lb_st
        rts
.Lb_mono:
        move.l  (%a2),%d1
        BYTEREV 1                           | the channel's top 16, in file order, low half
        move.w  %d1,(%a1)+
        addq.l  #8,%a2
        subq.l  #1,%d3
        bne.s   .Lb_mono
        rts

| ---- one track's frame after the fader, 24-bit: as stems_track16, but
| the whole 24-bit share, limited as MAIN is.
        .global stems_track24
stems_track24:
        TRACK_IN
        cmpi.l  #LIM_FREE,%d0
        bhi.w   .Lq_lim                     | a gain above a quarter, or below 0
        tst.l   %d1
        bne.w   .Lq_ff
        TRACK_LOOP 24, %d0, 0
.Lq_ff:
        FLAT_IN
        TRACK_LOOP 24, %a3, 0
.Lq_lim:
        tst.l   %d1
        bne.w   .Lq_fl
        TRACK_LOOP 24, %d0, 1
.Lq_fl:
        FLAT_IN
        TRACK_LOOP 24, %a3, 1

| ---- MAIN, CUE or an input, 24-bit (d5 = the kind, a1 = its place) -----
| Uses d0-d3, a0, a2.
        .global stems_bus24
stems_bus24:
        bsr.w   stems_bus_src
        lea     128(%a2),%a0                | the 16 samples' end, either kind
        cmpi.l  #K_A,%d5
        bcc.s   .Lu_mono
.Lu_st:                                     | two stereo samples to twelve bytes
        move.l  (%a2)+,%d1
        move.l  (%a2)+,%d2
        asr.l   #8,%d1                      | 24 bits, right-justified
        asr.l   #8,%d2
        PACK12A
        move.l  (%a2)+,%d1
        move.l  (%a2)+,%d2
        asr.l   #8,%d1
        asr.l   #8,%d2
        PACK12B
        cmpa.l  %a0,%a2
        bcs.s   .Lu_st
        rts
.Lu_mono:                                   | four samples to twelve bytes
        move.l  (%a2),%d1
        move.l  8(%a2),%d2
        asr.l   #8,%d1
        asr.l   #8,%d2
        PACK12A
        move.l  16(%a2),%d1
        move.l  24(%a2),%d2
        asr.l   #8,%d1
        asr.l   #8,%d2
        PACK12B
        lea     32(%a2),%a2
        cmpa.l  %a0,%a2
        bcs.s   .Lu_mono
        rts

| \d = the frame of stems_gq the stage reads: the gains of the page
| GAIN_LAG before the newest (design 1.1). Uses \t.
        .macro  GQ_READ d, t
        move.l  stems_gqn,\d
        subq.l  #1+GAIN_LAG,\d
        moveq   #GQ_N-1,\t
        and.l   \t,\d
        moveq   #10,\t
        lsl.l   \t,\d                       | * GQ_FRAME
        addi.l  #stems_gq,\d
        .endm

| ---- stage: the tracks of the next frame, each into its ring ---------------
| From the half PING doesn't name now and the gains of the page GAIN_LAG
| before the newest (design 1.1); each track file's routine and argument
| from the table the layout latched. Sets the EMAC around the work. Uses
| d0-d7, a0-a5.
stems_stage:
        bsr.w   stems_emac_in
        bsr.w   stems_half                  | d4
        GQ_READ %d7, %d0                    | d7: the gains' frame
        lea     stems_ffn,%a4
        move.l  stems_ntrk,%d6
        beq.s   .Lc_done
.Lc_file:
        bsr.w   stems_zframe
        subq.l  #1,%d6
        bne.s   .Lc_file
.Lc_done:
        bsr.w   stems_emac_out
        rts

| ---- the gain probe, STATS.TXT's gains part: one long of each 16-byte
| line of the gains stems_stage reads next (its d7 frame), for every track
| file. Its time is what those lines cost to bring into the data cache: a
| hit is ~2.9 ns, a line fill ~80 ns (docs/firmware/CHIP.md), so about
| 0.1 us at eight tracks when the mirror's lines are still cached and about
| 3 us when none is (STEM_REC.md 20.9). The stage then finds them cached.
| A slot's 72 bytes are five lines (stems_gq is 16-aligned); a flat slot's
| flag, bound and gain are the first, the only one the stage reads
| (20.10). Uses d0-d2, a0, a1.
stems_gprobe:
        move.l  stems_ntrk,%d1
        beq.s   .Lgp_out
        GQ_READ %d0, %d2                    | the gains' frame, as stems_stage takes it
        lea     stems_farg,%a0              | each track file's k * 0x80
.Lgp_file:
        movea.l (%a0)+,%a1                  | its slot, from the frame
        adda.l  %d0,%a1
        tst.l   (GQ_FLAT,%a1)
        bne.s   .Lgp_next                   | flat: one line
        tst.l   (16,%a1)
        tst.l   (32,%a1)
        tst.l   (48,%a1)
        tst.l   (64,%a1)
.Lgp_next:
        subq.l  #1,%d1
        bne.s   .Lgp_file
.Lgp_out:
        rts

| ---- the buses of this frame, each into its ring: MAIN, CUE and the inputs
| of this frame, in the table's order. Uses d0-d6, a0-a4.
stems_bus_frame:
        move.l  stems_ntrk,%d0
        move.l  stems_nf,%d6
        sub.l   %d0,%d6
        beq.s   .Lb_done
        lsl.l   #2,%d0
        lea     stems_ffn,%a4
        adda.l  %d0,%a4
.Lb_file:
        bsr.w   stems_zframe
        subq.l  #1,%d6
        bne.s   .Lb_file
.Lb_done:
        rts

| ---- one file's frame into its ring (a4 = its stems_ffn entry, advanced) --
| Its routine writes the frame at the hook's place in the file's ring,
| through the uncached alias. A frame that crosses the ring's end runs into
| the margin, and its tail moves to the ring's start, so the ring holds the
| file's bytes in order before the frame is published. Uses d0-d3, d5,
| a0-a3, as the routines do; keeps d4, d6 and d7.
stems_zframe:
        movea.l (%a4),%a0                   | the routine
        move.l  (ZC_ARG,%a4),%d5            | its argument
        movea.l (ZC_BASE,%a4),%a1
        adda.l  (ZC_WPOS,%a4),%a1           | the file's next byte
        jsr     (%a0)
        move.l  %a1,%d0
        sub.l   (ZC_BASE,%a4),%d0           | the place past the frame
        move.l  (ZC_SIZE,%a4),%d1
        cmp.l   %d1,%d0
        bcs.s   .Lzf_in                     | inside the ring
        sub.l   %d1,%d0                     | the tail's bytes, 4 to 92, or 0 at the end exactly
        beq.s   .Lzf_in
        movea.l (ZC_BASE,%a4),%a0           | the ring's start
        lea     (%a0,%d1.l),%a2             | the margin
        move.l  %d0,%d1
.Lzf_tail:
        move.l  (%a2)+,(%a0)+
        subq.l  #4,%d1
        bne.s   .Lzf_tail
.Lzf_in:
        move.l  %d0,(ZC_WPOS,%a4)
        addq.l  #4,%a4
        rts

| ---- test seam: one frame of what the hook sees (STEM_REC.md 18.5) -----
| TRACE_B bytes a frame: PING, the written and sent page indexes, T1's
| first read-back long in the half PING names and in the other half,
| MAIN's first L and R, MAIN's last L; the input ring's index, and in
| its page A's, B's, C's and D's first longs and A's last; in the page
| before it A's first; T1's last long in the other half.
stems_trace_frame:
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        move.l  stems_trace,%d0
        subq.l  #1,%d0
        cmpi.l  #TRACE_N,%d0
        bcc.w   .Lr_out
        lsl.l   #6,%d0              | * TRACE_B
        movea.l %d0,%a1
        adda.l  #stems_trace_buf,%a1
        move.l  PING,%d1
        move.l  %d1,(%a1)+
        move.l  0x80004800,(%a1)+
        move.l  0x80004804,(%a1)+
        eori.l  #PING_XOR,%d1
        andi.l  #1,%d1
        moveq   #10,%d0
        lsl.l   %d0,%d1
        movea.l %d1,%a0
        adda.l  #READBACK,%a0
        move.l  (%a0),(%a1)+
        move.l  %a0,%d1
        eori.l  #0x400,%d1
        movea.l %d1,%a0
        move.l  (%a0),(%a1)+
        move.l  0x80005e60,(%a1)+
        move.l  0x80005e64,(%a1)+
        move.l  0x80005ed8,(%a1)+
        move.l  IN_IDX,%d1
        move.l  %d1,(%a1)+
        moveq   #7,%d0
        and.l   %d0,%d1
        lsl.l   #8,%d1
        movea.l %d1,%a0
        adda.l  #IN_RING,%a0
        move.l  0x80(%a0),(%a1)+
        move.l  0x84(%a0),(%a1)+
        move.l  (%a0),(%a1)+
        move.l  4(%a0),(%a1)+
        move.l  0xf8(%a0),(%a1)+
        move.l  IN_IDX,%d1
        subq.l  #1,%d1
        and.l   %d0,%d1
        lsl.l   #8,%d1
        movea.l %d1,%a0
        adda.l  #IN_RING,%a0
        move.l  0x80(%a0),(%a1)+
        move.l  PING,%d1
        eori.l  #PING_XOR^1,%d1
        andi.l  #1,%d1
        moveq   #10,%d0
        lsl.l   %d0,%d1
        movea.l %d1,%a0
        adda.l  #READBACK,%a0
        move.l  0x78(%a0),(%a1)+
        addq.l  #1,stems_trace
.Lr_out:
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        rts

| ---- the hook's code ends here --------------------------------------------
| From stems_frame_hook to this label sits every routine the hook calls, and
| nothing else: verify_stems counts every instruction in that block as the
| hook's (its cost gate), so a routine the hook calls belongs above.
        .global stems_hook_end
stems_hook_end:

| ---- the stock PIO write's first sector (docs/firmware/STEM_REC.md 11.7) --
| Reached by `jmp` from 0x40014cfe, in the task that issued a WRITE SECTORS,
| once the card has asked for data. Stock streams the first sector, then
| advances the interrupt handler's data pointer and sector count, with
| interrupts enabled: a card interrupt taken between the two runs the
| handler on the stale pair, which either sends a sector twice or leaves
| the handler waiting, masked, for a sector the card never asks for. This
| does the same work in the safe order. The card cannot interrupt for this
| command until the whole sector is in, so the handler always finds the
| pair already advanced. Registers as stock: d0, d1 and a0.
        .global stems_ata_first
stems_ata_first:
        movea.l ATA_PTR,%a0         | this sector (the displaced instruction)
        move.l  %a0,%d1
        addi.l  #512,%d1
        move.l  %d1,ATA_PTR         | the handler's next sector
        move.b  ATA_LEFT,%d0
        subq.l  #1,%d0
        move.b  %d0,ATA_LEFT        | the sectors the handler still sends
.Lw_word:
        move.w  (%a0)+,%d0
        move.w  %d0,ATA_DATA
        cmp.l   %a0,%d1
        bne.s   .Lw_word
        jmp     ATA_RET             | stock: return the count

| ---- creating the task (from the action, in the UI task) ---------------
| The sequence is stock's own (docs/firmware/STEM_REC.md section 3).
stems_task_create:
        lea     stems_stack,%a0     | fill the stack so its peak can be read
        move.l  #STACK_SIZE/4,%d0
        move.l  #STACK_FILL,%d1
.Lc_fill:
        move.l  %d1,(%a0)+
        subq.l  #1,%d0
        bne.s   .Lc_fill
        move.l  #STACK_SIZE,-(%sp)
        pea     stems_stack
        pea     TASK_PRIO
        pea     stems_task
        pea     stems_tcb
        jsr     K_CREATE
        lea     20(%sp),%sp
        moveq   #1,%d1
        cmp.l   %d1,%d0
        bne.s   .Lc_fail
        pea     stems_tcb
        jsr     K_START
        addq.l  #4,%sp
        moveq   #1,%d0
        rts
.Lc_fail:
        moveq   #ERR_TASK,%d0
        move.l  %d0,stems_status
        moveq   #0,%d0
        rts

| ---- d1 = file j in; a0 = its sector-0 copy out (the header's fix) ------
| Uncached: the card may read it by DMA (STEM_REC.md 11.8). Clobbers d0.
stems_sec0:
        move.l  %d1,%d0
        lsl.l   #8,%d0
        add.l   %d0,%d0             | j * 512
        movea.l %d0,%a0
        adda.l  #stems_buf+UNCACHED,%a0
        rts

| ---- the task ------------------------------------------------------------
| Wakes every TASK_SLEEP_US. Owns the files. While RECORDING it makes the
| files at the first wake, then writes whole chunks as they fill. At
| FINISHING it writes the rest, fixes each header, and goes IDLE.
| K_DELAY(us, wait): C order, so wait is pushed first (STEM_REC.md 4.4).
stems_task:
.Lt_loop:
        move.l  DTCN3,-(%sp)        | the sleep's start, for the readout
        pea     K_DELAY_TRY
        pea     TASK_SLEEP_US
        jsr     K_DELAY             | d0 = -1 when the timer was busy: just loop
        addq.l  #8,%sp
        move.l  DTCN3,%d1
        sub.l   (%sp)+,%d1          | how long the sleep took
        moveq   #ST_RECORDING,%d0
        cmp.l   stems_state,%d0
        bne.s   .Lt_slept           | only a recording's sleeps count
        cmp.l   stems_st_smax,%d1
        bls.s   .Lt_slept
        move.l  %d1,stems_st_smax
.Lt_slept:
        bsr.w   stems_ui            | the menu's labels, every pass
        tst.l   stems_probe
        beq.s   .Lt_noprobe
        bsr.w   stems_probe_run
        clr.l   stems_probe
        bra.s   .Lt_loop
.Lt_noprobe:
        move.l  stems_state,%d0
        moveq   #ST_RECORDING,%d1
        cmp.l   %d1,%d0
        beq.s   .Lt_rec
        moveq   #ST_FINISHING,%d1
        cmp.l   %d1,%d0
        bne.s   .Lt_loop            | IDLE or ARMED
        tst.l   stems_nopen
        bne.s   .Lt_fin
        move.l  stems_wr,%d0
        cmp.l   stems_rd,%d0
        beq.s   .Lt_idle            | stopped before a frame: no files
        bsr.w   stems_start
        tst.l   %d0
        bmi.s   .Lt_drop
.Lt_fin:
        bsr.w   stems_finish
.Lt_idle:
        moveq   #1,%d0
        move.l  %d0,stems_took      | the take ended: IDLE shows its result
        clr.l   stems_state
        bra.w   .Lt_loop
.Lt_rec:
        tst.l   stems_hold
        bne.w   .Lt_loop            | test seam: hold the writer
        tst.l   stems_nopen
        bne.s   .Lt_drain
        bsr.w   stems_start
        tst.l   %d0
        bmi.s   .Lt_drop
.Lt_drain:
        move.l  #CHUNK_FRAMES,%d1
        bsr.w   stems_drain         | whole chunks only while recording
        tst.l   %d0
        bpl.w   .Lt_loop
        moveq   #ST_FINISHING,%d0   | a write failed: stop, keep what reached the card
        move.l  %d0,stems_state
        bra.w   .Lt_loop
.Lt_drop:                           | no files could be made: drop the take
        moveq   #1,%d0
        move.l  %d0,stems_took      | the take ended: IDLE shows its error
        clr.l   stems_state         | the next arm resets wr and rd; writing rd here
        bra.w   .Lt_loop            | could land after a new arm and corrupt that take

| ---- the labels, from the task (every pass) -----------------------------
| Row 1, the status and PEAK from the state. A line is rewritten only when
| what it shows changes: the state, whether a take has ended, the error,
| the take's whole seconds and the PEAK percent, packed into ui_key. A
| number is formatted into the buffer its row isn't showing, and the row's
| label pointer then switches. NO CARD and TASK FAILED change nothing in
| the key, so they stay until the next change. The screen shows a change
| at the UI task's next message (stems_ui_tick; until 27 Oct 2026 at the
| next key, STEM_REC.md 16.1).
stems_ui:
        lea     -28(%sp),%sp
        movem.l %d2-%d6/%a2-%a3,(%sp)
        move.l  stems_state,%d2             | d2: the state
        move.l  stems_frames,%d3
        lsl.l   #4,%d3                      | 16 samples a frame
        move.l  #44100,%d0
        divu.l  %d0,%d3                     | d3: whole seconds
        moveq   #0,%d4                      | d4: PEAK percent, 0 before any take
        move.l  stems_rframes,%d0
        beq.s   .Lu_pct
        move.l  stems_peak,%d4
        moveq   #100,%d1
        mulu.l  %d1,%d4
        divu.l  %d0,%d4
.Lu_pct:
        move.l  %d3,%d5                     | d5: secs<<16 | pct<<8 | status<<3 | took<<2 | state
        moveq   #16,%d0
        lsl.l   %d0,%d5
        move.l  %d4,%d0
        lsl.l   #8,%d0
        or.l    %d0,%d5
        move.l  stems_status,%d0
        lsl.l   #3,%d0
        or.l    %d0,%d5
        move.l  stems_took,%d0
        lsl.l   #2,%d0
        or.l    %d0,%d5
        or.l    %d2,%d5
        cmp.l   ui_key,%d5
        beq.w   .Lu_out
        move.l  %d5,ui_key
        lea     lbl_stemrec,%a3             | a3: STEM REC's label, or a failure's name
        moveq   #ST_RECORDING,%d0           | d0: its value
        cmp.l   %d0,%d2
        beq.s   .Lu_rec
        tst.l   %d2
        bne.s   .Lu_fixed                   | ARMED, SAVING
        tst.l   stems_took
        beq.s   .Lu_fixed                   | IDLE, no take since the arm: READY
        move.l  stems_status,%d0
        beq.s   .Lu_done
        lea     err_names,%a0               | IDLE after a take that failed: its name, no value
        movea.l (%a0,%d0.l*4),%a3
        lea     lbl_empty,%a0
        move.l  %a0,%d0
        bra.s   .Lu_stat
.Lu_done:
        lea     lbl_done,%a0
        move.l  %a0,%d0
        bra.s   .Lu_stat
.Lu_fixed:
        lea     st_by_state,%a0
        move.l  (%a0,%d2.l*4),%d0
        bra.s   .Lu_stat
.Lu_rec:
        lea     stat_buf0,%a2               | the buffer the row isn't showing
        cmpa.l  stems_rows+ROW_VALUE,%a2
        bne.s   .Lu_sbuf
        lea     stat_buf1,%a2
.Lu_sbuf:
        move.l  %d3,%d6
        moveq   #60,%d1
        divu.l  %d1,%d6                     | minutes
        move.l  %d6,%d0
        mulu.l  %d1,%d0
        move.l  %d3,%d1
        sub.l   %d0,%d1                     | seconds
        move.l  %d1,-(%sp)
        move.l  %d6,-(%sp)
        pea     fmt_rec
        move.l  %a2,-(%sp)
        jsr     SPRINTF
        lea     16(%sp),%sp
        move.l  %a2,%d0
.Lu_stat:
        move.l  %a3,stems_rows
        move.l  %d0,stems_rows+ROW_VALUE
        lea     peak_buf0,%a2               | PEAK, formatted with every change
        cmpa.l  stems_rows+ROW_PEAK*ROW_LEN+ROW_VALUE,%a2
        bne.s   .Lu_pbuf
        lea     peak_buf1,%a2
.Lu_pbuf:
        pea     pct_sign
        move.l  %d4,-(%sp)
        pea     fmt_peak
        move.l  %a2,-(%sp)
        jsr     SPRINTF
        lea     16(%sp),%sp
        move.l  %a2,stems_rows+ROW_PEAK*ROW_LEN+ROW_VALUE
        addq.l  #1,stems_lgen               | after the labels: the UI task redraws (stems_ui_tick)
.Lu_out:
        movem.l (%sp),%d2-%d6/%a2-%a3
        lea     28(%sp),%sp
        rts

| ---- the name: YYMMDD-HHMM, from the clock -----------------------------
        .macro  CLOCK field
        pea     \field
        jsr     CLK_READ
        addq.l  #4,%sp
        move.l  %d0,-(%sp)
        jsr     BCD2BIN
        addq.l  #4,%sp
        .endm
stems_make_name:
        lea     -20(%sp),%sp
        movem.l %d2-%d6,(%sp)
        CLOCK   2
        move.l  %d0,%d2             | minute
        CLOCK   3
        move.l  %d0,%d3             | hour
        CLOCK   5
        move.l  %d0,%d4             | day
        CLOCK   6
        move.l  %d0,%d5             | month
        CLOCK   7
        move.l  %d0,%d6             | year, two digits
        move.l  %d2,-(%sp)
        move.l  %d3,-(%sp)
        move.l  %d4,-(%sp)
        move.l  %d5,-(%sp)
        move.l  %d6,-(%sp)
        pea     NAME_FMT
        pea     stems_name
        jsr     SPRINTF
        lea     28(%sp),%sp
        movem.l (%sp),%d2-%d6
        lea     20(%sp),%sp
        rts

| ---- mkdir path in stems_fpath if absent; fail if a file is there ------
| d0 = 0 ok, -1 failed. Clobbers a0.
stems_mkdir_missing:
        movea.l FS_EXISTS_PTR,%a0
        pea     stems_fpath
        jsr     (%a0)
        addq.l  #4,%sp
        moveq   #2,%d1
        cmp.l   %d1,%d0
        beq.s   .Lmm_ok             | folder already there
        tst.l   %d0
        bne.s   .Lmm_fail           | a file (or other) is in the way
        movea.l FS_MKDIR_PTR,%a0
        pea     stems_fpath
        jsr     (%a0)
        addq.l  #4,%sp
        tst.l   %d0
        bmi.s   .Lmm_fail
.Lmm_ok:
        moveq   #0,%d0
        rts
.Lmm_fail:
        moveq   #-1,%d0
        rts

| ---- ensure <set>/AUDIO/!STEMS, the folder every take's folder goes in -
| Uses stems_fpath as scratch (files are not open yet). d0 = 0, or -1.
stems_ensure_parents:
        lea     SET_PATH,%a0
        tst.b   (%a0)
        beq.s   .Lep_fail
        lea     stems_fpath,%a1
        move.l  #PATH_MAX-48,%d1
.Lep_set:
        move.b  (%a0)+,%d0
        beq.s   .Lep_set_end
        move.b  %d0,(%a1)+
        subq.l  #1,%d1
        bne.s   .Lep_set
        bra.s   .Lep_fail
.Lep_set_end:
        clr.b   (%a1)
        pea     fmt_pool
        move.l  %a1,-(%sp)
        jsr     SPRINTF             | append /AUDIO/!STEMS
        addq.l  #8,%sp
        bsr.w   stems_mkdir_missing
        rts
.Lep_fail:
        moveq   #-1,%d0
        rts

| ---- the take's prefix: <set>/AUDIO/!STEMS/<name>/<name> ----------------
| A folder for each take, its files named after it too (Yves, 27 Oct
| 2026). Until then every take's files sat in !STEMS itself, and a take's
| start slowed as that folder filled: on his MKII, eleven files at 24 bits,
| each take's ring peaked higher (36%, 37%, 60%, 89%), and with 88 files
| there the next take filled it before its first write (RING FULL). In a
| folder of its own each take creates its files among none.
| set = SET_PATH. d0 = 0, or -1 (empty, or too long).
stems_make_prefix:
        lea     SET_PATH,%a0
        lea     stems_path,%a1
        move.l  #PATH_MAX-72,%d1    | room for /AUDIO/!STEMS/<name>-MAIN.wav
.Lp_copy:
        move.b  (%a0)+,%d0
        beq.s   .Lp_end
        move.b  %d0,(%a1)+
        subq.l  #1,%d1
        bne.s   .Lp_copy
        bra.s   .Lp_fail            | the set path is too long
.Lp_end:
        clr.b   (%a1)
        move.l  %a1,%d0
        sub.l   #stems_path,%d0
        beq.s   .Lp_fail            | an empty set path: no set mounted
        pea     stems_name
        pea     stems_name
        pea     fmt_take
        move.l  %a1,-(%sp)
        jsr     SPRINTF
        lea     16(%sp),%sp
        moveq   #0,%d0
        rts
.Lp_fail:
        moveq   #-1,%d0
        rts

| ---- a file path: stems_path + the name of file d3 ----------------------
stems_make_file:
        lea     stems_path,%a0
        lea     stems_fpath,%a1
.Lm_copy:
        move.b  (%a0)+,(%a1)+
        bne.s   .Lm_copy
        subq.l  #1,%a1
        move.l  %d3,%d0
        lsl.l   #2,%d0
        lea     stems_ftab,%a0
        move.l  (%a0,%d0.l),%d0
        moveq   #24,%d1
        lsr.l   %d1,%d0                     | the kind
        cmpi.l  #K_MAIN,%d0
        bcc.s   .Lm_named
        addq.l  #1,%d0                      | T<k+1>
        move.l  %d0,-(%sp)
        pea     fmt_file
        move.l  %a1,-(%sp)
        jsr     SPRINTF
        lea     12(%sp),%sp
        rts
.Lm_named:
        subq.l  #K_MAIN,%d0
        lsl.l   #2,%d0
        lea     bus_names,%a0
        movea.l (%a0,%d0.l),%a0
.Lm_name:
        move.b  (%a0)+,(%a1)+
        bne.s   .Lm_name
        rts

| ---- the take's log path into stems_fpath: /BRAIN/STEMS/<name>.TXT ----
| At the card's root, where BRAIN keeps its files (note 5 of 26 Oct
| 2026), so one log folder serves every set. Clobbers d0-d1/a0-a1.
stems_log_path:
        pea     stems_name
        pea     fmt_log
        pea     stems_fpath
        jsr     SPRINTF
        lea     12(%sp),%sp
        rts

| ---- make /BRAIN and /BRAIN/STEMS if absent: the log's folders --------
| BRAIN makes /BRAIN at its first write; a card BRAIN never ran on has
| neither. d0 = 0, or -1 (a file in the way, or the card refused): then
| only the log is not written. Clobbers d0-d1/a0-a1.
stems_log_dirs:
        pea     nm_brain
        pea     stems_fpath
        jsr     SPRINTF
        addq.l  #8,%sp
        bsr.w   stems_mkdir_missing
        tst.l   %d0
        bmi.s   .Lld_out
        pea     nm_logdir
        pea     stems_fpath
        jsr     SPRINTF
        addq.l  #8,%sp
        bsr.w   stems_mkdir_missing
.Lld_out:
        rts

| ---- the take's folder into stems_fpath: stems_path to its last / -------
| Clobbers d0-d1/a0-a1.
stems_take_dir:
        lea     stems_path,%a0
        lea     stems_fpath,%a1
        moveq   #0,%d1
.Ltd_copy:
        move.b  (%a0)+,%d0
        move.b  %d0,(%a1)+
        beq.s   .Ltd_cut
        cmpi.b  #0x2f,%d0                   | /
        bne.s   .Ltd_copy
        move.l  %a1,%d1                     | just past the last /
        bra.s   .Ltd_copy
.Ltd_cut:
        movea.l %d1,%a1
        clr.b   -1(%a1)                     | the last /: its folder's end
        rts

| ---- is the name in stems_path taken? d0 = 0 free, 1 taken -------------
| Taken when its log is on the card (every take that ends writes one, so
| an earlier take of the minute with other sources still counts), or its
| folder is: so no take overwrites a file (Yves, 27 Oct 2026). Two
| lookups, each as costly as an open under the port (27 Oct 2026).
| Clobbers d0-d1/a0-a1.
stems_name_taken:
        bsr.w   stems_log_path
        movea.l FS_EXISTS_PTR,%a0
        pea     stems_fpath
        jsr     (%a0)
        addq.l  #4,%sp
        tst.l   %d0
        bne.s   .Lnt_taken
        bsr.w   stems_take_dir
        movea.l FS_EXISTS_PTR,%a0
        pea     stems_fpath
        jsr     (%a0)
        addq.l  #4,%sp
        tst.l   %d0
        bne.s   .Lnt_taken
        rts                                 | d0 = 0: free
.Lnt_taken:
        moveq   #1,%d0
        rts

| ---- file d3's header into a2: the template with its channels, its bytes a
| second, its block align and its bits, little-endian as RIFF wants -------
stems_hdr_fill:
        lea     stems_hdr,%a0
        movea.l %a2,%a1
        moveq   #HDR_SIZE/4,%d0
.Lhf_cp:
        move.l  (%a0)+,(%a1)+
        subq.l  #1,%d0
        bne.s   .Lhf_cp
        move.l  %d3,%d0
        lsl.l   #2,%d0
        lea     stems_ftab,%a0
        move.l  (%a0,%d0.l),%d1
        swap    %d1
        andi.l  #0xff,%d1                   | channels
        move.l  stems_lfmt,%d2
        andi.l  #1,%d2
        addq.l  #2,%d2                      | bytes a sample: 2, or 3 with 24 BIT
        move.b  %d1,22(%a2)                 | channels
        move.l  %d1,%d0
        mulu.l  %d2,%d0                     | block align
        move.b  %d0,32(%a2)
        lsl.l   #3,%d2
        move.b  %d2,34(%a2)                 | bits
        move.l  #44100,%d1
        mulu.l  %d1,%d0                     | bytes a second
        BYTEREV 0
        move.l  %d0,28(%a2)
        rts

| ---- start: a free name, the pool, the take's folder, one file per entry
| of the file table ---------------------------------------------------------
| d0 = 0 with every file open, or -1 with stems_status set and none open.
stems_start:
        lea     -12(%sp),%sp
        movem.l %d2-%d3/%a2,(%sp)
        clr.l   stems_nopen
        clr.l   stems_wfail
        clr.l   stems_zdone         | nothing of this take on the card yet
        bsr.w   stems_make_name     | the clock is read once: the minute can't move between tries
        bsr.w   stems_make_prefix
        tst.l   %d0
        bmi.w   .Ls_path
        bsr.w   stems_ensure_parents | AUDIO/!STEMS
        tst.l   %d0
        bmi.w   .Ls_path
        moveq   #1,%d2              | take n of the minute; the first has no number
.Ls_name:
        bsr.w   stems_name_taken
        tst.l   %d0
        beq.s   .Ls_free
        addq.l  #1,%d2
        moveq   #TAKE_NUM_MAX,%d0
        cmp.l   %d0,%d2
        bhi.w   .Ls_exists          | 99 takes in one minute
        move.l  %d2,-(%sp)
        pea     fmt_num
        pea     stems_name+11       | after YYMMDD-HHMM
        jsr     SPRINTF
        lea     12(%sp),%sp
        bsr.w   stems_make_prefix
        bra.s   .Ls_name
.Ls_free:
        bsr.w   stems_take_dir      | the take's own folder
        bsr.w   stems_mkdir_missing
        tst.l   %d0
        bmi.w   .Ls_path
        moveq   #0,%d3              | file j
.Ls_file:
        cmp.l   stems_nf,%d3
        bcc.s   .Ls_all
        bsr.w   stems_make_file
        pea     MODE_W
        pea     stems_fpath
        RAWCALL RAW_OPEN_PTR
        addq.l  #8,%sp
        tst.l   %d0
        ble.w   .Ls_open
        lea     stems_handle,%a0
        move.l  %d0,(%a0,%d3.l*4)
        lea     stems_fpos,%a0
        clr.l   (%a0,%d3.l*4)
        lea     stems_rbase,%a0     | the placeholder header at sector 0's place in the
        movea.l (%a0,%d3.l*4),%a2   | file's ring: the hook writes only past it until
        lea     stems_rpos,%a0      | the card has taken sector 0 (STEM_REC.md 20.7)
        adda.l  (%a0,%d3.l*4),%a2
        bsr.w   stems_hdr_fill
        addq.l  #1,stems_nopen
        addq.l  #1,%d3
        bra.s   .Ls_file
.Ls_all:
        moveq   #0,%d0
        bra.s   .Ls_out
.Ls_open:
        moveq   #ERR_OPEN,%d0
        move.l  %d0,stems_status
        bsr.w   stems_close_all
        moveq   #-1,%d0
        bra.s   .Ls_out
.Ls_path:
        moveq   #ERR_PATH,%d0
        move.l  %d0,stems_status
        moveq   #-1,%d0
        bra.s   .Ls_out
.Ls_exists:
        moveq   #ERR_EXISTS,%d0
        move.l  %d0,stems_status
        moveq   #-1,%d0
.Ls_out:
        movem.l (%sp),%d2-%d3/%a2
        lea     12(%sp),%sp
        rts

| ---- close every open file, as they are -----------------------------------
stems_close_all:
        move.l  %d2,-(%sp)
        moveq   #0,%d2
.Lx_trk:
        cmp.l   stems_nopen,%d2
        bcc.s   .Lx_done
        lea     stems_handle,%a0
        move.l  (%a0,%d2.l*4),-(%sp)
        RAWCALL RAW_CLOSE_PTR
        addq.l  #4,%sp
        addq.l  #1,%d2
        bra.s   .Lx_trk
.Lx_done:
        clr.l   stems_nopen
        move.l  (%sp)+,%d2
        rts

| ---- drain: whole sectors from each file's ring to the card -------------
| d1 = CHUNK_FRAMES: only while a chunk waits (recording). d1 = 1: every
| whole sector (the finish). A pass writes each file's waiting sectors, a
| chunk's at most, then takes stems_rd from what the card has; passes run
| until one writes nothing. No copy: the card takes the sectors where the
| hook wrote them (STEM_REC.md 20.7). d0 = 0, or -1 with ERR_WRITE set
| and stems_wfail = 1.
stems_drain:
        lea     -16(%sp),%sp
        movem.l %d2-%d5,(%sp)
        move.l  %d1,%d5             | the smallest batch worth taking
.Ld_more:
        cmpi.l  #CHUNK_FRAMES,%d5   | recording: the test seam holds the writer
        bne.s   .Ld_go              | between batches too, not only between passes
        bsr.w   stems_ui            | and the labels follow the take between chunks: a writer
                                    | behind the hook stays here, and the menu froze (3 Oct 2026)
        tst.l   stems_hold
        bne.s   .Ld_done
.Ld_go:
        move.l  stems_wr,%d2
        sub.l   stems_rd,%d2        | frames waiting
        cmp.l   %d5,%d2
        bcs.s   .Ld_done
        moveq   #0,%d3              | sectors this pass
        moveq   #0,%d4              | file j
.Ld_file:
        move.l  %d4,%d1
        bsr.w   stems_zwrite        | d0 = sectors written, or -1
        tst.l   %d0
        bmi.s   .Ld_err
        add.l   %d0,%d3
        addq.l  #1,%d4
        cmp.l   stems_nf,%d4
        bcs.s   .Ld_file
        bsr.w   stems_zrd           | the hook may reuse what the card has taken
        tst.l   %d3
        bne.s   .Ld_more
.Ld_done:
        moveq   #0,%d0
        bra.s   .Ld_out
.Ld_err:
        moveq   #-1,%d0
.Ld_out:
        movem.l (%sp),%d2-%d5
        lea     16(%sp),%sp
        rts

| ---- file d1's waiting sectors to the card, a chunk's at most -------------
| The sectors the hook has published in full, from the writer's place in
| the file's ring: one write, or two when they cross its end. While a take
| records, whole clusters of the mounted volume only: at most a chunk
| rounded up to whole clusters, ending on one. The file layer sends the
| card a command a cluster, so a write that ended inside one sent the rest
| of it later, after the other files' writes: the card went back to it
| (STEM_REC.md 20.11). The finish writes every whole sector. d0 = the
| sectors written, or -1 (stems_zput's).
        .if     CHUNK_FRAMES != 512             | a chunk's sectors = the file's bytes a frame
        .error  "CHUNK_FRAMES is not 512"
        .endif
stems_zwrite:
        lea     -20(%sp),%sp
        movem.l %d2-%d5/%a2,(%sp)
        move.l  %d1,%d4             | file j
        lea     stems_ftab,%a0
        moveq   #0,%d5
        move.w  2(%a0,%d4.l*4),%d5  | its bytes a frame: a chunk's sectors
        move.l  stems_tfr,%d2       | the take's frames
        mulu.l  %d5,%d2
        addi.l  #HDR_SIZE,%d2       | the file's published bytes
        lea     stems_fpos,%a0
        sub.l   (%a0,%d4.l*4),%d2   | ... past the card's
        bpl.s   .Lzw_wait
        moveq   #0,%d2
.Lzw_wait:
        lsr.l   #8,%d2
        lsr.l   #1,%d2              | whole sectors waiting
        moveq   #ST_RECORDING,%d0
        cmp.l   stems_state,%d0
        bne.s   .Lzw_sec            | finishing: every whole sector
        moveq   #0,%d0
        move.b  CARD_SPC,%d0
        subq.l  #1,%d0              | a cluster's sectors - 1
        bls.s   .Lzw_sec            | 0 or 1: a sector is a cluster
        add.l   %d0,%d5
        not.l   %d0                 | -(a cluster's sectors)
        and.l   %d0,%d5             | a chunk, up to whole clusters: at least one
        cmp.l   %d5,%d2
        bls.s   .Lzw_cap
        move.l  %d5,%d2
.Lzw_cap:
        lea     stems_fpos,%a0
        move.l  (%a0,%d4.l*4),%d3
        lsr.l   #8,%d3
        lsr.l   #1,%d3              | the file's sectors on the card: whole clusters
        add.l   %d3,%d2
        and.l   %d0,%d2             | the write's end, down to a cluster
        sub.l   %d3,%d2             | whole clusters, or none yet
        bcc.s   .Lzw_n
        moveq   #0,%d2
        bra.s   .Lzw_n
.Lzw_sec:
        cmp.l   %d5,%d2
        bls.s   .Lzw_n
        move.l  %d5,%d2             | a chunk's at most
.Lzw_n:
        move.l  %d2,%d5             | this call's sectors
        beq.s   .Lzw_all
.Lzw_run:
        lea     stems_rpos,%a0
        move.l  (%a0,%d4.l*4),%d0
        lea     stems_rbase,%a0
        movea.l (%a0,%d4.l*4),%a2
        adda.l  %d0,%a2             | the writer's place
        lea     stems_rsize,%a0
        move.l  (%a0,%d4.l*4),%d3
        sub.l   %d0,%d3
        lsr.l   #8,%d3
        lsr.l   #1,%d3              | sectors to the ring's end, at least 1
        cmp.l   %d2,%d3
        bls.s   .Lzw_cut
        move.l  %d2,%d3
.Lzw_cut:
        bsr.w   stems_zput
        tst.l   %d0
        bmi.s   .Lzw_out
        sub.l   %d3,%d2
        bne.s   .Lzw_run            | the rest from the ring's start
.Lzw_all:
        move.l  %d5,%d0
.Lzw_out:
        movem.l (%sp),%d2-%d5/%a2
        lea     20(%sp),%sp
        rts

| ---- d3 sectors of file d4 from a2 (the writer's place) to the card -------
| Timed for the readout. Keeps the file's first sector in its sector-0
| copy, and moves the file's card length and the writer's place on (to the
| ring's start at its end). d0 = 0, or -1 with ERR_WRITE set and
| stems_wfail = 1. Keeps d2-d7 and a2.
stems_zput:
        move.l  DTCN3,-(%sp)        | the write's start, for the readout
        move.l  %d3,-(%sp)
        move.l  %a2,-(%sp)
        lea     stems_handle,%a0
        move.l  (%a0,%d4.l*4),-(%sp)
        RAWCALL RAW_WRITE_PTR
        lea     12(%sp),%sp
        move.l  DTCN3,%d1
        sub.l   (%sp)+,%d1
        bsr.w   stems_st_write      | d1 counts, d3 sectors; keeps d0
        tst.l   %d0
        bmi.s   .Lzp_err
        lea     stems_fpos,%a0
        tst.l   (%a0,%d4.l*4)
        bne.s   .Lzp_moved
        move.l  %d4,%d1             | the file's first sector: keep a copy
        bsr.w   stems_sec0
        movea.l %a2,%a1
        move.l  #128,%d1
.Lzp_c0:
        move.l  (%a1)+,(%a0)+
        subq.l  #1,%d1
        bne.s   .Lzp_c0
.Lzp_moved:
        move.l  %d3,%d1
        lsl.l   #8,%d1
        add.l   %d1,%d1             | bytes written
        lea     stems_fpos,%a0
        add.l   %d1,(%a0,%d4.l*4)
        lea     stems_rpos,%a0
        add.l   (%a0,%d4.l*4),%d1
        lea     stems_rsize,%a1
        cmp.l   (%a1,%d4.l*4),%d1
        bcs.s   .Lzp_pos
        moveq   #0,%d1              | the ring's end: its start
.Lzp_pos:
        move.l  %d1,(%a0,%d4.l*4)
        moveq   #0,%d0
        rts
.Lzp_err:
        moveq   #ERR_WRITE,%d0
        move.l  %d0,stems_status
        moveq   #1,%d0
        move.l  %d0,stems_wfail
        moveq   #-1,%d0
        rts

| ---- stems_rd on by the frames every file now has on the card ------------
| Each file's whole frames past its header in the sectors written; the
| least of them, at most the take's (stems_zdone keeps the last). stems_rd
| moves on by the difference, as the copy moved it, so a test that pokes
| stems_wr and stems_rd together keeps their distance. One store: the
| hook reads it for its room test. Uses d0, d1, a0.
stems_zrd:
        lea     -8(%sp),%sp
        movem.l %d2/%d4,(%sp)
        move.l  stems_tfr,%d2       | at most the take's frames
        moveq   #0,%d4
.Lzr_file:
        lea     stems_fpos,%a0
        move.l  (%a0,%d4.l*4),%d0
        subi.l  #HDR_SIZE,%d0
        bpl.s   .Lzr_some
        moveq   #0,%d0
.Lzr_some:
        lea     stems_ftab,%a0
        moveq   #0,%d1
        move.w  2(%a0,%d4.l*4),%d1
        divu.l  %d1,%d0             | its whole frames on the card
        cmp.l   %d2,%d0
        bcc.s   .Lzr_next
        move.l  %d0,%d2             | the least yet
.Lzr_next:
        addq.l  #1,%d4
        cmp.l   stems_nf,%d4
        bcs.s   .Lzr_file
        move.l  %d2,%d0
        sub.l   stems_zdone,%d0     | the frames newly on the card
        move.l  %d2,stems_zdone
        add.l   stems_rd,%d0
        move.l  %d0,stems_rd
        movem.l (%sp),%d2/%d4
        lea     8(%sp),%sp
        rts

| ---- file d1's last sector, padded with zeros (the finish, after drain(1))
| d0 = the file's exact length, 44 + the take's frames, or -1 with ERR_WRITE
| set. Fewer than 512 bytes wait, whole longs; the hook adds nothing in
| FINISHING, so the sector's rest (a staged frame never published) is free.
stems_ztail:
        lea     -16(%sp),%sp
        movem.l %d2-%d4/%a2,(%sp)
        move.l  %d1,%d4             | file j
        lea     stems_ftab,%a0
        moveq   #0,%d2
        move.w  2(%a0,%d4.l*4),%d2
        move.l  stems_tfr,%d0       | the take's frames
        mulu.l  %d0,%d2
        addi.l  #HDR_SIZE,%d2       | the exact length
        lea     stems_fpos,%a0
        move.l  %d2,%d0
        sub.l   (%a0,%d4.l*4),%d0   | bytes not on the card yet
        ble.s   .Lzt_ok
        cmpi.l  #512,%d0
        bcs.s   .Lzt_pad
        move.l  (%a0,%d4.l*4),%d2   | a whole sector waits (drain(1) stopped short):
        bra.s   .Lzt_ok             | the length is what the card has
.Lzt_pad:
        lea     stems_rbase,%a0
        movea.l (%a0,%d4.l*4),%a2
        lea     stems_rpos,%a0
        adda.l  (%a0,%d4.l*4),%a2   | the last sector, in the ring
        lea     (%a2,%d0.l),%a0
        neg.l   %d0
        addi.l  #512,%d0            | zeros to its end
.Lzt_zero:
        clr.l   (%a0)+
        subq.l  #4,%d0
        bne.s   .Lzt_zero
        moveq   #1,%d3
        bsr.w   stems_zput
        tst.l   %d0
        bmi.s   .Lzt_out
.Lzt_ok:
        move.l  %d2,%d0
.Lzt_out:
        movem.l (%sp),%d2-%d4/%a2
        lea     16(%sp),%sp
        rts

| ---- finish: the rest, then per file the header, the length, close -------
stems_finish:
        lea     -16(%sp),%sp
        movem.l %d2-%d4/%a2,(%sp)
        tst.l   stems_wfail
        bne.s   .Lz_files
        moveq   #1,%d1
        bsr.w   stems_drain         | every whole sector left
.Lz_files:
        moveq   #0,%d4
.Lz_trk:
        cmp.l   stems_nopen,%d4
        bcc.w   .Lz_done
        lea     stems_fpos,%a0
        move.l  (%a0,%d4.l*4),%d2   | on the card
        tst.l   stems_wfail
        bne.s   .Lz_len
        move.l  %d4,%d1
        bsr.w   stems_ztail         | the last sector, padded: the exact length
        tst.l   %d0
        bmi.s   .Lz_len             | it failed: what is on the card
        move.l  %d0,%d2
.Lz_len:
        move.l  %d2,%d3
        subi.l  #HDR_SIZE,%d3       | data bytes
        bpl.s   .Lz_pos
        moveq   #0,%d3
.Lz_pos:
        move.l  %d4,%d0
        lsl.l   #2,%d0
        lea     stems_ftab,%a0
        move.l  (%a0,%d0.l),%d1
        swap    %d1
        andi.l  #0xff,%d1                   | channels
        move.l  stems_lfmt,%d0
        andi.l  #1,%d0
        addq.l  #2,%d0                      | bytes a sample: 2, or 3 with 24 BIT
        mulu.l  %d0,%d1                     | block align
        move.l  %d3,%d0
        divu.l  %d1,%d0
        lea     stems_fsmp,%a0
        move.l  %d0,(%a0,%d4.l*4)           | its samples, for its .ot
        mulu.l  %d1,%d0
        move.l  %d0,%d3                     | whole frames of this file only
        moveq   #HDR_SIZE,%d2
        add.l   %d3,%d2             | the length: 44 + data
        lea     stems_fpos,%a0
        tst.l   (%a0,%d4.l*4)
        beq.w   .Lz_close           | nothing on the card: no header to fix
        move.l  %d4,%d1
        bsr.w   stems_sec0
        movea.l %a0,%a2
        move.l  %d3,%d0
        BYTEREV 0
        move.l  %d0,40(%a2)         | data size, little-endian
        moveq   #36,%d0
        add.l   %d3,%d0
        BYTEREV 0
        move.l  %d0,4(%a2)          | RIFF size = 36 + data
        clr.l   -(%sp)
        lea     stems_handle,%a0
        move.l  (%a0,%d4.l*4),-(%sp)
        RAWCALL RAW_SEEK_PTR
        addq.l  #8,%sp
        tst.l   %d0
        bmi.s   .Lz_seekerr
        pea     1
        move.l  %a2,-(%sp)
        lea     stems_handle,%a0
        move.l  (%a0,%d4.l*4),-(%sp)
        RAWCALL RAW_WRITE_PTR
        lea     12(%sp),%sp
        tst.l   %d0
        bmi.s   .Lz_werr
.Lz_setlen:
        move.l  %d2,-(%sp)
        lea     stems_handle,%a0
        move.l  (%a0,%d4.l*4),-(%sp)
        RAWCALL RAW_SETLEN_PTR
        addq.l  #8,%sp
        tst.l   %d0
        bmi.s   .Lz_cerr
.Lz_close:
        lea     stems_handle,%a0
        move.l  (%a0,%d4.l*4),-(%sp)
        RAWCALL RAW_CLOSE_PTR
        addq.l  #4,%sp
        tst.l   %d0
        bpl.s   .Lz_next
        moveq   #ERR_CLOSE,%d0
        move.l  %d0,stems_status
.Lz_next:
        addq.l  #1,%d4
        bra.w   .Lz_trk
.Lz_seekerr:
        moveq   #ERR_SEEK,%d0
        move.l  %d0,stems_status
        bra.s   .Lz_setlen
.Lz_werr:
        moveq   #ERR_WRITE,%d0
        move.l  %d0,stems_status
        bra.s   .Lz_setlen
.Lz_cerr:
        moveq   #ERR_CLOSE,%d0
        move.l  %d0,stems_status
        bra.s   .Lz_close
.Lz_done:
        tst.l   stems_wfail
        bne.s   .Lz_rd
        bsr.w   stems_zrd           | every frame on the card: stems_rd reaches stems_wr
.Lz_rd:
        bsr.w   stems_stats         | the readout, beside the closed files
        bsr.w   stems_otfiles       | each file's tempo and length, for timestretch
        clr.l   stems_nopen
        clr.l   stems_wfail
        movem.l (%sp),%d2-%d4/%a2
        lea     16(%sp),%sp
        rts

| ---- the readout's writer counters: d1 = DTCN3 counts; d0 is kept --------
stems_st_write:                     | one card write of d3 sectors
        addq.l  #1,stems_st_wn
        cmp.l   stems_st_wmax,%d1
        bls.s   .Lsw_us
        move.l  %d1,stems_st_wmax
.Lsw_us:
        move.l  %d0,-(%sp)
        move.l  %d1,%d0
        divu.l  %d3,%d0             | counts a sector
        not.l   %d0
        cmp.l   stems_st_wfast,%d0
        bls.s   .Lsw_slow
        move.l  %d0,stems_st_wfast  | the fastest write yet
.Lsw_slow:
        move.l  #BUS_MHZ,%d0
        divu.l  %d0,%d1
        add.l   %d1,stems_st_wsum
        move.l  %a0,-(%sp)
        lea     stems_st_wrec,%a0   | while recording, or while saving
        moveq   #ST_RECORDING,%d0
        cmp.l   stems_state,%d0
        beq.s   .Lsw_rec
        lea     stems_st_wsav,%a0
.Lsw_rec:
        add.l   %d1,(%a0)           | its microseconds
        move.l  %d3,%d0
        lsl.l   #8,%d0
        add.l   %d0,%d0
        add.l   %d0,4(%a0)          | its bytes
        movea.l (%sp)+,%a0
        move.l  (%sp)+,%d0
        rts

| ---- d1 = (d0:d1) / d2, unsigned, d0 < d2 (a 64-bit sum over its count);
| d0 = the remainder. Uses d3.
stems_div64:
        moveq   #32,%d3
.Ldv_bit:
        add.l   %d1,%d1             | d0:d1 one bit left
        addx.l  %d0,%d0
        bcs.s   .Ldv_sub            | a 33-bit d0 is above d2
        cmp.l   %d2,%d0
        bcs.s   .Ldv_next
.Ldv_sub:
        sub.l   %d2,%d0
        addq.l  #1,%d1              | the quotient's next bit
.Ldv_next:
        subq.l  #1,%d3
        bne.s   .Ldv_bit
        rts

| ---- d1 = the mean of a 64-bit sum at a0 over stems_st_n, in DTCN3 counts
| (the caller converts: stems_st_us, stems_st_ns). Keeps a0.
stems_st_mean:
        moveq   #0,%d1
        move.l  stems_st_n,%d2
        beq.s   .Lsm_out
        move.l  (%a0),%d0
        move.l  4(%a0),%d1
        bsr.w   stems_div64         | counts a frame
.Lsm_out:
        rts

| ---- d1 = d1 DTCN3 counts in nanoseconds (below 32 ms: 1,000 x counts),
| through stems_st_us's division
stems_st_ns:
        move.l  %d0,-(%sp)
        move.l  #1000,%d0
        mulu.l  %d0,%d1
        move.l  (%sp)+,%d0
| ---- d1 = d1 DTCN3 counts in microseconds ---------------------------------
stems_st_us:
        move.l  %d0,-(%sp)
        move.l  #BUS_MHZ,%d0
        divu.l  %d0,%d1
        move.l  (%sp)+,%d0
        rts

| ---- a3 = the end of the text at a3 (its NUL) -----------------------------
stems_st_tail:
        tst.b   (%a3)
        beq.s   .Lst_out
        addq.l  #1,%a3
        bra.s   stems_st_tail
.Lst_out:
        rts

| ---- a phase line of STATS.TXT at a3: a0 = (microseconds, bytes), a1 = its
| format (ms, KB, microseconds a KB). Uses d0-d4, a0, a1; a3 = the text's end.
stems_st_cline:
        move.l  (%a0),%d2                   | microseconds
        move.l  4(%a0),%d3
        moveq   #10,%d0
        lsr.l   %d0,%d3                     | KB
        moveq   #0,%d4
        tst.l   %d3
        beq.s   .Lcl_n
        move.l  %d2,%d4
        divu.l  %d3,%d4                     | microseconds a KB
.Lcl_n:
        move.l  %d4,-(%sp)
        move.l  %d3,-(%sp)
        move.l  %d2,%d0
        move.l  #1000,%d1
        divu.l  %d1,%d0
        move.l  %d0,-(%sp)                  | ms
        move.l  %a1,-(%sp)
        move.l  %a3,-(%sp)
        jsr     SPRINTF
        lea     20(%sp),%sp
        bsr.w   stems_st_tail
        rts

| ---- the take's log, /BRAIN/STEMS/<take>.TXT: two sectors of text -------
| After the take's files are closed (stems_finish), unless a card write
| failed: the card may refuse this one too. Built in sector-0 copies 0 and 1,
| free by then (about 500 bytes; the file's length is the
| text's). An error here changes nothing: the take is whole without it.
stems_stats:
        lea     -32(%sp),%sp
        movem.l %d2-%d7/%a2-%a3,(%sp)
        tst.l   stems_wfail
        bne.w   .Lo_out
        moveq   #0,%d1
        bsr.w   stems_sec0
        movea.l %a0,%a2             | a2: the text
        movea.l %a0,%a3             | a3: its end
        move.l  #255,%d0
.Lo_clr:
        clr.l   (%a0)+              | 1,024 bytes of NUL: the sectors past the text
        subq.l  #1,%d0
        bpl.s   .Lo_clr
        pea     stems_name                          | STEM REC STATS <take>
        pea     st_f_take
        move.l  %a3,-(%sp)
        jsr     SPRINTF
        lea     12(%sp),%sp
        bsr.w   stems_st_tail
        move.l  stems_status,%d0                    | status <name>
        lea     lbl_ok,%a0
        beq.s   .Lo_st
        lea     err_names,%a0
        movea.l (%a0,%d0.l*4),%a0
.Lo_st:
        move.l  %a0,-(%sp)
        pea     st_f_status
        move.l  %a3,-(%sp)
        jsr     SPRINTF
        lea     12(%sp),%sp
        bsr.w   stems_st_tail
        moveq   #16,%d2                             | frames, seconds, files, bits
        move.l  stems_lfmt,%d0
        btst    #0,%d0
        beq.s   .Lo_bits
        moveq   #24,%d2
.Lo_bits:
        move.l  %d2,-(%sp)
        move.l  stems_nf,-(%sp)
        move.l  stems_frames,%d0
        lsl.l   #4,%d0
        move.l  #44100,%d1
        divu.l  %d1,%d0
        move.l  %d0,-(%sp)
        move.l  stems_frames,-(%sp)
        pea     st_f_take2
        move.l  %a3,-(%sp)
        jsr     SPRINTF
        lea     24(%sp),%sp
        bsr.w   stems_st_tail
        move.l  stems_rframes,-(%sp)                | ring peak
        move.l  stems_peak,-(%sp)
        pea     st_f_ring
        move.l  %a3,-(%sp)
        jsr     SPRINTF
        lea     16(%sp),%sp
        bsr.w   stems_st_tail
        move.l  stems_st_wmax,%d1                   | card writes
        bsr.w   stems_st_us
        move.l  %d1,-(%sp)
        move.l  stems_st_wsum,%d0
        move.l  #1000,%d1
        divu.l  %d1,%d0
        move.l  %d0,-(%sp)
        move.l  stems_st_wn,-(%sp)
        pea     st_f_writes
        move.l  %a3,-(%sp)
        jsr     SPRINTF
        lea     20(%sp),%sp
        bsr.w   stems_st_tail
        moveq   #0,%d1                              | the fastest card write
        move.l  stems_st_wfast,%d0
        not.l   %d0                                 | counts a sector
        beq.s   .Lo_wf
        move.l  #BUS_MHZ*500000,%d1                 | half a KB over its seconds: KB/s
        divu.l  %d0,%d1
.Lo_wf:
        move.l  %d1,-(%sp)
        pea     st_f_wfast
        move.l  %a3,-(%sp)
        jsr     SPRINTF
        lea     12(%sp),%sp
        bsr.w   stems_st_tail
        lea     stems_st_wrec,%a0                   | the card writes while recording
        lea     st_f_wrec,%a1
        bsr.w   stems_st_cline
        lea     stems_st_wsav,%a0                   | ... and while saving
        lea     st_f_wsav,%a1
        bsr.w   stems_st_cline
        pea     TASK_SLEEP_US                       | the writer's longest sleep
        move.l  stems_st_smax,%d1
        bsr.w   stems_st_us
        move.l  %d1,-(%sp)
        pea     st_f_sleep
        move.l  %a3,-(%sp)
        jsr     SPRINTF
        lea     16(%sp),%sp
        bsr.w   stems_st_tail
        move.l  stems_st_hmax,%d1                   | the hook
        bsr.w   stems_st_us
        move.l  %d1,-(%sp)
        lea     stems_st_hsum,%a0
        bsr.w   stems_st_mean
        bsr.w   stems_st_us
        move.l  %d1,-(%sp)
        pea     st_f_hook
        move.l  %a3,-(%sp)
        jsr     SPRINTF
        lea     16(%sp),%sp
        bsr.w   stems_st_tail
        lea     stems_st_psum+32,%a0                | its parts' means, the last pushed first
        moveq   #3,%d4
.Lo_pm:
        subq.l  #8,%a0
        bsr.w   stems_st_mean
        bsr.w   stems_st_ns
        move.l  %d1,-(%sp)
        subq.l  #1,%d4
        bpl.s   .Lo_pm
        pea     st_f_pmean
        move.l  %a3,-(%sp)
        jsr     SPRINTF
        lea     24(%sp),%sp
        bsr.w   stems_st_tail
        lea     stems_st_pmax+16,%a0                | ... and their longest
        moveq   #3,%d4
.Lo_pl:
        move.l  -(%a0),%d1
        bsr.w   stems_st_ns
        move.l  %d1,-(%sp)
        subq.l  #1,%d4
        bpl.s   .Lo_pl
        pea     st_f_plong
        move.l  %a3,-(%sp)
        jsr     SPRINTF
        lea     24(%sp),%sp
        bsr.w   stems_st_tail
        move.l  stems_st_n,-(%sp)                   | the hook and the stock frame routine
        move.l  stems_st_fmax,%d1
        bsr.w   stems_st_us
        move.l  %d1,-(%sp)
        lea     stems_st_fsum,%a0
        bsr.w   stems_st_mean
        bsr.w   stems_st_us
        move.l  %d1,-(%sp)
        pea     st_f_frame
        move.l  %a3,-(%sp)
        jsr     SPRINTF
        lea     20(%sp),%sp
        bsr.w   stems_st_tail
        moveq   #0,%d0                              | the card's DMA modes and its cluster
        move.b  CARD_SPC,%d0
        move.l  %d0,-(%sp)
        moveq   #0,%d0
        move.b  CARD_MWDMA,%d0
        move.l  %d0,-(%sp)
        moveq   #0,%d0
        move.b  CARD_UDMA,%d0
        move.l  %d0,-(%sp)
        pea     st_f_card
        move.l  %a3,-(%sp)
        jsr     SPRINTF
        lea     20(%sp),%sp
        bsr.w   stems_st_tail
        move.l  stems_yes_fires,-(%sp)              | the main page's YES: the last gap the
        move.l  stems_yes_gap,-(%sp)                | double tap measured, and its arms
        pea     st_f_yes
        move.l  %a3,-(%sp)
        jsr     SPRINTF
        lea     16(%sp),%sp
        bsr.w   stems_st_tail
        move.l  %a3,%d7
        sub.l   %a2,%d7                             | d7: the text's length
        bsr.w   stems_log_dirs
        tst.l   %d0
        bmi.s   .Lo_out                             | no folder for it: no log, the take stands
        bsr.w   stems_log_path
        pea     MODE_W
        pea     stems_fpath
        RAWCALL RAW_OPEN_PTR
        addq.l  #8,%sp
        move.l  %d0,%d6                             | d6: the handle
        ble.s   .Lo_out
        pea     2
        move.l  %a2,-(%sp)
        move.l  %d6,-(%sp)
        RAWCALL RAW_WRITE_PTR
        lea     12(%sp),%sp
        move.l  %d7,-(%sp)
        move.l  %d6,-(%sp)
        RAWCALL RAW_SETLEN_PTR
        addq.l  #8,%sp
        move.l  %d6,-(%sp)
        RAWCALL RAW_CLOSE_PTR
        addq.l  #4,%sp
.Lo_out:
        movem.l (%sp),%d2-%d7/%a2-%a3
        lea     32(%sp),%sp
        rts

| ---- each file's .ot: the take's tempo and the file's length ------------
| The Octatrack reads a sample's tempo from the attributes file beside it
| (<name>.ot); without one it guesses a power of two bars from the length,
| so a take that isn't one, two, four ... bars timestretched at the wrong
| tempo. Per file with samples on the card: the tempo latched at the start,
| the trim and loop lengths in bars * 100, timestretch NORMAL, no loop,
| +12 dB (OT_GAIN), the trim the whole file, no slices, and the checksum,
| the 16-bit sum of bytes 20 to 829. Written after the log, through file
| 0's sector-0 copy. Nothing after a failed card write. Uses d0-d6, a0-a2.
stems_otfiles:
        lea     -24(%sp),%sp
        movem.l %d2-%d6/%a2,(%sp)
        tst.l   stems_wfail
        bne.w   .Lt_out
        moveq   #0,%d3              | d3: the file
.Lt_file:
        cmp.l   stems_nopen,%d3
        bcc.w   .Lt_out
        lea     stems_fsmp,%a0
        move.l  (%a0,%d3.l*4),%d5   | d5: its samples
        beq.w   .Lt_next            | nothing on the card: no .ot
        moveq   #0,%d1
        bsr.w   stems_sec0
        movea.l %a0,%a2             | a2: the .ot
        move.l  #255,%d0
.Lt_clr:
        clr.l   (%a0)+              | 1,024 bytes: the file, then the second sector's rest
        subq.l  #1,%d0
        bpl.s   .Lt_clr
        movea.l %a2,%a0
        lea     ot_hdr,%a1
        moveq   #23,%d0
.Lt_hdr:
        move.b  (%a1)+,(%a0)+
        subq.l  #1,%d0
        bne.s   .Lt_hdr
        move.l  stems_ltempo,%d4    | d4: BPM * 24
        move.l  %d4,%d0
        bsr.w   stems_ot32          | 0x17 the tempo
        move.l  %d5,%d0             | d6: bars * 100, rounded; F * t would pass
        lsr.l   #4,%d0              | 32 bits, so (F >> 8) * t, then the rest
        move.l  %d0,%d2             | d2: F, the 16-sample frames
        lsr.l   #8,%d0
        mulu.l  %d4,%d0             | (F >> 8) * t
        move.l  %d0,%d6
        move.l  #OT_BARS_DIV,%d1
        divu.l  %d1,%d6             | its quotient
        move.l  #OT_BARS_DIV,%d1
        mulu.l  %d6,%d1
        sub.l   %d1,%d0             | its remainder
        lsl.l   #8,%d0
        lsl.l   #8,%d6
        andi.l  #0xff,%d2
        mulu.l  %d4,%d2
        add.l   %d2,%d0             | (r << 8) + (F & 255) * t
        addi.l  #OT_BARS_DIV/2,%d0
        move.l  #OT_BARS_DIV,%d1
        divu.l  %d1,%d0
        add.l   %d0,%d6
        move.l  %d6,%d0
        bsr.w   stems_ot32          | 0x1b the trim length
        move.l  %d6,%d0
        bsr.w   stems_ot32          | 0x1f the loop length
        moveq   #2,%d0
        bsr.w   stems_ot32          | 0x23 timestretch NORMAL
        moveq   #0,%d0
        bsr.w   stems_ot32          | 0x27 no loop
        clr.b   (%a0)+
        move.b  #OT_GAIN,(%a0)+     | 0x2b the gain, (g - 48) / 2 dB
        move.b  #0xff,(%a0)+        | 0x2d the trig quantization: direct
        moveq   #0,%d0
        bsr.w   stems_ot32          | 0x2e the trim start
        move.l  %d5,%d0
        bsr.w   stems_ot32          | 0x32 the trim end
        moveq   #0,%d0
        bsr.w   stems_ot32          | 0x36 the loop point; no slices
        lea     20(%a2),%a0         | the firmware sums from the version on (SAMPLE_SAVE.md 8.1)
        move.l  #OT_SIZE-2-20,%d1
        moveq   #0,%d0
        moveq   #0,%d2
.Lt_sum:
        move.b  (%a0)+,%d2
        add.l   %d2,%d0
        subq.l  #1,%d1
        bne.s   .Lt_sum
        move.b  %d0,OT_SIZE-1(%a2)  | the checksum, big-endian
        lsr.l   #8,%d0
        move.b  %d0,OT_SIZE-2(%a2)
        bsr.w   stems_make_file     | <take>-<file>.wav, then .ot in its place
        lea     stems_fpath,%a0
.Lt_end:
        tst.b   (%a0)+
        bne.s   .Lt_end
        move.b  #0x6f,-4(%a0)       | o
        move.b  #0x74,-3(%a0)       | t
        clr.b   -2(%a0)
        pea     MODE_W
        pea     stems_fpath
        RAWCALL RAW_OPEN_PTR
        addq.l  #8,%sp
        move.l  %d0,%d6             | d6: the handle
        ble.s   .Lt_next
        pea     2
        move.l  %a2,-(%sp)
        move.l  %d6,-(%sp)
        RAWCALL RAW_WRITE_PTR
        lea     12(%sp),%sp
        pea     OT_SIZE
        move.l  %d6,-(%sp)
        RAWCALL RAW_SETLEN_PTR
        addq.l  #8,%sp
        move.l  %d6,-(%sp)
        RAWCALL RAW_CLOSE_PTR
        addq.l  #4,%sp
.Lt_next:
        addq.l  #1,%d3
        bra.w   .Lt_file
.Lt_out:
        movem.l (%sp),%d2-%d6/%a2
        lea     24(%sp),%sp
        rts

| ---- d0 into a0, big-endian, a byte at a time: the .ot's longs aren't
| aligned. Advances a0. Uses d1.
stems_ot32:
        move.l  %d0,%d1
        swap    %d1
        lsr.l   #8,%d1
        move.b  %d1,(%a0)+
        move.l  %d0,%d1
        swap    %d1
        move.b  %d1,(%a0)+
        move.l  %d0,%d1
        lsr.l   #8,%d1
        move.b  %d1,(%a0)+
        move.b  %d0,(%a0)+
        rts

| ---- the raw file routines, measured (a test seam; STEM_REC.md 12.1) -----
| Runs in the task when stems_probe is non-zero. Writes <set>/PROBE.BIN:
| three 0xAA sectors in one write, one 0xBB sector in a second write, a
| seek to 0, one 0xCC sector over sector 0, length 1000, close. Each
| routine's d0 goes to stems_probe_res, in that order.
stems_probe_run:
        lea     -12(%sp),%sp
        movem.l %d2-%d3/%a2,(%sp)
        lea     stems_probe_res,%a0
        moveq   #7,%d0
.Lq_clr:
        clr.l   (%a0)+
        subq.l  #1,%d0
        bne.s   .Lq_clr
        lea     SET_PATH,%a0        | <set>/PROBE.BIN
        lea     stems_fpath,%a1
.Lq_set:
        move.b  (%a0)+,(%a1)+
        bne.s   .Lq_set
        subq.l  #1,%a1
        lea     probe_name,%a0
.Lq_name:
        move.b  (%a0)+,(%a1)+
        bne.s   .Lq_name
        movea.l #stems_ring+UNCACHED,%a2    | the ring's start (no take runs): AA AA AA BB CC
        movea.l %a2,%a0
        move.l  #0xaaaaaaaa,%d0
        move.l  #384,%d1
.Lq_a:  move.l  %d0,(%a0)+
        subq.l  #1,%d1
        bne.s   .Lq_a
        move.l  #0xbbbbbbbb,%d0
        move.l  #128,%d1
.Lq_b:  move.l  %d0,(%a0)+
        subq.l  #1,%d1
        bne.s   .Lq_b
        move.l  #0xcccccccc,%d0
        move.l  #128,%d1
.Lq_c:  move.l  %d0,(%a0)+
        subq.l  #1,%d1
        bne.s   .Lq_c
        pea     MODE_W
        pea     stems_fpath
        RAWCALL RAW_OPEN_PTR
        addq.l  #8,%sp
        move.l  %d0,stems_probe_res
        move.l  %d0,%d2             | the handle
        ble.w   .Lq_out
        pea     3
        move.l  %a2,-(%sp)
        move.l  %d2,-(%sp)
        RAWCALL RAW_WRITE_PTR
        lea     12(%sp),%sp
        move.l  %d0,stems_probe_res+4
        pea     1
        pea     1536(%a2)
        move.l  %d2,-(%sp)
        RAWCALL RAW_WRITE_PTR
        lea     12(%sp),%sp
        move.l  %d0,stems_probe_res+8
        clr.l   -(%sp)
        move.l  %d2,-(%sp)
        RAWCALL RAW_SEEK_PTR
        addq.l  #8,%sp
        move.l  %d0,stems_probe_res+12
        pea     1
        pea     2048(%a2)
        move.l  %d2,-(%sp)
        RAWCALL RAW_WRITE_PTR
        lea     12(%sp),%sp
        move.l  %d0,stems_probe_res+16
        pea     1000
        move.l  %d2,-(%sp)
        RAWCALL RAW_SETLEN_PTR
        addq.l  #8,%sp
        move.l  %d0,stems_probe_res+20
        move.l  %d2,-(%sp)
        RAWCALL RAW_CLOSE_PTR
        addq.l  #4,%sp
        move.l  %d0,stems_probe_res+24
.Lq_out:
        movem.l (%sp),%d2-%d3/%a2
        lea     12(%sp),%sp
        rts
