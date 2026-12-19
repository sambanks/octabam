| PICKUP WINDOW -- Encoder C (DIV: 18 musical + granular loop divisions, 0/1 = 1/1;
| hold [FUNC] + turn DIV to snap between even power-of-2 divisions 1/1..1/128) +
| Encoder D (SHFT: 0..127 smooth loop-window start scanner when DIV > 1)
| on Pickup SRC page. Zero .data, zero DSP cost, overdub-safe (voice+2 != 0).
| ColdFire V4e (m68k-elf-as -mcpu=5475). (8thmyth, Dec 2026)
|
| DIV table (18 steps, 0..17; 0 and 1 both map to 1/1 for saved-project LEN=1 compat):
|   0: 1/1   1: 1/1*  2: 3/4   3: 2/3   4: 5/8   5: 1/2*
|   6: 3/8   7: 1/3   8: 1/4*  9: 3/16 10: 1/5  11: 1/6
|  12: 1/8* 13: 1/12 14: 1/16*15: 1/32*16: 1/64*17: 1/128*
|  (* = [FUNC] + DIV snap points: 1, 5, 8, 12, 14, 15, 16, 17)
|
| Detours:
|   1. pw_rate_skip (0x400040d6): in increment builder 0x40004008, skip RATE
|      scaling when voice[track].machine == 4 (Pickup), so SHFT=0 plays at 1.0x.
|   2. pw_len_skip (0x40006378): in Pickup arm/overdub 0x40005ff0, force
|      stock 1x length multiplier (d2=1) instead of reading DIV from a0@(4).
|   3. pw_window (0x40007ed8): in voice renderer 0x40007960 after bounds commit,
|      for Pickup (voice@(20)==4) when not overdubbing (voice@(2)==0):
|        - DIV <= 1: restores full loop [0, END) so returning from SHFT>0 never
|          leaves start stuck.
|        - DIV > 1: dynamically windows voice@(40/48/56)=win_start,
|          voice@(44/52/60)=win_end and clamps voice@(64/68/72/76) inside [win_start, win_end).

        .equ    VOICES_BASE,    0x800049d8      | 8 x 168-byte voice structs
        .equ    VOICE_STRIDE,   168
        .equ    FUNC_HELD,      0x46c7dd26      | u32: != 0 when [FUNC] key is held

        .equ    RET_40E6,       0x400040e6      | stock RATE scaling body
        .equ    RET_4100,       0x40004100      | stock RATE bypass target
        .equ    RET_6384,       0x40006384      | after LEN read in 0x40005ff0
        .equ    RET_7EE4,       0x40007ee4      | after 0x40007ed8 (12 bytes)
        .equ    RET_7F02,       0x40007f02      | bnes target of 0x40007ee2
        .equ    REC_BANKS_MASK, 0x80004f18

        .text
        .global pw_div_fmt, pw_div_func_snap, pw_rate_skip, pw_len_skip, pw_window

| ---- Formatter A for DIV: void pw_div_fmt(char *buf, int val) ----
| Stack: 4(%sp)=buf, 8(%sp)=val (0..17). Copies NUL-terminated string (no trailing spaces,
| so Octatrack's strlen-based centering aligns every label cleanly inside the encoder box).
pw_div_fmt:
        move.l  4(%sp),%a0                      | dst buf
        move.l  8(%sp),%d0                      | val
        tst.l   %d0
        bge     1f
        moveq   #0,%d0
1:      cmp.l   #17,%d0
        ble     2f
        moveq   #17,%d0
2:      move.l  %d0,%d1
        add.l   %d0,%d0                         | 2*val
        add.l   %d1,%d0                         | 3*val
        add.l   %d0,%d0                         | 6*val (fixed 6-byte NUL-padded entries)
        lea     pw_div_strs(%pc),%a1
        add.l   %d0,%a1
3:      move.b  (%a1)+,(%a0)+
        bne     3b
        rts

| ---- Encoder C callback: int pw_div_func_snap(int param, int delta, int cur) ----
| Installed at Pickup ParamDesc +0x12a + 4*2 (0x400d3796).
| Normal turn: steps through all 18 divisions (0..17).
| Hold [FUNC] + turn: snaps across even power-of-2 divisions (1/1..1/128).
pw_div_func_snap:
        move.l  8(%sp),%d1                      | delta (signed)
        move.l  12(%sp),%d0                     | cur_val (0..17)
        tst.l   %d1
        beq     .Lfs_done
        tst.l   (FUNC_HELD).l                   | [FUNC] held?
        bne     .Lfs_snap
        add.l   %d1,%d0                         | normal 1-step turn through all 18 divisions
        rts
.Lfs_snap:
        lea     pw_even_snaps(%pc),%a0
        tst.l   %d1
        blt     .Lfs_down
        move.l  #8,%a1
.Lfs_up_lp:
        mvz.b   (%a0)+,%d1
        cmp.l   %d0,%d1
        bgt     .Lfs_take
        subq.l  #1,%a1
        move.l  %a1,%d1
        bgt     .Lfs_up_lp
        moveq   #17,%d0                         | clamp at 1/128
        rts
.Lfs_down:
        addq.l  #8,%a0
        move.l  #8,%a1
.Lfs_dn_lp:
        mvz.b   -(%a0),%d1
        cmp.l   %d0,%d1
        blt     .Lfs_take
        subq.l  #1,%a1
        move.l  %a1,%d1
        bgt     .Lfs_dn_lp
        moveq   #1,%d0                          | clamp at 1/1
        rts
.Lfs_take:
        move.l  %d1,%d0
.Lfs_done:
        rts

| ---- Detour 1 at 0x400040d6 (16 bytes) ----
pw_rate_skip:
        move.l  52(%sp),%d1                     | track 0..7
        cmp.l   #7,%d1
        bhi     .Lrs_stock
        move.l  #VOICE_STRIDE,%d0
        mulu.l  %d0,%d1
        lea     (VOICES_BASE).l,%a0
        mvz.b   20(%a0,%d1.l),%d0
        cmp.l   #4,%d0                          | Pickup?
        beq     .Lrs_bypass
.Lrs_stock:
        mvz.b   27(%fp),%d1
        bne     .Lrs_bypass
        mvz.w   6(%fp),%d1
        cmp.l   #0x7f00,%d1
        bge     .Lrs_bypass
        jmp     (RET_40E6).l
.Lrs_bypass:
        jmp     (RET_4100).l

| ---- Detour 2 at 0x40006378 (12 bytes) ----
pw_len_skip:
        moveq   #1,%d2
        jmp     (RET_6384).l

| ---- Detour 3 at 0x40007ed8 (12 bytes) ----
| In 0x40007960: %a2 = voice, %fp@(-72) = rec_base.
pw_window:
        mvz.b   20(%a2),%d0                     | machine type
        cmp.l   #4,%d0                          | PICKUP?
        bne     .Lpw_exit
        move.l  4(%a2),%a0                      | sample/buffer descriptor
        move.l  %a0,%d0
        beq     .Lpw_exit
        move.l  16(%a0),%d0                     | d0 = END (total recorded frames)
        cmp.l   #64,%d0
        blt     .Lpw_exit
        tst.b   2(%a2)                          | overdubbing (0xff)? restore full [0, END)
        bne.s   .Lpw_full

        move.l  -72(%fp),%a1                    | rec_base
        mvz.b   4(%a1),%d1                      | DIV integer value (0..17)
        cmp.l   #1,%d1                          | DIV 0 or 1 = 1/1 (stock LEN=1 compatible!)
        bgt     .Lpw_div
.Lpw_full:
        | Restore full loop [0, END) on DIV=1/1 or Overdub so SHFT>0 never leaves start stuck!
        clr.l   40(%a2)
        move.l  %d0,44(%a2)
        clr.l   48(%a2)
        move.l  %d0,52(%a2)
        clr.l   56(%a2)
        move.l  %d0,60(%a2)
        bra     .Lpw_exit
.Lpw_div:
        cmp.l   #17,%d1
        ble     1f
        moveq   #17,%d1
1:      lea     -16(%sp),%sp
        movem.l %d2-%d5,(%sp)

        | d2 = END; win_len = (END * num[div]) / den[div]
        move.l  %d0,%d2
        move.l  %d0,%d3
        lea     pw_div_den(%pc),%a0
        mvz.b   0(%a0,%d1.l),%d4                | den
        lea     pw_div_num(%pc),%a0
        mvz.b   0(%a0,%d1.l),%d0                | num
        mulu.l  %d0,%d3                         | END * num
        divu.l  %d4,%d3                         | d3 = win_len
        cmp.l   #64,%d3
        bge     2f
        moveq   #64,%d3
2:      cmp.l   %d2,%d3
        ble     3f
        move.l  %d2,%d3
3:      | max_shift = END - win_len -> d4
        move.l  %d2,%d4
        sub.l   %d3,%d4
        | shft = u8 at rec_base + 6 (0..127) -> d5
        mvz.b   6(%a1),%d5
        cmp.l   #127,%d5
        ble     4f
        moveq   #127,%d5
4:      | win_start = (max_shift * shft) / 127 -> d4
        mulu.l  %d5,%d4
        moveq   #127,%d0
        divu.l  %d0,%d4                         | d4 = win_start
        move.l  %d4,%d5
        add.l   %d3,%d5                         | d5 = win_end = win_start + win_len
        cmp.l   %d2,%d5
        ble     5f
        move.l  %d2,%d5
5:      | Write active + next + rev loop bounds
        move.l  %d4,40(%a2)                     | rev start
        move.l  %d5,44(%a2)                     | rev end
        move.l  %d4,48(%a2)                     | active start
        move.l  %d5,52(%a2)                     | active end
        move.l  %d4,56(%a2)                     | next start
        move.l  %d5,60(%a2)                     | next end

        | Clamp playhead voice@(68) into [win_start, win_end - 1]
        move.l  68(%a2),%d0
        cmp.l   %d4,%d0
        blt     .Lpw_clamp_lo
        cmp.l   %d5,%d0
        blt     .Lpw_restore
.Lpw_clamp_lo:
        move.l  %d4,64(%a2)
        move.l  %d4,68(%a2)
        move.l  %d4,72(%a2)
        move.l  %d4,76(%a2)

.Lpw_restore:
        movem.l (%sp),%d2-%d5
        lea     16(%sp),%sp

.Lpw_exit:
        move.l  (REC_BANKS_MASK).l,%d1
        tst.b   24(%a2)
        bne     .Lpw_7f02
        jmp     (RET_7EE4).l
.Lpw_7f02:
        jmp     (RET_7F02).l

        .balign 4
pw_even_snaps:
        .byte   1, 5, 8, 12, 14, 15, 16, 17
pw_div_num:
        .byte   1, 1, 3, 2, 5, 1, 3, 1, 1, 3, 1, 1, 1, 1, 1, 1, 1, 1
pw_div_den:
        .byte   1, 1, 4, 3, 8, 2, 8, 3, 4, 16, 5, 6, 8, 12, 16, 32, 64, 128

| Fixed 6-byte NUL-padded strings (ZERO trailing spaces for clean Octatrack center alignment)
pw_div_strs:
        .ascii  "1/1\0\0\0"
        .ascii  "1/1\0\0\0"
        .ascii  "3/4\0\0\0"
        .ascii  "2/3\0\0\0"
        .ascii  "5/8\0\0\0"
        .ascii  "1/2\0\0\0"
        .ascii  "3/8\0\0\0"
        .ascii  "1/3\0\0\0"
        .ascii  "1/4\0\0\0"
        .ascii  "3/16\0\0"
        .ascii  "1/5\0\0\0"
        .ascii  "1/6\0\0\0"
        .ascii  "1/8\0\0\0"
        .ascii  "1/12\0\0"
        .ascii  "1/16\0\0"
        .ascii  "1/32\0\0"
        .ascii  "1/64\0\0"
        .ascii  "1/128\0"
