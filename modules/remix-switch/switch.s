| REMIX SWITCH, the switcher -- a CONTROL row that boots an OS image from the
| card without writing the flash.
|
|   MAIN MENU > CONTROL > REMIX SWITCH   (a seventh row, after METRONOME)
|
| [YES] on the row lists the card root's `.RMX` files (the stock directory
| scan OS UPGRADE uses for `.BIN`, 0x4007f598) and offers the first in the
| stock confirm dialog (0x4006d57c, OS UPGRADE's): YES boots it, NO offers
| the next. YES stops playback exactly as OS UPGRADE's does (0x40063660)
| and defers the load to the UI task through the same queue; the load
| runs OS UPGRADE's pre-flash sequence (stop, sync the project, wait for
| the card to go idle: 0x40080444..0x40080480), reads the file into the
| stage, writes the mailbox and resets the unit the way OS UPGRADE does
| after it flashes (interrupts masked, the panel queue flushed, spin:
| 0x4007fe6c..0x4007fe7c). The chainloader (chain.s) takes it from there.
|
| An `.RMX` is the raw image the bootstrap would depack to 0x40000400:
| `out/mainos_bus.bin` of any build, or the stock MAIN OS itself
| (`make rmx`). It is checked here before anything is stopped for good:
| the OS entry's first instruction, a length that fits the stage, and the
| bootstrap version word equal to NOR's.
|
| The reset: stock never resets itself after OS UPGRADE (its last screen
| is "UPGRADE DONE / PLEASE REBOOT!", then it spins until a power-cycle),
| so this requests a soft reset through the reset controller (RCR
| SOFTRST, 0xfc0a0000 bit 7, MCF54455 RM). MEASURED on an MKII, 29 Sep
| 2026 (build 1): a bare soft reset brings the bootstrap back, and the
| boot then hangs on the OCTABAM screen with the keys dimmer than at
| power-on. The panel controller is not reset with the ColdFire, and the
| bootstrap's first exchange (0x128: send `60 00`, then block with no
| timeout until the panel reports key rows 0x25..0x27) never completes.
| So the panel is first sent `60 02`, the command the OS's own MKII
| loader handshake (0x4001f4dc) opens with at every boot, which puts it in
| its start-up state; the bootstrap's `60 00` then finds it as a power-on
| does. (INFERRED: that build-1 hang was later found to be the DSP, so
| whether `60 02` is needed is not measured.) Sent on both models, so an
| MKI takes the path the MKII hardware runs: the bootstrap is one for both
| and opens every power-on with `60 00`, so an MKI's panel probably takes
| the same pair; an unknown command would leave it as sending nothing does.

        .include "remix.inc"

        .set    DIRSCAN,   0x4007f598   | (dir, table, ext, 0, 0) -> count; OS UPGRADE's
        .set    SCAN_STATE, 0x460e76ac  | its name pool (64 KB) and its cache, to 0x460f77ff
        .set    SCAN_STATE_LEN, 0x10154
        .set    SCAN_MAX,  1024         | its table's capacity (0x4007f35e), 12-byte records {name*, is_dir, -}
        .set    DIALOG,    0x4006d57c   | (title, nlines, lines*, 3, callback(answer: 0 = YES))
        .set    MESSAGE,   0x4005a2b8   | (text, 0x60): the popup OS UPGRADE reports errors with
        .set    DEFER,     0x40000c3c   | (queue, record {byte 21, long fn}): run fn in the UI task
        .set    UIQUEUE,   0x460d17ce
        .set    PLAYING,   0x400448dc
        .set    FS_OPEN,   0x46c8242a   | FS vtable slots (docs/firmware/STORAGE.md)
        .set    FS_CLOSE,  0x46c82422
        .set    FS_SIZE,   0x46c8241e
        .set    FS_READ,   0x46c82426   | (fd, buf, sectors)
        .set    STR_R,     0x400b3289   | "r"
        .set    NOOP,      0x400648f8   | stock's shared row action, `rts` (docs/firmware/MAINMENU.md section 3)
        .set    STR_IOERR, 0x400b767e   | "IO ERROR"
        .set    STR_NOTOS, 0x400b7694   | "NOT A VALID OS FILE"
        .set    STR_WAIT,  0x400b68c2   | "WAIT"
        .set    STR_PLAY1, 0x400b5815   | "PLAYBACK WILL BE"
        .set    OS_FIRST,  0x4fefffe4   | the entry's `lea (-28,%sp),%sp`
        .set    UART1_FLUSH, 0x40010a4c
        .set    RCR,       0xfc0a0000
        .set    UART1_USR, 0xfc064004   | the panel link: bit 3 = TXEMP (the bootstrap's putc, 0x20)
        .set    UART1_UTB, 0xfc06400c
        .set    HI08_CVR,  0x20000004   | the host command register: bit 7 HC, bits 6..0 the vector / 2
        .set    HI08_ISR,  0x20000008   | the host-side status: bit 0 RXDF (the upload's own poll)
        .set    HI08_RXL,  0x2000001c   | RXM:RXL; reading it takes the word (0x40001ce0)
        .set    DSP_SELECT, 0xfc0a400c  | which core's host port the window shows (0, 1): the upload's own
        .set    PING,      0x800000e0   | the frame's half index, written by the frame interrupt (0x4000ab02) from the DSP's word
        .set    CHAIN_STEP, 0x46104d3e  | the transfer chain's step: the frame interrupt clears it (0x4000ac32), step 6 leaves 7
        .set    CHAIN_DONE, 7
        .set    DTCN3,     0xfc07c00c   | DMA timer 3's count, 132 MHz (stock's boot logo times on it)
        .set    T_ALIVE,   2640000      | 20 ms: about 55 frames
        .set    T_FRAME,   52800        | 400 us: a frame (362.8 us) and some
        .set    T_LAST,    5280         | 40 us: step 6's transfer lands
        .set    PARK_HC,   0x008f       | HC | $0f: vector P:$1e, dsp_park.asm's osw_dsp
                                        | (was $12/P:$24 until the park moved
                                        | into the dead vector run, 29 Sep 2026)
        .set    NMAX, 96                | .RMX files listed (brain_rmx_rows: NMAX + 4 rows, modules/brain/manifest.py)
        .set    NLEN, 24                | bytes kept of each name

        .text

| ---- MAIN MENU > BRAIN > REMIXES ------------------------------------------
| BRAIN's REMIXES sub-list (brain_rmx_rows) holds the
| rows buildrows writes; brain_rmx_n counts them. Until 8 Oct 2026 this was
| a fifth root category of its own, OS (PR #542), then rows in BRAIN's pane.
str_self:
        OSW_SELF                        | remix.inc: this image's own name (`<REMIX> <BUILD>`)
str_flash:
        .asciz  "FLASHED"
str_empty:
        .byte   0
str_unknown:
        .asciz  "?"
str_title:
        .asciz  "REMIX SWITCH"
str_ext:
        .asciz  "RMX"
str_osdir:
        .asciz  "/BRAIN/REMIXES"         | where the images are: the scan's directory
str_ospath:
        .asciz  "/BRAIN/REMIXES/"        | and the load's path prefix
str_none:
        .asciz  "NO REMIX FILES"
str_boot:
        .asciz  "SWITCH TO "
str_q:
        .asciz  "?"
str_stops:
        .asciz  "PLAYBACK WILL STOP"
str_home:
        .asciz  "REMEMBER AFTER REBOOT"
str_saveerr:
        .asciz  "REMIX CHOICE NOT SAVED"
str_flashed:
        .asciz  "FLASHED"
str_hash:
        .asciz  "LAST SWITCH: HASH ERROR"
str_bver:
        .asciz  "LAST SWITCH: BOOTSTRAP"
str_size:
        .asciz  "LAST SWITCH: TOO BIG"
str_hung:
        .asciz  "LAST SWITCH: HUNG"
str_bootver:
        .asciz  "OTHER BOOTSTRAP VERSION"
str_dsp:
        .asciz  "DSP STOPPED: REBOOT"
str_lastdsp:
        .asciz  "LAST SWITCH: DSP STOP"
str_lastread:
        .asciz  "LAST SWITCH: CARD READ"
        .align  2

| ---- the list, rebuilt each time MAIN MENU opens -----------------------------
| Detour at 0x40064c32: the opener's "no menu window yet" path, before the
| window is created and the list drawn. The scan is the stock one OS
| UPGRADE uses for `/*.BIN` (0x4007f598), from the UI task as a row
| action's is; stock's own file browsers read the card during playback.
| Replays `move.l (0x400cbf6c).l,-(%sp)`.
        .global osw_menu
osw_menu:
        lea     (-60,%sp),%sp
        movem.l %d0-%d7/%a0-%a6,(%sp)
        | the scan calls through the file system's vector table
        | (0x46c8240e, FS_OPEN): with it not yet set up -- a warm harness
        | that opens the menu with no card behind it (emu_bringup,
        | verify_hidden) -- keep the last list rather than jump through 0
        tst.l   (0x46c8240e).l
        beq.s   1f
        tst.l   (FS_OPEN).l
        beq.s   1f
        bsr.w   osw_scan
1:      jsr     brain_menu_top          | BRAIN's pane opens at its top level
        movem.l (%sp),%d0-%d7/%a0-%a6
        lea     (60,%sp),%sp
        move.l  (0x400cbf6c).l,-(%sp)
        jmp     (0x40064c38).l

| osw_scan: names[] = the .RMX files in /BRAIN/REMIXES, sorted; then
| buildrows
        .global osw_scan
osw_scan:
        lea     (-12,%sp),%sp
        movem.l %d2-%d3/%a2,(%sp)
        | BORROW THE SCAN'S STATE AND GIVE IT BACK. The stock dir scan keeps
        | every listing's names in ONE global 64 KB pool (0x460e76ac) and its
        | last directory, extension and count in a cache after it (0x460f76ac..
        | 0x460f77ff); the project, set and sample browsers list through the
        | same scan (0x4006a4c0, 0x4006aee8, 0x4006465a) and keep pointing into
        | that pool. OS UPGRADE, the only other root scan, reboots after it;
        | this runs at every MAIN MENU opening, so it saves the pool and the
        | cache first, lists into its own table, and puts both back byte for
        | byte. Build 15 on the unit listed through the browsers' table and
        | pool and threw VEC:04 (PC 0x2007e788) on a later file load
        | (29 Sep 2026; the port did not reproduce it).
        lea     (SCAN_STATE).l,%a0
        lea     osw_save,%a1
        move.l  #SCAN_STATE_LEN/4,%d0
1:      move.l  (%a0)+,(%a1)+
        subq.l  #1,%d0
        bne.s   1b
        clr.l   -(%sp)
        clr.l   -(%sp)
        pea     str_ext
        pea     osw_tab
        pea     str_osdir
        jsr     (DIRSCAN).l
        lea     (20,%sp),%sp
        | keep the files, drop the directories
        lea     osw_tab,%a2
        moveq   #0,%d2                  | files kept
        move.l  %d0,%d3
        ble.s   2f
1:      tst.l   (4,%a2)
        bne.s   3f
        cmpi.l  #NMAX,%d2
        bcc.s   3f
        move.l  %d2,%d0
        mulu.w  #NLEN,%d0
        lea     names,%a0
        add.l   %d0,%a0
        move.l  (%a2),-(%sp)
        move.l  %a0,-(%sp)
        bsr.w   strcpy24
        addq.l  #8,%sp
        addq.l  #1,%d2
3:      lea     (12,%a2),%a2
        subq.l  #1,%d3
        bne.s   1b
2:      move.l  %d2,count
        | the names are ours now: the scan's state back as it was
        lea     osw_save,%a0
        lea     (SCAN_STATE).l,%a1
        move.l  #SCAN_STATE_LEN/4,%d0
3:      move.l  (%a0)+,(%a1)+
        subq.l  #1,%d0
        bne.s   3b
        bsr.w   sortnames
        bsr.w   buildrows
        movem.l (%sp),%d2-%d3/%a2
        lea     (12,%sp),%sp
        rts

| sortnames: names[0..count) in ascending byte order (count <= NMAX: a
| bubble sort, NLEN-byte swaps through `tmp`)
sortnames:
        lea     (-20,%sp),%sp
        movem.l %d2-%d4/%a2-%a3,(%sp)
        move.l  count,%d4
1:      subq.l  #1,%d4
        ble.s   9f
        moveq   #0,%d2                  | i
        lea     names,%a2
2:      cmp.l   %d4,%d2
        bcc.s   1b
        lea     (NLEN,%a2),%a3
        | compare names[i] (a2) with names[i+1] (a3)
        move.l  %a2,%a0
        move.l  %a3,%a1
3:      move.b  (%a0)+,%d0
        move.b  (%a1)+,%d1
        cmp.b   %d1,%d0
        bhi.s   4f                      | out of order: swap
        bcs.s   5f
        tst.b   %d0
        bne.s   3b
        bra.s   5f
4:      moveq   #NLEN-1,%d3
        move.l  %a2,%a0
        move.l  %a3,%a1
6:      move.b  (%a0),%d0
        move.b  (%a1),%d1
        move.b  %d1,(%a0)+
        move.b  %d0,(%a1)+
        subq.l  #1,%d3
        bpl.s   6b
5:      move.l  %a3,%a2
        addq.l  #1,%d2
        bra.s   2b
9:      movem.l (%sp),%d2-%d4/%a2-%a3
        lea     (20,%sp),%sp
        rts

| buildrows: REMIXES' rows (brain_rmx_rows), and their count
| (brain_rmx_n). A row per file, sorted, labelled with
| its name without .RMX (or one NO REMIX FILES row); after a switch a
| FLASHED separator in stock's form and the name of the image a power-cycle
| returns to; a failed last switch's reason. Every row
| has an action, the text rows stock's no-op: the cursor skips one
| action-0 row, never two in a row (docs/firmware/MAINMENU.md section 4).
buildrows:
        lea     (-16,%sp),%sp
        movem.l %d2-%d3/%a2-%a3,(%sp)
        lea     brain_rmx_rows,%a2
        | the files
        move.l  count,%d2
        bne.s   3f
        lea     str_none,%a0
        bsr.w   quiet
        moveq   #1,%d2                  | rows so far
        bra.s   5f
3:      moveq   #0,%d1
        lea     names,%a0
        lea     labels,%a1
4:      move.l  %a1,(%a2)+              | label
        clr.l   (%a2)+                  | no window
        move.l  #osw_pick,%d0
        move.l  %d0,(%a2)+              | action
        clr.l   (%a2)+
        clr.l   (%a2)+
        clr.l   (%a2)+
        | label = the name, without .RMX
        move.l  %a0,-(%sp)
        move.l  %a1,-(%sp)
        move.l  %d1,-(%sp)
        move.l  %a0,-(%sp)
        move.l  %a1,-(%sp)
        bsr.w   strcpy24
        addq.l  #8,%sp
        move.l  (4,%sp),%a0
        bsr.w   stripext
        move.l  (%sp)+,%d1
        move.l  (%sp)+,%a1
        move.l  (%sp)+,%a0
        lea     (NLEN,%a0),%a0
        lea     (NLEN,%a1),%a1
        addq.l  #1,%d1
        cmp.l   %d2,%d1
        bcs.s   4b
        | Always offer FLASHED, including after a startup-menu bypass,
        | so a saved choice can be cleared from the installed image.
5:      lea     head1,%a3
        lea     str_flash,%a0
        bsr.w   heading
        lea     str_empty,%a0
        bsr.w   headtailq
        bsr.w   flashname
        bsr.w   quiet
        move.l  #osw_pickhome,%d0
        move.l  %d0,(-16,%a2)           | FLASHED's name is selectable
        addq.l  #2,%d2
        | a failed last switch: its reason. A refusal on this boot first (no
        | reset: the mailbox's status is the boot's), then the gate's.
7:      move.l  last_fail,%d0
        beq.s   3f
        move.l  %d0,%a0
        bra.s   1f
3:      lea     (OSW_MBOX).l,%a1
        move.l  (MB_STATUS,%a1),%d0
        lea     str_hash,%a0
        cmpi.l  #ST_HASH,%d0
        beq.s   1f
        lea     str_bver,%a0
        cmpi.l  #ST_BVER,%d0
        beq.s   1f
        lea     str_hung,%a0
        cmpi.l  #ST_HUNG,%d0
        beq.s   1f
        lea     str_size,%a0
        cmpi.l  #ST_SIZE,%d0
        bne.s   2f
1:      bsr.w   quiet
        addq.l  #1,%d2
2:      move.l  %d2,brain_rmx_n
        clr.l   nhead                   | the files start at row 0
        movem.l (%sp),%d2-%d3/%a2-%a3
        lea     (16,%sp),%sp
        rts

| quiet: a row at (a2)+ with label a0 and stock's no-op action
quiet:
        move.l  %a0,(%a2)+
        clr.l   (%a2)+
        move.l  #NOOP,(%a2)+
        clr.l   (%a2)+
        clr.l   (%a2)+
        clr.l   (%a2)+
        rts

| heading: start the heading at a3 -- one 0x17 glyph, then the text at a0
heading:
        moveq   #0x17,%d0
        move.b  %d0,(%a3)
        clr.b   (1,%a3)
        move.l  %a0,-(%sp)
        move.l  %a3,-(%sp)
        bsr.w   strcat
        addq.l  #8,%sp
        rts

| headtailq: append the name at a0, pad with 0x17 to 22, and emit the row
| with the no-op action
headtailq:
        bsr.s   headtext
        bra.w   quiet
headtext:
        move.l  %a0,-(%sp)
        move.l  %a3,-(%sp)
        bsr.w   strcat
        addq.l  #8,%sp
        move.l  %a3,%a0
        bsr.w   stripext
        move.l  %a3,%a0
        moveq   #22,%d0
        bsr.w   padsep
        move.l  %a3,%a0
        rts

| a0 = the flashed image's name: this image's, unless this boot came from a
| switch (status RUN), then the one the switch carried in the mailbox
flashname:
        lea     str_self,%a0
        lea     (OSW_MBOX).l,%a1
        move.l  (MB_STATUS,%a1),%d0
        cmpi.l  #ST_RUN,%d0
        bne.s   1f
        lea     (OSW_MBOX+MB_FLASH).l,%a0
        tst.b   (%a0)
        bne.s   1f
        lea     str_unknown,%a0
1:      rts

| stripext: cut a trailing ".RMX" (any case) off the string at a0
stripext:
        move.l  %a0,%a1
1:      tst.b   (%a1)+
        bne.s   1b
        subq.l  #1,%a1                  | the NUL
        move.l  %a1,%d0
        sub.l   %a0,%d0
        moveq   #4,%d1
        cmp.l   %d1,%d0
        bcs.s   9f
        lea     (-4,%a1),%a1
        move.b  (%a1),%d1
        cmpi.b  #'.',%d1
        bne.s   9f
        | ".RMX" only: a name of its own may carry a dot (STOCK 1.40C)
        move.b  (1,%a1),%d1
        andi.l  #0xdf,%d1               | upper case
        cmpi.b  #'R',%d1
        bne.s   9f
        move.b  (2,%a1),%d1
        andi.l  #0xdf,%d1
        cmpi.b  #'M',%d1
        bne.s   9f
        move.b  (3,%a1),%d1
        andi.l  #0xdf,%d1
        cmpi.b  #'X',%d1
        bne.s   9f
        clr.b   (%a1)
9:      rts

| padsep: 0x17 after the string at a0 up to d0 characters
padsep:
1:      tst.b   (%a0)
        beq.s   2f
        addq.l  #1,%a0
        subq.l  #1,%d0
        bgt.s   1b
        rts
2:      tst.l   %d0
        ble.s   3f
        moveq   #0x17,%d1
        move.b  %d1,(%a0)+
        subq.l  #1,%d0
        bra.s   2b
3:      clr.b   (%a0)
        rts

| ---- a file picked: the confirm dialog -----------------------------------
| The row action is called with 0 (docs/firmware/MAINMENU.md section 3); the
| file is the list's selection (scroll + cursor) past the headings.
        .global osw_pick
osw_pick:
        lea     (-8,%sp),%sp
        movem.l %d2/%a2,(%sp)
        lea     brain_list,%a0
        move.l  (4,%a0),%d0
        add.l   (8,%a0),%d0
        sub.l   nhead,%d0
        bmi.w   9f
        cmp.l   count,%d0
        bcc.s   9f
        move.l  %d0,idx
        bra.s   pick_dialog

        .global osw_pickhome
osw_pickhome:
        lea     (-8,%sp),%sp
        movem.l %d2/%a2,(%sp)
        moveq   #-1,%d0
        move.l  %d0,idx                 | FLASHED: clear the saved choice
pick_dialog:
        clr.b   osw_once                | the panel's switch is remembered
        | line 1: "BOOT <label>?"
        lea     line1,%a2
        clr.b   (%a2)
        pea     str_boot
        move.l  %a2,-(%sp)
        bsr.w   strcat
        addq.l  #8,%sp
        move.l  idx,%d0
        bmi.s   pick_home_label
        mulu.w  #NLEN,%d0
        lea     labels,%a0
        add.l   %d0,%a0
        bra.s   pick_label
pick_home_label:
        bsr.w   flashname
pick_label:
        move.l  %a0,-(%sp)
        move.l  %a2,-(%sp)
        bsr.w   strcat
        addq.l  #8,%sp
        pea     str_q
        move.l  %a2,-(%sp)
        bsr.w   strcat
        addq.l  #8,%sp
        pea     osw_answer
        pea     (3).w
        pea     lines
        pea     (3).w
        pea     str_title
        jsr     (DIALOG).l
        lea     (20,%sp),%sp
9:      movem.l (%sp),%d2/%a2
        lea     (8,%sp),%sp
        rts

| a0 = names[idx], the file name
curname:
        move.l  idx,%d0
        mulu.w  #NLEN,%d0
        lea     names,%a0
        lea     (%a0,%d0.l),%a0
        rts

| ---- the dialog's answer ----------------------------------------------------
        .global osw_answer
osw_answer:
        tst.l   (4,%sp)
        bne.s   1f
        | YES: OS UPGRADE's own stop (0x40063660), then the load in the UI task
        jsr     (0x400a10c8).l
        pea     (-1).w
        jsr     (0x40008fe4).l
        addq.l  #4,%sp
        | SYNC TO CARD (0x40022cd4(1) posts the engine's sync job)
        pea     (1).w
        jsr     (0x40022cd4).l
        addq.l  #4,%sp
        pea     rec_load
        pea     (UIQUEUE).l
        jsr     (DEFER).l
        clr.l   (%sp)
        pea     (STR_WAIT).l
        jsr     (MESSAGE).l
        lea     (12,%sp),%sp
1:      rts


| ---- the chainloader's body -------------------------------------------------
| Copied to OSW_BODY by osw_load, its length and the sum of its longs in the
| mailbox; the ROM gate (chain.s) runs it after spending the mailbox, with
| a1 = the mailbox and a2 = the gate's resume. Position-independent: it
| runs from the stage page, not from here. It checks the stage and hands
| over, or writes why not and goes back to the gate.
        .align  4
        .global osw_body
osw_body:
        move.l  (MB_LEN,%a1),%d2
        move.l  (MB_HASH,%a1),%d3
        move.l  #OSW_MAGIC,%d0
        eor.l   %d2,%d0
        eor.l   %d3,%d0
        cmp.l   (MB_CHECK,%a1),%d0
        bne.w   b_none
        tst.l   %d2
        beq.w   b_size
        cmpi.l  #OSW_MAXLEN,%d2
        bhi.w   b_size
        cmpi.l  #OS_VEROFF+2,%d2
        bcs.w   b_size
        | The entry of the staged image would compare its bootstrap version
        | with NOR's and, if newer, REPROGRAM THE BOOTSTRAP (0x4000f9b4) --
        | the recovery path. Only a staged image whose version is NOR's own
        | may run.
        lea     (OSW_IMG+OS_VEROFF).l,%a0
        mvz.w   (%a0),%d0
        mvz.w   (NOR_BOOTVER).w,%d1
        cmp.l   %d1,%d0
        bne.w   b_ver
        lea     (OSW_IMG).l,%a0
        move.l  %d2,%d0
        moveq   #0,%d1
b_hash1:
        move.l  %d1,%d4
        lsl.l   #5,%d1
        add.l   %d4,%d1
        moveq   #0,%d4
        move.b  (%a0)+,%d4
        add.l   %d4,%d1
        subq.l  #1,%d0
        bne.s   b_hash1
        cmp.l   %d3,%d1
        bne.w   b_hash
        move.l  #ST_BOOT,%d0
        move.l  %d0,(MB_STATUS,%a1)
        | The hang watchdog, armed only for an image whose gate carries
        | OSW_WDMARK (its boot post disarms it): its 0x40000412 is the
        | detour's `jmp abs.l`, and the long before the target is the mark.
        lea     (OSW_IMG+0x12).l,%a0
        mvz.w   (%a0),%d0
        cmpi.l  #0x4ef9,%d0
        bne.s   b_nowd
        move.l  (2,%a0),%d0             | the gate's address
        subi.l  #OS_ENTRY+4,%d0         | the mark's offset in the image
        bcs.s   b_nowd
        move.l  %d0,%d1
        addq.l  #4,%d1
        cmp.l   %d2,%d1
        bhi.s   b_nowd
        lea     (OSW_IMG).l,%a0
        move.l  (%a0,%d0.l),%d0
        cmpi.l  #OSW_WDMARK,%d0
        bne.s   b_nowd
        move.l  #CWCR_ARM,%d0
        move.w  %d0,(CWCR).l
b_nowd:
        | the stub, out of the way of the copy
        lea     b_stub(%pc),%a0
        lea     (OSW_STUB).l,%a2
        moveq   #(b_stub_end-b_stub)/2,%d0
b_copy:
        move.w  (%a0)+,(%a2)+
        subq.l  #1,%d0
        bne.s   b_copy
        move.l  (OS_ARGCELL).l,%d1      | the bootstrap's argument, read before it is overwritten
        lea     (OSW_IMG).l,%a0
        lea     (OS_ENTRY).l,%a2
        move.l  %d2,%d0
        jmp     (OSW_STUB).l
b_none:
        move.l  #ST_NONE,%d0
        bra.s   1f
b_size:
        move.l  #ST_SIZE,%d0
        bra.s   1f
b_ver:
        move.l  #ST_BVER,%d0
        bra.s   1f
b_hash:
        move.l  #ST_HASH,%d0
1:      move.l  %d0,(MB_STATUS,%a1)
        jmp     (%a2)

| The stub: a0 = stage, a2 = OS_ENTRY, d0 = length, d1 = the argument.
| Caches off and invalidated for the copy, then the bootstrap's own exit
| state, then the entry as the bootstrap calls it (bootstrap 0x2d3c:
| `move.l 0x8000050a,-(%sp) ; jsr 0x40000400`). Position-independent.
        .align  2
b_stub:
        move.l  #CACR_OFF,%d4
        movec   %d4,%cacr
        nop
b_stub1:
        move.l  (%a0)+,(%a2)+
        subq.l  #4,%d0
        bgt.s   b_stub1
        move.l  #CACR_BOOT,%d4
        movec   %d4,%cacr
        nop
        move.l  %d1,-(%sp)
        jsr     (OS_ENTRY).l
b_halt:
        bra.s   b_halt
b_stub_end:
        .align  4
        .global osw_body_end
osw_body_end:

| ---- the load, in the UI task ----------------------------------------------
        .global osw_load
osw_load:
        lea     (-24,%sp),%sp
        movem.l %d2-%d5/%a2-%a3,(%sp)
        tst.l   boot_pending
        bne.w   2f                     | boot: the engine's load is held; nothing to sync
        jsr     (0x4006d4a8).l          | as OS UPGRADE's deferred step (0x4006370c)
        | OS UPGRADE's pre-flash sequence (0x40080444..0x40080480)
        jsr     (0x400a10c8).l
        pea     (-1).w
        jsr     (0x40006820).l
        jsr     (0x40091cdc).l
        addq.l  #4,%sp
1:      pea     (0x46c901b8).l
        jsr     (0x400009dc).l
        addq.l  #4,%sp
        tst.l   %d0
        beq.s   2f
        clr.l   -(%sp)
        pea     (0x2710).w
        jsr     (0x40020c7c).l
        addq.l  #8,%sp
        bra.s   1b
        | "/BRAIN/REMIXES/" + name
2:      clr.l   tries
        tst.l   idx
        bpl.s   load_file
        pea     str_empty
        jsr     brain_remix_save
        addq.l  #4,%sp
        tst.l   %d0
        bne.w   saveerr
        clr.l   (OSW_MBOX+MB_MAGIC).l
        bra.w   osw_reset
load_file:
        lea     path,%a2
        clr.b   (%a2)
        pea     str_ospath
        move.l  %a2,-(%sp)
        bsr.w   strcat_path
        addq.l  #8,%sp
        bsr.w   curname
        move.l  %a0,-(%sp)
        move.l  %a2,-(%sp)
        bsr.w   strcat_path
        addq.l  #8,%sp
        pea     (STR_R).l
        move.l  %a2,-(%sp)
        move.l  (FS_OPEN).l,%a0
        jsr     (%a0)
        addq.l  #8,%sp
        move.l  %d0,%d5                 | fd
        bmi.w   ioerr
        move.l  %d5,-(%sp)
        move.l  (FS_SIZE).l,%a0
        jsr     (%a0)
        addq.l  #4,%sp
        move.l  %d0,%d4                 | length
        cmpi.l  #OS_VEROFF+2,%d4
        bcs.w   notos_close
        cmpi.l  #OSW_MAXLEN,%d4
        bhi.w   notos_close
        | read it, eight sectors at a time as OS UPGRADE does, straight into the stage
        move.l  %d4,%d3
        addi.l  #511,%d3
        moveq   #9,%d0
        lsr.l   %d0,%d3                 | sectors left
        lea     (OSW_IMG).l,%a3
3:      tst.l   %d3
        beq.s   4f
        moveq   #8,%d2
        cmp.l   %d3,%d2
        bls.s   5f
        move.l  %d3,%d2
5:      move.l  %d2,-(%sp)
        move.l  %a3,-(%sp)
        move.l  %d5,-(%sp)
        move.l  (FS_READ).l,%a0
        jsr     (%a0)
        lea     (12,%sp),%sp
        sub.l   %d2,%d3
        moveq   #9,%d1
        lsl.l   %d1,%d2
        | the card's read returns the bytes it read: whole sectors, 0 past
        | the file's end, negative on an error (0x40018e40). The hash below
        | is taken over the stage, so a short read would boot whatever the
        | stage held before; refuse it here.
        cmp.l   %d2,%d0
        bne.w   ioerr_close
        add.l   %d2,%a3
        bra.s   3b
4:      move.l  %d5,-(%sp)
        move.l  (FS_CLOSE).l,%a0
        jsr     (%a0)
        addq.l  #4,%sp
        | is it an OS image, and one this bootstrap may run?
        move.l  (OSW_IMG).l,%d0
        cmpi.l  #OS_FIRST,%d0
        bne.w   notos
        lea     (OSW_IMG+OS_VEROFF).l,%a0
        mvz.w   (%a0),%d0
        mvz.w   (NOR_BOOTVER).w,%d1
        cmp.l   %d1,%d0
        bne.w   bootver
        | The hash below is taken over the stage, so it vouches for whatever
        | the card returned. Read the file again and compare: a read that
        | differs is read again whole, twice, then refused, never booted.
        move.l  %d4,-(%sp)
        bsr.w   verify_read
        addq.l  #4,%sp
        beq.s   9f
        move.l  tries,%d0
        addq.l  #1,%d0
        move.l  %d0,tries
        moveq   #3,%d1
        cmp.l   %d1,%d0
        bcs.w   load_file
        lea     str_lastread,%a0
        move.l  %a0,last_fail
        bra.w   ioerr
9:      move.l  tries,%d0               | re-reads this switch needed, for reading on the unit
        move.b  %d0,(OSW_MBOX+MB_ESCAPE+1).l
        tst.l   boot_pending
        bne.s   load_hash
        tst.b   osw_once                | REMOTE's COMMAND 5: boot it once, keep the saved choice
        bne.s   load_hash
        bsr.w   curname
        move.l  %a0,-(%sp)
        jsr     brain_remix_save
        addq.l  #4,%sp
        tst.l   %d0
        bne.w   saveerr
        | the hash the chainloader checks
load_hash:
        lea     (OSW_IMG).l,%a0
        move.l  %d4,%d0
        moveq   #0,%d1
6:      move.l  %d1,%d2
        lsl.l   #5,%d1
        add.l   %d2,%d1
        moveq   #0,%d2
        move.b  (%a0)+,%d2
        add.l   %d2,%d1
        subq.l  #1,%d0
        bne.s   6b
        | the mailbox, MAGIC last
        lea     (OSW_MBOX).l,%a1
        move.l  %d4,(MB_LEN,%a1)
        move.l  %d1,(MB_HASH,%a1)
        move.l  #OSW_MAGIC,%d0
        eor.l   %d4,%d0
        eor.l   %d1,%d0
        move.l  %d0,(MB_CHECK,%a1)
        bsr.w   curname
        move.l  %a0,-(%sp)
        pea     (OSW_MBOX+MB_NAME).l
        clr.b   (OSW_MBOX+MB_NAME).l
        bsr.w   strcat
        addq.l  #8,%sp
        | the chainloader's body into the stage page, and its sum
        lea     osw_body,%a0
        lea     (OSW_BODY).l,%a2
        move.l  #(osw_body_end-osw_body)/4,%d0
        lea     (OSW_MBOX).l,%a1
        move.l  %d0,(MB_BODYLEN,%a1)
        moveq   #0,%d1
7:      move.l  (%a0)+,%d2
        move.l  %d2,(%a2)+
        add.l   %d2,%d1
        subq.l  #1,%d0
        bne.s   7b
        move.l  %d1,(MB_BODYSUM,%a1)
        | the flashed image's name, for the next image's HOME line: ours
        | after a power-on, carried on when this boot is itself a switch
        move.l  (MB_STATUS,%a1),%d0
        cmpi.l  #ST_RUN,%d0
        beq.s   8f
        lea     str_self,%a0
        lea     (OSW_MBOX+MB_FLASH).l,%a2
        moveq   #15,%d0
6:      move.b  (%a0)+,(%a2)+
        subq.l  #1,%d0
        bne.s   6b
        clr.b   (%a2)
8:      lea     (OSW_MBOX).l,%a1
        move.l  #RS_SPIN,%d0
        move.l  %d0,(MB_RESET,%a1)
        move.l  #OSW_MAGIC,%d0
        move.l  %d0,(MB_MAGIC,%a1)
        .global osw_reset
osw_reset:
        | interrupts off between two frames, or no switch at all when the
        | DSP has stopped (osw_quiesce)
        bsr.w   osw_quiesce
        bne.s   1f
        clr.l   (OSW_MBOX+MB_MAGIC).l   | nothing staged: the next boot is a plain one
        lea     str_lastdsp,%a0         | BRAIN > REMIXES says so until a reboot (the popup is brief)
        move.l  %a0,last_fail
        pea     str_dsp
        bra.w   msg
        | the panel's queue drained (OS UPGRADE's own second step,
        | 0x4007fe78; its first, the mask, is osw_quiesce's)
1:      jsr     (UART1_FLUSH).l
        | both DSP cores into their parked loaders: the soft reset below
        | does not reset the DSP, and the next OS's upload needs a ROM
        bsr.w   osw_park
        lea     (OSW_MBOX).l,%a1
        move.l  %d0,(MB_PARK,%a1)
        .if     TRACE
        | BOOT TRACE's note 13: velocity = the cores that took the park command
        | (bits 1..0) and the words drained from each (bits 3..2 core 0, 5..4 core 1)
        move.l  %d0,%d3
        move.l  #0x90,%d1
        bsr.w   txmidi
        moveq   #13,%d1
        bsr.w   txmidi
        move.l  %d3,%d1
        bsr.w   txmidi
        move.l  #200000,%d2             | let the last byte leave before the reset: TXEMP
3:      move.b  (0xfc060004).l,%d0
        btst    #3,%d0
        bne.s   4f
        subq.l  #1,%d2
        bne.s   3b
4:
        .endif
        | Both models: the panel back to its start-up state, `60 02`, so the
        | bootstrap's `60 00` after the reset gets its key report
        moveq   #0x60,%d1
        bsr.w   putpanel
        moveq   #0x02,%d1
        bsr.w   putpanel
        bsr.w   txempty
        | The USB controller back to its reset state, so the new image's start-up
        | finds it as a power-on does: run bit off, then RST, which clears itself.
        | Without it about one switch in six ended with the new image running
        | and no USB device on the host (FAILURE_MODES.md, 27 Nov 2026).
        move.l  (0xfc0b0140).l,%d0      | USBCMD
        bclr    #0,%d0
        move.l  %d0,(0xfc0b0140).l
        move.l  (0xfc0b0140).l,%d0
        bset    #1,%d0
        move.l  %d0,(0xfc0b0140).l
        move.l  #0x10000,%d1            | bound: RST clears in a few cycles
5:      move.l  (0xfc0b0140).l,%d0
        btst    #1,%d0
        beq.s   6f
        subq.l  #1,%d1
        bne.s   5b
6:
        move.l  #0x00400000,%d0         | ~20 ms for the panel to act on it (cycle count INFERRED)
7:      subq.l  #1,%d0
        bne.s   7b
        .global osw_softreset
osw_softreset:
        lea     (OSW_MBOX).l,%a1
        move.l  #RS_RCR,%d0
        move.l  %d0,(MB_RESET,%a1)
        .if     RSTOUT
        | OSW_RSTOUT=1 (a test build): a soft reset drives RSTOUT for only
        | about 512 bus clocks (MCF54455 RM 13.4.1.5), about 4 us, and the
        | DSP and the other chips on the board are not reset by it. Hold
        | RSTOUT first (RCR FRCRSTOUT), as u-boot's MCF5445x reset does, then
        | request the reset with it still held. Nothing here touches FlexBus
        | while it is held: interrupts are masked and the loop runs from SDRAM.
        move.l  #RS_RSTO,%d0
        move.l  %d0,(MB_RESET,%a1)
        move.b  #0x40,%d0
        move.b  %d0,(RCR).l
        move.l  #0x00400000,%d0         | ~20 ms (the panel wait's count above, INFERRED)
9:      subq.l  #1,%d0
        bne.s   9b
        move.b  #0xc0,%d0
        .else
        move.b  #0x80,%d0
        .endif
        move.b  %d0,(RCR).l
8:      bra.s   8b

| osw_quiesce: mask the interrupts at a point where the DSP's frame is
| whole. The frame interrupt (0x4000aad0) starts a chain of DMA transfers,
| one step per completion interrupt (0x40004840, level 6), that sends the
| DSP its next frame; masked in the middle of it, a core waits for a block
| that never comes, and a core in that wait may not take the park's host
| command (the stalls in docs/contributing/FAILURE_MODES.md end with core B
| taking none). With a core unparked the next image's upload is abandoned
| and the unit stops on the boot screen.
|  1. A frame must arrive: the ping word changes within T_ALIVE. If none
|     does, the DSP has stopped, the park cannot be taken, and a reset
|     would hang: Z set, interrupts as they were. A power-cycle resets
|     the DSP, and the saved choice boots then.
|  2. Mask, and keep the mask only when the chain's step is CHAIN_DONE
|     (the frame interrupt clears it first, so a frame has run since 1);
|     otherwise unmask and look again, for at most T_FRAME. Past that
|     the mask stays, as before this check.
|  3. T_LAST for step 6's transfer, which no interrupt follows, to land.
| Every loop is also bounded by a count, should the timer not run.
| Z clear: masked, at level 7.
        .global osw_quiesce
osw_quiesce:
        lea     (-16,%sp),%sp
        movem.l %d2-%d5,(%sp)
        move.l  (PING).l,%d2
        move.l  (DTCN3).l,%d3
        move.l  #0x01000000,%d4
1:      move.l  (PING).l,%d0
        cmp.l   %d2,%d0
        bne.s   2f
        move.l  (DTCN3).l,%d0
        sub.l   %d3,%d0
        cmpi.l  #T_ALIVE,%d0
        bcc.s   8f
        subq.l  #1,%d4
        bne.s   1b
8:      moveq   #0,%d0                  | Z set: no frame
        bra.s   9f
2:      move.l  (DTCN3).l,%d3
        move.l  #0x00100000,%d4
        move.w  %sr,%d5
3:      move.w  #0x2700,%sr
        move.l  (CHAIN_STEP).l,%d0
        moveq   #CHAIN_DONE,%d1
        cmp.l   %d0,%d1
        beq.s   4f
        move.w  %d5,%sr
        move.l  (DTCN3).l,%d0
        sub.l   %d3,%d0
        cmpi.l  #T_FRAME,%d0
        bcc.s   5f
        subq.l  #1,%d4
        bne.s   3b
5:      move.w  #0x2700,%sr
4:      move.l  (DTCN3).l,%d3
        move.l  #0x00010000,%d4
6:      move.l  (DTCN3).l,%d0
        sub.l   %d3,%d0
        cmpi.l  #T_LAST,%d0
        bcc.s   7f
        subq.l  #1,%d4
        bne.s   6b
7:      moveq   #1,%d0                  | Z clear: masked
9:      movem.l (%sp),%d2-%d5
        lea     (16,%sp),%sp
        tst.l   %d0
        rts

| osw_park: send both DSP cores host command $12 (dsp_park.asm) with the
| ColdFire's interrupts masked, and drain each one's host-side receive
| register (below); d0 = a bit per core that took it (bits 0, 1), then the
| words drained from core 0 (bits 3..2) and core 1 (bits 5..4). First a
| pause for a frame's host transfers to finish (the frame ISR's eDMA runs
| on without the CPU; ~5 ms at 266 MHz, cycle count INFERRED): a word still
| on its way would be read as the loader's count -- and the OS's upload
| INITs the host interface before its first word in any case (0x40001e5a).
        .global osw_park
osw_park:
        lea     (-12,%sp),%sp
        movem.l %d2-%d4,(%sp)
        move.l  #0x00100000,%d0
1:      subq.l  #1,%d0
        bne.s   1b
        moveq   #0,%d3
        moveq   #0,%d1
        bsr.s   parkcore
        beq.s   2f
        moveq   #1,%d3
2:      bsr.s   drain
        lsl.l   #2,%d0
        or.l    %d0,%d3
        moveq   #1,%d1
        bsr.s   parkcore
        beq.s   3f
        addq.l  #2,%d3
3:      bsr.s   drain
        lsl.l   #4,%d0
        or.l    %d0,%d3
        moveq   #0,%d0
        move.b  %d0,(DSP_SELECT).l      | core 0, as the upload starts
        move.l  %d3,%d0
        movem.l (%sp),%d2-%d4
        lea     (12,%sp),%sp
        rts

| drain: the selected core's host-side receive register. A chip reset
| clears it; the soft reset does not (the HI08 is the DSP's), so a word the
| payload sent before the park would still be there, RXDF set, and the next
| OS's record sender (0x40001b18) reads it as its first record's echo -- and
| abandons the upload, silently (its caller ignores the result), on
| anything above 3. INFERRED from build 11 on the unit (the upload returned
| in ~1 ms, no audio frame followed); BOOT TRACE's notes 17/19 measure it.
| Reads the word out while RXDF is set, a pause before each look for the
| DSP side to move a queued word over; d0 = the words read, 0..3 (3 = 3 or
| more, at most 15).
drain:
        moveq   #0,%d4
1:      move.l  #20000,%d2
2:      subq.l  #1,%d2
        bne.s   2b
        move.w  (HI08_ISR).l,%d0
        btst    #0,%d0
        beq.s   3f
        move.w  (HI08_RXL).l,%d0        | the low lanes: the read that takes the word
        addq.l  #1,%d4
        moveq   #15,%d0
        cmp.l   %d4,%d0
        bne.s   1b
3:      move.l  %d4,%d0
        moveq   #3,%d2
        cmp.l   %d0,%d2
        bge.s   4f
        move.l  %d2,%d0
4:      rts

| the core in d1: select it, raise the host command, wait for HC to clear
| (the frame handler's own poll, 0x4000ab1a: bit 7 of the low byte).
| Z clear (ne) if the core took it within ~2 M polls.
parkcore:
        move.b  %d1,(DSP_SELECT).l
        nop
        move.l  #PARK_HC,%d0
        move.w  %d0,(HI08_CVR).l
        move.l  #2000000,%d2
1:      move.w  (HI08_CVR).l,%d0
        tst.b   %d0
        bpl.s   2f
        subq.l  #1,%d2
        bne.s   1b
        moveq   #0,%d0                  | Z set: not taken
        rts
2:      moveq   #1,%d0                  | Z clear: taken
        rts

        .if     TRACE
| one byte on MIDI OUT (UART0), polled, ~200k polls at most (BOOT TRACE)
txmidi:
        move.l  #200000,%d2
1:      move.b  (0xfc060004).l,%d0
        btst    #2,%d0
        bne.s   2f
        subq.l  #1,%d2
        bne.s   1b
2:      move.b  %d1,(0xfc06000c).l
        rts
        .endif

| one byte to the panel, polled as the bootstrap's putc does (0x20)
        .global putpanel
putpanel:
        bsr.w   txempty
        move.b  %d1,(UART1_UTB).l
        rts
        .global txempty
txempty:
        move.b  (UART1_USR).l,%d0
        btst    #3,%d0
        beq.s   txempty
        rts

notos_close:
        move.l  %d5,-(%sp)
        move.l  (FS_CLOSE).l,%a0
        jsr     (%a0)
        addq.l  #4,%sp
notos:
        pea     (STR_NOTOS).l
        bra.s   msg
bootver:
        pea     str_bootver
        bra.s   msg
saveerr:
        pea     str_saveerr
        bra.s   msg
ioerr_close:
        move.l  %d5,-(%sp)
        move.l  (FS_CLOSE).l,%a0
        jsr     (%a0)
        addq.l  #4,%sp
ioerr:
        pea     (STR_IOERR).l
msg:    move.l  (%sp)+,%a0
        pea     (0x60).w
        move.l  %a0,-(%sp)
        jsr     (MESSAGE).l
        addq.l  #8,%sp
        movem.l (%sp),%d2-%d5/%a2-%a3
        lea     (24,%sp),%sp
        bsr.w   boot_release
        rts

| Restore the card-wide selection before either of stock's boot posts.
| The first post may be LOADING FILES on a card remembered in battery RAM.
| Keep both posts while the UI task loads the image; replay them on error.
        .global osw_bootproject, osw_bootfiles
osw_bootproject:
        bsr.w   boot_try
        tst.l   boot_pending
        beq.s   boot_project_stock
        moveq   #1,%d0
        move.l  %d0,boot_project
        rts
boot_project_stock:
        pea     (0x100f8378).l
        jmp     (0x40025752).l
osw_bootfiles:
        bsr.w   boot_try
        tst.l   boot_pending
        beq.s   boot_files_stock
        addq.l  #1,boot_files
        rts
boot_files_stock:
        jmp     (0x400228dc).l

boot_try:
        | The hang watchdog the chainloader armed for this boot (osw.inc):
        | this image reached its boot post. Disabled already on any other boot.
        moveq   #0,%d0
        move.w  %d0,(CWCR).l
        tst.l   boot_done
        bne.w   boot_return
        moveq   #1,%d0
        move.l  %d0,boot_done
        | RUN means the selected image is already running. A refusal is
        | not retried on this boot. Startup menu EXIT is the escape hatch.
        move.l  (OSW_MBOX+MB_STATUS).l,%d0
        cmpi.l  #ST_NONE,%d0
        bne.w   boot_return
        moveq   #0,%d0
        move.b  (OSW_MBOX+MB_ESCAPE+3).l,%d0  | the key byte (byte 2 is RSR)
        cmpi.l  #0x10,%d0
        beq.w   boot_return
        tst.l   (FS_OPEN).l
        beq.w   boot_return
        lea     (-44,%sp),%sp
        movem.l %d2-%d7/%a2-%a6,(%sp)
        pea     boot_name
        jsr     brain_remix_get
        addq.l  #4,%sp
        tst.l   %d0
        beq.s   boot_restore
        | Stage the exact saved filename, without depending on the menu
        | scan or its cursor. No project is loaded yet, so do not sync.
        pea     boot_name
        pea     names
        bsr.w   strcpy24
        addq.l  #8,%sp
        clr.l   idx
        moveq   #1,%d0
        move.l  %d0,boot_pending
        pea     rec_load
        pea     (UIQUEUE).l
        jsr     (DEFER).l
        addq.l  #8,%sp
boot_restore:
        movem.l (%sp),%d2-%d7/%a2-%a6
        lea     (44,%sp),%sp
boot_return:
        rts

boot_release:
        tst.l   boot_pending
        beq.s   boot_return
        clr.l   boot_pending
        tst.l   boot_project
        beq.s   1f
        clr.l   boot_project
        bsr.w   boot_project_stock
1:      tst.l   boot_files
        beq.s   boot_return
        subq.l  #1,boot_files
        bsr.w   boot_files_stock
        bra.s   1b

| verify_read(len): read the file at `path` again, VSECT sectors at a time
| into a scratch page below the stage, and compare each with the stage as
| the first read left it (whole sectors, as that read wrote them). Z set
| (d0 = 0): the card returned the same bytes; else d0 nonzero.
        .set    VSCRATCH, 0x49200c00    | the stage page above the chainloader's body (OSW_BODYMAX: 2 KB from OSW_BODY), below OSW_IMG
        .set    VSECT,    2
verify_read:
        lea     (-28,%sp),%sp
        movem.l %d2-%d6/%a2-%a3,(%sp)
        move.l  (32,%sp),%d4
        addi.l  #511,%d4
        moveq   #9,%d0
        lsr.l   %d0,%d4                 | sectors left
        pea     (STR_R).l
        pea     path
        move.l  (FS_OPEN).l,%a0
        jsr     (%a0)
        addq.l  #8,%sp
        move.l  %d0,%d5                 | fd
        bmi.s   9f                      | d0 negative: not the same
        lea     (OSW_IMG).l,%a3
        moveq   #0,%d6
1:      tst.l   %d4
        beq.s   7f
        moveq   #VSECT,%d2
        cmp.l   %d4,%d2
        bls.s   2f
        move.l  %d4,%d2
2:      move.l  %d2,-(%sp)
        pea     (VSCRATCH).l
        move.l  %d5,-(%sp)
        move.l  (FS_READ).l,%a0
        jsr     (%a0)
        lea     (12,%sp),%sp
        sub.l   %d2,%d4
        moveq   #9,%d1
        lsl.l   %d1,%d2                 | bytes asked for
        cmp.l   %d2,%d0
        bne.s   6f
        lsr.l   #2,%d2                  | longs
        lea     (VSCRATCH).l,%a2
3:      move.l  (%a2)+,%d0
        move.l  (%a3)+,%d1
        cmp.l   %d1,%d0
        bne.s   6f
        subq.l  #1,%d2
        bne.s   3b
        bra.s   1b
6:      moveq   #1,%d6
7:      move.l  %d5,-(%sp)
        move.l  (FS_CLOSE).l,%a0
        jsr     (%a0)
        addq.l  #4,%sp
        move.l  %d6,%d0
9:      movem.l (%sp),%d2-%d6/%a2-%a3
        lea     (28,%sp),%sp
        tst.l   %d0
        rts

| ---- strings -----------------------------------------------------------------
| strcat(dst, src): append, bounded to 30 bytes in all (the dialog's line).
| strcat_path: the same, bounded to 48 bytes in all (`path`): the load's
| "/BRAIN/REMIXES/" plus a name of up to NLEN-1 characters. At 30 bytes the
| open was given the name cut after 14 characters.
strcat:
        moveq   #29,%d0
        bra.s   strcat_n
strcat_path:
        moveq   #47,%d0
strcat_n:
        move.l  (4,%sp),%a0
        move.l  (8,%sp),%a1
1:      tst.b   (%a0)
        beq.s   2f
        addq.l  #1,%a0
        subq.l  #1,%d0
        bgt.s   1b
        bra.s   4f
2:      move.b  (%a1)+,(%a0)
        beq.s   3f
        addq.l  #1,%a0
        subq.l  #1,%d0
        bgt.s   2b
4:      clr.b   (%a0)
3:      rts

| strcpy24(dst, src): NLEN-1 characters at most
strcpy24:
        move.l  (4,%sp),%a0
        move.l  (8,%sp),%a1
        moveq   #NLEN-1,%d0
1:      move.b  (%a1)+,(%a0)+
        beq.s   2f
        subq.l  #1,%d0
        bne.s   1b
        clr.b   (%a0)
2:      rts

| ---- state (the runtime is RAM: it lives beside the code) --------------------
        .align  4
rec_load:
        .byte   21, 0
        .long   osw_load
        .align  4
        .global osw_count, osw_idx, osw_names   | REMOTE's COMMAND 3 (modules/remote/remote.s)
osw_count:
count:  .long   0
boot_done: .long 0
tries:  .long   0                   | reads of the file this switch (verify_read)
last_fail: .long 0                  | a refusal on this boot: its BRAIN > REMIXES line
boot_pending: .long 0
        .global osw_once
osw_once:     .byte 0           | 1: this switch is not saved (REMOTE's COMMAND 5)
        .balign 2
boot_project: .long 0
boot_files: .long 0
boot_name: .space NLEN
osw_idx:
idx:    .long   0
nhead:  .long   0
lines:  .long   line1, str_stops, str_home
line1:  .space  32
path:   .space  48                  | "/BRAIN/REMIXES/" + a name of NLEN bytes
head1:  .space  32
osw_names:
names:  .space  NMAX*NLEN
labels: .space  NMAX*NLEN
        .align  4
osw_tab:
        .space  SCAN_MAX*12
osw_save:
        .space  SCAN_STATE_LEN
