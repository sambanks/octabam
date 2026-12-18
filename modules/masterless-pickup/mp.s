| MASTERLESS PICKUP -- 8 independent Pickup machines without overwriting Master Tempo.
|
| Four ColdFire detours, all gated live on BRAIN > SETTINGS > MASTERLESS PICKUP > ENABLED:
|   1. mp_rec_finish  (0x40095f22): on Pickup record-stop (d3 == 0), routes to stock's
|      0x40095f4c path (0x40099090(slot, TEMPOx24, len)) so slot->tempo is stamped with
|      current Master Tempo (preventing TSTR warp and P%d DUB ABORTED at 0x40006ca0),
|      and clears d4 so the tail jmp 0x4009c708 (set_tempo) at 0x40095f80 is skipped.
|      Normal Flex/Track recorders (d3 != 0) execute stock untouched.
|   2. mp_resume      (0x4000527e): skips jsr 0x4009c708 (set_tempo) in Pickup resume
|      (0x40005214), leaving the pushed argument on stack for lea %sp@(20),%sp at 0x400052c4.
|   3. mp_play_start  (0x4000f7c4): skips crowning a Master Pickup (0x400d7c4c / 0x461054f0)
|      and skips Slave playhead snapping, preserving %a0 (the track's own start position)
|      and clearing any stale Master Pickup state if toggled on live.
|   4. mp_recrown     (0x400067f2): prevents re-crowning a new Master Pickup when another
|      track stops/changes, jumping to stock's clear path at 0x400067d8.
|
| When ENABLED == 0, every hook executes the exact displaced stock instruction and returns.

        .include "remix.inc"            | get_on (BRAIN setting)

        .equ    F_SET_TEMPO,    0x4009c708
        .equ    MASTER_TRK,     0x400d7c4c
        .equ    MASTER_LEN,     0x461054f0

        .text
        .global mp_rec_finish, mp_resume, mp_play_start, mp_recrown

| Site 1: 0x40095f22 (displaced: cmpi.l #31129,%d0 [0c80 0000 7999])
| Entry: d0=length_samples, d2=clamped_len, d3=is_not_pickup (0=Pickup), d4=sync_master, a2=slot
| Scratch: d1 is dead after 0x40095f1c.
mp_rec_finish:
        tst.l   %d3                     | 0 = Pickup machine, non-zero = Flex/Track recorder
        bne.s   1f
        get_on  %d1
        tst.l   %d1
        beq.s   1f
        clr.l   %d4                     | suppress tail jmp set_tempo at 0x40095f80
        jmp     (0x40095f4c).l          | stamp slot->tempo = TEMPOx24 via stock 0x40099090
1:      cmpi.l  #31129,%d0
        jmp     (0x40095f28).l

| Site 2: 0x4000527e (displaced: jsr 0x4009c708 [4eb9 4009 c708])
| Entry: slot->tempo already pushed on stack; d0 is dead.
mp_resume:
        get_on  %d0
        tst.l   %d0
        bne.s   1f
        jsr     (F_SET_TEMPO).l
1:      jmp     (0x40005284).l

| Site 3: 0x4000f7c4 (displaced: move.l 0x400d7c4c,%d1 [2239 400d 7c4c])
| Entry: %a0 already holds track's own start position (0 fwd, len rev); d1 is scratch.
mp_play_start:
        get_on  %d1
        tst.l   %d1
        bne.s   1f
        move.l  (MASTER_TRK).l,%d1
        jmp     (0x4000f7ca).l
1:      moveq   #-1,%d1
        move.l  %d1,(MASTER_TRK).l
        clr.l   (MASTER_LEN).l
        jmp     (0x4000f820).l

| Site 4: 0x400067f2 (displaced: move.l %d1,0x400d7c4c [23c1 400d 7c4c])
| Entry: d1=candidate new master track; d0 is dead at 0x400067f8.
mp_recrown:
        get_on  %d0
        tst.l   %d0
        bne.s   1f
        move.l  %d1,(MASTER_TRK).l
        jmp     (0x400067f8).l
1:      jmp     (0x400067d8).l
