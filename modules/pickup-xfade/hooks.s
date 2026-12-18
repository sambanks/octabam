| PICKUP XFADE -- ColdFire detour trampolines into 0x400068e4 (the per-track
| audio recorder routine) and the build-resolved ARENA_BASE word.
|
| Sites (all inside 0x400068e4):
|   0x400069cc (6 B) pxf_arm_stub       Recording start (rec+2: 1 -> 2, all machines)
|   0x40006b98 (6 B) pxf_idle_stub      Idle recorder path: post-roll stream
|   0x40006f90 (6 B) pxf_clamp_stub     Mid-frame initial-take END clamp
|   0x400070da (6 B) pxf_odub_wrap_stub Initial take wrapping into overdub
|   0x400078c4 (6 B) pxf_frame_stub     Overdub punch-in 256-sample taper
|   0x40007918 (8 B) pxf_end_stub       Pickup recording stop (0x40005e48)

        .section .rodata
        .balign 4
        .globl  pxf_arena_base
pxf_arena_base:
        .long   ARENA_BASE

        .text
        .balign 4
        .globl  pxf_arm_stub, pxf_idle_stub, pxf_clamp_stub
        .globl  pxf_odub_wrap_stub, pxf_frame_stub, pxf_end_stub
        .globl  pxf_any_active, pxf_any_punch_in, pxf_tracks
        .globl  pxf_seam_guard

| 0x400069cc: reached on every recording start (rec+2: 1 -> 2, all machines;
| leaves 0x400069b6 master-Pickup write untouched). %a2 = newly-armed 84-byte
| rec state, 136(%sp) = track, 140(%sp) = rec_page, %d0 = live LIMIT word.
pxf_arm_stub:
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        move.l  156(%sp),-(%sp)         | rec_page (140 + 16)
        move.l  %a2,-(%sp)              | rec
        move.l  160(%sp),-(%sp)         | track    (136 + 24)
        jsr     pxf_on_start
        lea     12(%sp),%sp
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        lea     0x46c7fe24,%a0          | displaced
        jmp     0x400069d2

| 0x40006b98: recorder idle early exit (2(%fp) == 0).
| Fast-exits in 2 instructions whenever no Pickup track is streaming post-roll.
pxf_idle_stub:
        tst.b   pxf_any_active
        beq.s   .Lidle_exit
        move.l  48(%sp),%d0             | count = sub_end - sub_start
        ble.s   .Lidle_exit
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        move.l  %d0,-(%sp)              | count
        move.l  164(%sp),-(%sp)         | sub_start (144 + 20)
        move.l  160(%sp),-(%sp)         | track     (136 + 24)
        jsr     pxf_on_idle
        lea     12(%sp),%sp
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
.Lidle_exit:
        moveq   #-1,%d0                 | displaced
        jmp     0x40007954              | displaced

| 0x40006f90: mid-frame initial-take END clamp for Pickup tracks ending into PLAY.
| Prevents stock from clearing 12(%fp) mid-call and zeroing the last 1..15 samples
| before END when END is not a multiple of 16.
pxf_clamp_stub:
        tst.l   128(%sp)                | displaced: is_pickup
        beq.s   .Lclamp_non_pickup
        tst.b   3(%fp)                  | initial take active?
        beq.s   .Lclamp_pickup_go
        tst.b   4(%fp)                  | ending into PLAY (not overdub)?
        beq.s   .Lclamp_pickup_go
        move.l  32(%fp),%d0             | END
        ble.s   .Lclamp_pickup_go
        move.l  24(%fp),%d1             | write_pos
        cmp.l   %d0,%d1
        bge.s   .Lclamp_pickup_go
        sub.l   %d1,%d0                 | rem = END - write_pos
        cmp.l   48(%sp),%d0
        bge.s   .Lclamp_pickup_go
        move.l  %d0,48(%sp)             | clamp count = END - write_pos
.Lclamp_pickup_go:
        jmp     0x40006fb0              | displaced bne target
.Lclamp_non_pickup:
        jmp     0x40006f96

| 0x400070da: reached ONLY on Pickup when an initial take wraps END -> 0
| directly into OVERDUB (4(%fp) == 0). Fades in existing buf[0..N-1] by alpha_k
| right before 0x400072de unpacks buf[0..15] for overdub mixing.
pxf_odub_wrap_stub:
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        move.b  (%fp),%d0
        move.b  1(%fp),%d1
        eor.l   %d1,%d0
        andi.l  #0xff,%d0               | dir_rev = (rec[0] ^ rec[1]) != 0
        move.l  %d0,-(%sp)              | dir_rev
        move.l  %d4,-(%sp)              | end_frames = %d4
        move.l  160(%sp),-(%sp)         | track (136 + 24)
        jsr     pxf_on_odub_wrap
        lea     12(%sp),%sp
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        moveq   #2,%d2                  | displaced
        move.b  %d2,11(%fp)             | displaced
        jmp     0x400070e0

| 0x400078c4: right after arena pack loop 0x40007826..0x400078ae.
| Applies the 256-sample raised-cosine punch-in taper on overdub start (FIN == 0),
| and runs before the 128(%sp) branch so UI_PART edits or machine changes still
| execute pxf_on_punch_in_frame's playing-Part check / invalidation.
pxf_frame_stub:
        tst.b   pxf_any_punch_in
        beq.s   .Lframe_done
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        pea     100(%sp)                | &segs[0] (84 + 16)
        move.l  88(%sp),-(%sp)          | nsegs    (68 + 20)
        move.l  160(%sp),-(%sp)         | track    (136 + 24)
        jsr     pxf_on_punch_in_frame
        lea     12(%sp),%sp
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
.Lframe_done:
        movea.l 128(%sp),%a1            | displaced
        tst.l   %a1                     | displaced
        beq.s   .Lframe_non_pickup
        jmp     0x400078cc              | past 0x400078ca's beq.s 0x40007920
.Lframe_non_pickup:
        jmp     0x40007920

| 0x40007918 (8 B): Pickup recording stop (`jsr 0x40005e48 ; lea 16(%sp),%sp`).
| On entry: (%sp)=track, 4(%sp)=end_or_pos, 8(%sp)=-1, 12(%sp)=0,
| 64(%sp)=count, 156(%sp)=rec_page, 164(%sp)=sub_end, %fp=active rec
| (24(%fp)=write_pos before 0x40005e48 clears it, 0(%fp)^1(%fp)=dir_rev,
| 12(%fp)=0 when 0x40006be2 muted this stop frame's live input).
pxf_end_stub:
        lea     -12(%sp),%sp
        movem.l %d2-%d4,(%sp)
        move.l  24(%fp),%d2             | stop_wpos before 0x40005e48 clears 24(%fp)
        move.b  (%fp),%d3
        move.b  1(%fp),%d0
        eor.l   %d0,%d3
        andi.l  #0xff,%d3               | dir_rev = (rec[0] ^ rec[1]) != 0
        moveq   #0,%d4
        tst.l   12(%fp)                 | did 0x40006be2 zero src_mask this frame?
        bne.s   .Lend_have_mc
        move.l  76(%sp),%d4             | muted_cnt = count (64 + 12)
.Lend_have_mc:
        move.l  24(%sp),-(%sp)          | arg3 = 0
        move.l  24(%sp),-(%sp)          | arg2 = -1
        move.l  24(%sp),-(%sp)          | arg1 = end_or_pos
        move.l  24(%sp),-(%sp)          | arg0 = track
        jsr     0x40005e48              | displaced stock stop helper
        lea     16(%sp),%sp
        move.l  %d4,-(%sp)              | muted_cnt
        move.l  180(%sp),-(%sp)         | sub_end  (164 + 16)
        move.l  176(%sp),-(%sp)         | rec_page (156 + 20)
        move.l  %d3,-(%sp)              | dir_rev
        move.l  %d2,-(%sp)              | stop_wpos
        move.l  32(%sp),-(%sp)          | track    (0 + 12 + 20)
        jsr     pxf_on_stop
        lea     24(%sp),%sp
        movem.l (%sp),%d2-%d4
        lea     28(%sp),%sp             | pop saved %d2-%d4 (12) + stock args (16)
        jmp     0x40007920
