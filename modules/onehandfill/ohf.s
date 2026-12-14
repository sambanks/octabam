| ohf.s -- ONEHANDFILL: PAGE alone holds FILL, as UP + PAGE does.
|
| A detour at 0x40050002 in stock's PAGE handler 0x4004ffc4 (key, pressed),
| in place of `move.l 0x46c7ddb6,%d2` (UP held), resuming at 0x40050008
| (`move.l 0x46c7dbee,%d4`, DOWN held). d3 = pressed (1) or released (0);
| d0, d1 and a0 are free here (0x4005000e loads d0 before its use).
|
| d2 is stock's UP word, unless every one of these holds:
|   UP (0x46c7ddb6) and DOWN (0x46c7dbee) not held: their combos stay stock's;
|   GRID RECORDING off (0x460d1736 = 0): there PAGE changes the page;
|   FUNC not held (key 0x2d: row 5, bit 5 of the held keys 0x46100b18);
|   the trig mode (0x460d16f0) TRACKS (0) or QUICK MUTE (4): the modes in
|   which PAGE alone does nothing (0x4004fd74 returns at 0x4004ffba);
| and then d2 = 1 for the press, which takes stock's UP + PAGE path (FILL on,
| 0x460d1a8c = 1), and for that press's own release (FILL off). ohf_own
| remembers that the press was taken, so a release whose press was stock's
| stays stock's whatever was let go in between.

        .text
        .global ohf_up, ohf_own

        .set    UP_HELD,   0x46c7ddb6
        .set    DOWN_HELD, 0x46c7dbee
        .set    GRID,      0x460d1736
        .set    TMODE,     0x460d16f0   | trig mode: 0 TRACKS .. 5 DELAY CONTROL
        .set    KROWS,     0x46100b18   | held keys: code = row * 8 + bit
        .set    RESUME,    0x40050008

ohf_up:
        tst.l   %d3
        bne.s   1f
        move.l  ohf_own,%d0             | a release: was its press taken?
        clr.l   ohf_own
        tst.l   %d0
        beq.s   8f
1:      move.l  UP_HELD,%d2
        bne.s   9f                      | UP held: stock's UP + PAGE
        tst.l   DOWN_HELD
        bne.s   9f                      | DOWN held: stock's DOWN combos
        tst.l   GRID
        bne.s   9f                      | GRID RECORDING: stock's page change
        mvz.b   KROWS+5,%d0
        btst    #5,%d0
        bne.s   9f                      | FUNC held: stock's
        move.l  TMODE,%d0
        beq.s   2f                      | TRACKS
        moveq   #1,%d1
        cmp.l   %d1,%d0
        beq.s   2f                      | CHROMATIC
        moveq   #4,%d1
        cmp.l   %d1,%d0
        bne.s   9f                      | a mode whose PAGE pages: stock's
2:      moveq   #1,%d2                  | read as UP + PAGE
        tst.l   %d3
        beq.s   9f
        move.l  %d2,ohf_own             | the press is taken; its release follows
        bra.s   9f
8:      move.l  UP_HELD,%d2             | a release whose press was stock's
9:      jmp     RESUME

        .data
        .balign 4
ohf_own:        .long   0               | the held PAGE press was taken (read before written: .data)
