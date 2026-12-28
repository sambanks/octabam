| usbmidi.s -- USB-MIDI transmit queue, receive path, EP2 bring-up and the
| bus-reset / session-end handling, as one unit. The TX encoder, EP2 bring-up
| and EP2 primitives are the firmware's own dormant code (usb_midi_* in
| markandrus's re/coldfire.syms); this file wires them in.
|
| Origin: markandrus/octemu custom/coldfire/usb-midi.s at 6a9ff68 (MIT), the
| SET_CONFIGURATION, CLEAR_FEATURE, usb_isr, midi_send and priority-sender
| shims and the TX accumulator. The receive path, the TX ring, the bus-reset
| and session-end handling and usbmidi_tx_reset are octabam's. The unit is no
| longer compared with his blob. The grown configuration descriptors are
| cfg.s (descriptors.py, per remix) and the responder's length clamps clamp.s.
|
| Hooks (a 6-byte jmp planted by the build, displaced bytes replayed):
|   0x4001d9ca  SET_CONFIGURATION body   -> setcfg_shim (EP2 up + flag)
|   0x4001daec  CLEAR_FEATURE(halt)      -> clrfeat_shim (answer for EP2)
|   0x4001e606  usb_isr UI path          -> rx_isr_shim (EP2 completions, both directions)
|   0x40010bc8  midi_send entry          -> send_shim (mirror to encoder)
|   0x400108b0  priority byte sender     -> prio_shim (realtime to encoder)
|   0x4001eb44  set the MSC medium       -> medium_shim (pause in DISK MODE)
|
| ColdFire ISA notes: moveml has no -(sp)/(sp)+ forms (manual lea adjust,
| the firmware's own idiom), no ORI to SR (save SR, movew #0x2700, restore),
| and no immediate/mem-to-mem stores to absolute (route through a register).

| ---- firmware entry points (re/coldfire.syms) ----
.set EP2_INIT,      0x4001d0e4      | usb_midi_ep2_init
.set EP2_RX_PRIME,  0x4001d184      | usb_midi_rx_prime(buf)
.set ENCODER,       0x4001d204      | usb_midi_encoder(len, buf)
.set RX_ENQUEUE,    0x40092bbc      | midi_rx_enqueue(byte on stack)
.set RX_BUF,        0x4ecc9000      | usb_midi_rx_buf
.set EP2_RX_TD,     0x4ec953e4      | EP2 OUT dTD token (remaining<<16)
.set EPCOMPLETE,    0xfc0b01bc
.set QH_EP2OUT_W0,  0x4ec94900      | dQH word 0 (mult/zlt/maxpkt)
.set QH_EP2IN_W0,   0x4ec94940
.set PORTSC1,       0xfc0b0184      | port status/control (speed in bits 27:26)
.set MSC_MEDIUM,    0x460bb422      | nonzero while DISK MODE gives the host the card

    .text
    .global usbmidi_setcfg_shim
    .global usbmidi_send_shim, usbmidi_prio_shim

| ---- SET_CONFIGURATION body hook -----------------------------------------
| Hook at 0x4001d9ca, on the REAL SET_CONFIGURATION path (0x4001d8ce
| branches here at bnew when the request byte is nonzero). By this point
| EP0 IN status is primed and EP1 is up; bring EP2 up too.
| Displaced: pea 0x400b9868 (first arg of the MSC-task wakeup message).
usbmidi_setcfg_shim:
    lea     %sp@(-16),%sp
    moveml  %d0-%d1/%a0-%a1,%sp@
    jsr     EP2_INIT               | writes dQH word0 = 0x20400000 (mult1,64)
    | Match the EP2 dQH max packet to the NEGOTIATED port speed: the
    | dormant init leaves 64 (correct for full speed), only high speed
    | needs the 512-byte override, and it must agree with the FS/HS config
    | descriptor the responder serves by the same PORTSC1 speed bits.
    movel   PORTSC1,%d0
    moveq   #26,%d1
    lsrl    %d1,%d0
    andil   #3,%d0                 | bits 27:26: 0=FS 1=LS 2=HS
    moveq   #2,%d1
    cmpl    %d0,%d1
    bnes    1f                     | not high speed -> keep the init's 64
    movel   #0x22000000,%d0        | mult 1, max packet 512
    movel   %d0,QH_EP2OUT_W0
    movel   %d0,QH_EP2IN_W0
1:  tstl    MSC_MEDIUM
    beqs    2f
    bsr     usbmidi_disk_flush      | DISK MODE: take back the RX dTD EP2_INIT primed
2:  bsr     usbmidi_tx_reset        | nothing queued for an old session goes out in this one
    moveq   #1,%d0
    moveb   %d0,usbmidi_up
    clrb    usbmidi_tx_busy
    moveml  %sp@,%d0-%d1/%a0-%a1
    lea     %sp@(16),%sp
    pea     0x400b9868             | displaced
    jmp     0x4001d9d0

| ---- CLEAR_FEATURE(ENDPOINT_HALT) hook -----------------------------------
| The stock handler at 0x4001daec accepts only endpoint 1 and STALLs any
| other, so a host clearing a halt on EP2 gets a stall. EP2 never halts, so
| this is a compliance edge, not a runtime path — but a shippable composite
| answers it. For EP2 (wIndex 0x02 / 0x82) clear the stall bits in
| ENDPTCTRL2 and ACK via the dormant EP0 zero-length status primitive; any
| other endpoint falls through to the stock handler unchanged.
| Displaced: movew 0x46c8ce0c,%d0 (raw wIndex, byte-reversed in memory).
.set QH_SETUP_WIDX, 0x46c8ce0c
.set ENDPTCTRL2,    0xfc0b01c8
.set EP0_STATUS_IN, 0x4001d524
usbmidi_clrfeat_shim:
    movew   QH_SETUP_WIDX,%d0      | displaced; d0 = raw wIndex (preserved)
    movel   %d0,%d2
    byterev %d2
    swap    %d2
    mvzw    %d2,%d2                | wIndex in host order
    moveq   #127,%d1
    andl    %d2,%d1                | endpoint number
    moveq   #2,%d2
    cmpl    %d1,%d2
    bnes    9f                     | not EP2 -> stock handler (d0 intact)
    movel   ENDPTCTRL2,%d1
    bclr    #0,%d1                 | RXS (EP2 OUT stall)
    bclr    #16,%d1                | TXS (EP2 IN stall)
    movel   %d1,ENDPTCTRL2
    jsr     EP0_STATUS_IN          | zero-length EP0 IN status = ACK
    jmp     0x4001de74             | control request done
9:  jmp     0x4001daf2             | stock CLEAR_FEATURE continuation

| ---- TX queue -------------------------------------------------------------
| D1's single-dTD hole is closed by a software queue, not a dTD chain. Senders
| append complete MIDI messages; a kick flushes them through the dormant
| encoder as one transfer whenever EP2 IN is free, and the EP2-IN completion
| ISR kicks again. Two stages:
|   acc  (TX_CAP bytes)  the next transfer's bytes; a message that fits goes
|                        here directly while the ring is empty
|   ring (RING_CAP)      whole messages as [len][bytes], in arrival order,
|                        for a burst longer than acc holds
| snd is the transfer being encoded, so the encoder never reads a buffer an
| append is writing. A kick moves whole ring messages into acc before it swaps.
| A message longer than 255 bytes, or one the ring has no room for, increments
| usbmidi_tx_drops: loss is counted, never silent.
.set TX_CAP,   256
.set RING_CAP, 4096                     | power of two

| usbmidi_tx_append(len=%d0, buf=%a0): queue one complete message, then
| kick. Masks interrupts around the queue. Trashes %d0-%d3/%a0-%a1.
usbmidi_tx_append:
    bsr     usbmidi_tx_queue
    bra     usbmidi_tx_kick

| usbmidi_tx_queue(len=%d0, buf=%a0): queue one complete message and return,
| no kick: for a sender in the frame interrupt, which must not run the
| encoder there (TRAPS trap-late-frame); it has the kick run in a task
| (modules/usb-midi-tracks: utm_kick). Masks interrupts around the queue.
| Trashes %d0-%d3/%a0-%a1.
usbmidi_tx_queue:
    tstl    %d0
    jle     9f                      | nothing to queue
    tstl    MSC_MEDIUM
    jne     8f                      | DISK MODE: USB MIDI is paused (medium_shim)
    movew   %sr,%d2
    movew   #0x2700,%sr
    cmpil   #255,%d0
    jgt     6f                      | longer than a ring record -> drop, count
    mvzw    usbmidi_tx_rhead,%d1
    mvzw    usbmidi_tx_rtail,%d3
    cmpl    %d3,%d1
    bnes    4f                      | older messages wait in the ring: queue behind them
    mvzw    usbmidi_tx_acc_len,%d1  | d1 = acc_len
    movel   %d1,%d3
    addl    %d0,%d3                 | d3 = acc_len + len (proposed)
    cmpil   #TX_CAP,%d3
    bgts    4f                      | does not fit acc -> ring
    lea     usbmidi_tx_acc,%a1
    addal   %d1,%a1                 | dest = &acc[acc_len]
5:  moveb   %a0@+,%a1@+
    subql   #1,%d0
    bnes    5b
    movew   %d3,usbmidi_tx_acc_len  | acc_len = acc_len + len
    movew   %d2,%sr
    rts
4:  mvzw    usbmidi_tx_rhead,%d1    | free = (head - tail - 1) mod RING_CAP
    mvzw    usbmidi_tx_rtail,%d3
    subl    %d3,%d1
    subql   #1,%d1
    andil   #RING_CAP-1,%d1
    movel   %d0,%d3
    addql   #1,%d3                  | record = len byte + message
    cmpl    %d3,%d1
    blts    6f                      | no room -> drop, count
    mvzw    usbmidi_tx_rtail,%d1
    lea     usbmidi_tx_ring,%a1
    moveb   %d0,%a1@(0,%d1:l)       | len byte
    addql   #1,%d1
    andil   #RING_CAP-1,%d1
3:  moveb   %a0@+,%d3
    moveb   %d3,%a1@(0,%d1:l)
    addql   #1,%d1
    andil   #RING_CAP-1,%d1
    subql   #1,%d0
    bnes    3b
    movew   %d1,usbmidi_tx_rtail
    movew   %d2,%sr
    rts
6:  addql   #1,usbmidi_tx_drops
    movew   %d2,%sr
9:  rts
8:  addql   #1,usbmidi_tx_disk
    rts

| usbmidi_tx_refill: move whole ring messages into acc while the next one
| fits. Caller has interrupts masked. Preserves %d1/%d3/%d4; trashes
| %d0/%d2/%a0/%a1.
usbmidi_tx_refill:
    movel   %d1,%sp@-
    movel   %d3,%sp@-
    movel   %d4,%sp@-
1:  mvzw    usbmidi_tx_rhead,%d1
    mvzw    usbmidi_tx_rtail,%d0
    cmpl    %d0,%d1
    beqs    8f                      | ring empty
    lea     usbmidi_tx_ring,%a0
    mvzb    %a0@(0,%d1:l),%d2       | d2 = message length
    mvzw    usbmidi_tx_acc_len,%d3
    movel   %d3,%d4
    addl    %d2,%d4
    cmpil   #TX_CAP,%d4
    bgts    8f                      | the next message does not fit acc
    movew   %d4,usbmidi_tx_acc_len
    lea     usbmidi_tx_acc,%a1
    addal   %d3,%a1                 | dest = &acc[old acc_len]
    addql   #1,%d1
    andil   #RING_CAP-1,%d1
2:  mvzb    %a0@(0,%d1:l),%d0
    moveb   %d0,%a1@+
    addql   #1,%d1
    andil   #RING_CAP-1,%d1
    subql   #1,%d2
    bnes    2b
    movew   %d1,usbmidi_tx_rhead
    bra     1b
8:  movel   %sp@+,%d4
    movel   %sp@+,%d3
    movel   %sp@+,%d1
    rts

| usbmidi_tx_reset: drop everything queued (acc and ring). Saves its own SR.
| Trashes %d0.
usbmidi_tx_reset:
    movew   %sr,%d0
    movew   #0x2700,%sr
    clrw    usbmidi_tx_acc_len
    clrw    usbmidi_tx_rhead
    clrw    usbmidi_tx_rtail
    movew   %d0,%sr
    rts

| usbmidi_tx_kick: if EP2 IN is free and something is queued, top acc up from
| the ring, swap acc->snd and encode snd as one transfer. Masks only the
| refill and swap; the encode runs unmasked on the stable snd buffer
| (tx_busy serialises kicks).
usbmidi_tx_kick:
    movew   %sr,%d1
    movew   #0x2700,%sr
    tstl    MSC_MEDIUM
    bnes    9f                      | DISK MODE: nothing is encoded
    tstb    usbmidi_tx_busy
    bnes    9f
    bsr     usbmidi_tx_refill
    mvzw    usbmidi_tx_acc_len,%d0
    beqs    9f                      | nothing queued
    moveq   #1,%d2
    moveb   %d2,usbmidi_tx_busy     | claim the transfer (reg -> abs)
    movew   %d0,usbmidi_tx_snd_len  | remember length for the encode
    lea     usbmidi_tx_acc,%a0
    lea     usbmidi_tx_snd,%a1
7:  moveb   %a0@+,%a1@+             | swap acc -> snd (d0 > 0 guaranteed)
    subql   #1,%d0
    bnes    7b
    clrw    usbmidi_tx_acc_len
    movew   %d1,%sr                 | encode with interrupts restored
    mvzw    usbmidi_tx_snd_len,%d0
    lea     usbmidi_tx_snd,%a0
    movel   %a0,%sp@-               | buf
    movel   %d0,%sp@-              | len
    jsr     ENCODER
    addql   #8,%sp
    rts
9:  movew   %d1,%sr
    rts

| ---- midi_send entry hook -------------------------------------------------
| Stack on entry: sp@(4)=len, sp@(8)=buf. Queue the whole message, then run
| the displaced prologue and continue into midi_send unchanged.
usbmidi_send_shim:
    tstb    usbmidi_up
    beqs    0f
    lea     %sp@(-24),%sp          | ColdFire moveml has no -(sp) form
    moveml  %d0-%d3/%a0-%a1,%sp@
    movel   %sp@(28),%d0           | len (orig sp@(4) + 24 saved)
    moveal  %sp@(32),%a0           | buf (orig sp@(8) + 24 saved)
    bsr     usbmidi_tx_append
    moveml  %sp@,%d0-%d3/%a0-%a1
    lea     %sp@(24),%sp
0:  lea     %sp@(-20),%sp           | displaced midi_send prologue
    moveml  %d2-%d5/%a2,%sp@
    jmp     0x40010bd0

| ---- priority (realtime) byte sender hook ---------------------------------
| Stack on entry: sp@(4)=byte as long (LSB at sp@(7)).
usbmidi_prio_shim:
    tstb    usbmidi_up
    beqs    0f
    lea     %sp@(-24),%sp
    moveml  %d0-%d3/%a0-%a1,%sp@
    moveb   %sp@(31),%d0           | the byte (orig sp@(7) + 24 saved)
    moveb   %d0,usbmidi_tmpbyte
    lea     usbmidi_tmpbyte,%a0
    moveq   #1,%d0
    bsr     usbmidi_tx_append
    moveml  %sp@,%d0-%d3/%a0-%a1
    lea     %sp@(24),%sp
0:  movel   %d2,%sp@-               | displaced priority-sender entry
    moveb   %sp@(11),%d1
    jmp     0x400108b6

| ---- data -----------------------------------------------------------------
    .balign 2
    .global usbmidi_up, usbmidi_tx_busy, usbmidi_tx_drops, usbmidi_tx_disk, usbmidi_tx_reset
    .global usbmidi_tx_append, usbmidi_tx_queue, usbmidi_tx_kick
usbmidi_up:      .byte 0
usbmidi_tx_busy: .byte 0
usbmidi_tmpbyte: .byte 0
    .balign 2
usbmidi_tx_acc_len: .word 0
usbmidi_tx_snd_len: .word 0
usbmidi_tx_rhead:   .word 0
usbmidi_tx_rtail:   .word 0
usbmidi_tx_drops:   .long 0
usbmidi_tx_disk:    .long 0         | messages not queued while DISK MODE paused USB MIDI
usbmidi_tx_acc:  .space TX_CAP
usbmidi_tx_snd:  .space TX_CAP
usbmidi_tx_ring: .space RING_CAP
    .balign 2


| ======================================================================
| USB-MIDI receive path
| ======================================================================
| The SET_CONFIGURATION detour reaches usbmidi_rx_setcfg_shim, which hands
| over to usbmidi_setcfg_shim above. The usb_isr detour is usbmidi_rx_isr_shim.
|
| What the first decoder (markandrus's, 64 bytes, removed) did with a packet: SR = 0x2700 for the whole packet,
| one midi_rx_enqueue (0x40092bbc) per MIDI byte. midi_rx_enqueue has no full
| check: it writes ring[head], head++ (wrap at 32), count++, forces INTC source 36.
| The consumer, the MIDI framer 0x40092bf4, pops one byte per interrupt, and
| runs at the same INTC level (4) as the USB interrupt, so it cannot run inside
| the USB ISR whatever SR is. A packet of more than 32 MIDI bytes overwrites
| unread bytes (16 note-ons = 48 bytes: notes 0x35..0x3f reached the parser,
| 0x3b..0x3f twice, 0x30..0x34 never; README.md "Receive path").
|
| Here:
|  * Before an event's bytes are enqueued, count (0x46100b7c) + the event's
|    bytes must fit in 32. If not, the framer is run once from here (a fabricated
|    exception frame, so its rte returns to us): it pops one byte, parses it and
|    posts what it completes, exactly what its interrupt would do.
|  * The enqueues of one event run at SR 0x2700 (a DIN byte cannot land between
|    the bytes of one message); the framer runs at the SR the ISR entered with.
|  * The RX dTD is sized to the endpoint's max packet: 512 at high speed (the
|    dormant init primes 64), so a packet of up to 128 events is one transfer.
|    At full speed (max packet 64) the stock 64-byte dTD already matches.
|  * A dTD that completed with halted / data buffer error / transaction error
|    status is counted in usbmidi_rx_errs and not decoded.
|  * A bus reset and a session end (the cable pulled) take EP2 down: the
|    transmit queue's state is cleared and both directions are flushed, so
|    nothing is primed on EP2 until the host configures the device again,
|    and SET_CONFIGURATION flushes EP2 before the dormant init rewrites its
|    queue heads (see "Bus reset and session end" below).
|  * Each 0xF8 is timestamped before it is enqueued, as the UART0 ISR does
|    (0x4001070a..0x4001071e): DTCN0 into CLK_T, the delta into CLK_DT. The
|    clock handler 0x40005a48 builds the tempo (0x80001818, 0x80001814) from
|    that delta; without it USB clock steps the sequencer and leaves the tempo
|    at the project's, or at the last DIN clock's.
|  * One clock source at a time, DIN first (#944). Both sources reach the
|    one FIFO, framer and clock handler, so DIN and USB clock together are
|    one stream of twice the ticks: the sequencer steps on both and the
|    handler's interval ring reads the gaps between them (120 + 120 BPM
|    read 5267..6424, and the tempo was copied into the project's TEMPOx24).
|    A USB clock or transport event (0xF8, 0xFA, 0xFB, 0xFC, 0xF2) is dropped
|    whole while DIN is clocking: CLK_T was written by someone other than
|    this decoder (it differs from usbmidi_rx_clk_t, the last stamp written
|    here) less than CLK_GAP counts ago. CLK_GAP is the clock handler's
|    resync gap (0x40005a96), so the first USB tick taken after DIN stops
|    carries a delta past it and the handler starts a fresh ring.
|  * ENDPTCOMPLETE is read once per interrupt and the bits read are w1c'd
|    together (usbmidi_rx_isr_shim). #1017: markandrus's usb_isr shim, which this
|    unit's shim handed over to, read it a second time and took bit 2 the
|    64-byte way, so a transfer completing in between was w1c'd as
|    64 - remaining <= 0 bytes and never decoded, and the stock 64-byte prime
|    left usbmidi_rx_state at 2: the next transfer decoded as 448 + n bytes (an
|    older transfer's tail replayed; port: 500 of 1,000 short transfers lost,
|    55,888 stale events). That shim, its decoder and the detour at
|    usb_midi_rx_prime that patched around it are gone.

.set FRAMER,        0x40092bf4      | MIDI framer, INTC source 36 handler, ends in rte
.set FIFO_COUNT,    0x46100b7c
.set RS_STATUS,     0x46100b70      | the framer's running status
.set RS_PENDING,    0x46100b74      | -1: a three-byte message waits for its second data byte
.set MSG_WIDX,      0x46100b5c      | the message buffer's write index
.set MSG_BUF,       0x46100b84      | the framer's completed messages (8 KB)
.set DTCN0,         0xfc07000c      | DMA timer 0 count (DTIN0 pin)
.set CLK_T,         0x46c8345a      | DTCN0 at the last 0xF8
.set CLK_DT,        0x46c83466      | DTCN0 delta between the last two 0xF8: the MIDI clock handler's tempo input
.set CLK_GAP,       1881600         | DTCN0 counts (167 ms): the clock handler's resync gap (0x40005a96)
.set CLK_HANDLER,   0x40005a48      | the MIDI task's 0xF8 handler
.set CLK_RING,      32              | USB ticks that can wait for it (a power of two)
.set EP2_RX_DTD,    0x4ec953e0      | next-dTD word; token at +4, buffer at +8
.set QH_EP2OUT_TOK, 0x4ec9490c      | dQH overlay token
.set QH_EP2IN_TOK,  0x4ec9494c      | EP2 IN dQH overlay token (QH_EP2IN_W0 0x4ec94940 + 0x0c)
.set QH_PTR_EP2OUT, 0x46c8ce14      | pointer to the EP2 OUT dQH
.set ENDPTPRIME,    0xfc0b01b0
.set ENDPTFLUSH,    0xfc0b01b4
.set ENDPTSTAT,     0xfc0b01b8
.set EP2_BITS,      0x00040004      | EP2 IN (bit 18) and EP2 OUT (bit 2), in every ENDPT* register
.set TD_STOCK64,    0x00408080      | what the dormant init writes: 64 bytes, IOC, ACTIVE
.set TD_512,        0x02008080      | 512 bytes, IOC, ACTIVE
.set TD_ERRORS,     0x68            | status bits: halted, data buffer error, transaction error

    .global usbmidi_rx_setcfg_shim, usbmidi_rx_isr_shim
    .global usbmidi_rx_reset_shim, usbmidi_rx_sessend_shim, usbmidi_rx_bus_end
    .global usbmidi_clk_tick
    .global usbmidi_rx_state, usbmidi_rx_errs, usbmidi_rx_sysex, usbmidi_rx_clk_t, usbmidi_rx_dropped

| ---- SET_CONFIGURATION hook (replaces usbmidi.s's detour) ------------------
| Live at the hook: d0-d1 (usbmidi_setcfg_shim saves them). Records whether
| the endpoint's dTD has to be re-sized once EP2_INIT has primed it:
| usbmidi_rx_state 1 = high speed, still the dormant init's 64-byte dTD.
| First, EP2 comes down: usbmidi_up cleared (no new message is queued while
| the queue heads are rewritten) and both directions flushed, because
| EP2_INIT rewrites the queue heads and a dTD still primed from an earlier
| session must not be in flight underneath it (usbaudio.s's EP3 rule).
| usbmidi_setcfg_shim then sets usbmidi_up and clears usbmidi_tx_busy.
usbmidi_rx_setcfg_shim:
    bsr     usbmidi_rx_bus_end
    lea     %sp@(-8),%sp
    moveml  %d0-%d1,%sp@
    movel   PORTSC1,%d0
    moveq   #26,%d1
    lsrl    %d1,%d0
    andil   #3,%d0                  | bits 27:26: 2 = HS
    moveq   #0,%d1
    cmpil   #2,%d0
    bnes    1f
    moveq   #1,%d1
1:  moveb   %d1,usbmidi_rx_state
    moveml  %sp@,%d0-%d1
    lea     %sp@(8),%sp
    jmp     usbmidi_setcfg_shim

| ---- usb_isr UI hook -----------------------------------------------------
| ENDPTCOMPLETE is read once. The bits seen (EP2 OUT = 2, EP2 IN = 18) are
| w1c'd together and handled from that one snapshot: nothing is cleared that was
| not handled, and a completion after the read raises a new UI interrupt (stock
| w1c's USBSTS.UI at 0x4001e600, before this hook). usb_isr's own tail handles
| EP0 and EP1 only, so it never needs the EP2 bits. #1017 was a second read in
| the hand-over to markandrus's shim that w1c'd bit 2 and decoded it as 64 bytes.
| With the session down (usbmidi_up = 0) the bits are cleared and not handled.
| d0 is reloaded by the displaced instruction (movel 0xfc0b01ac,%d0); the rest
| is saved here.
usbmidi_rx_isr_shim:
    lea     %sp@(-36),%sp
    moveml  %d1-%d5/%a0-%a3,%sp@
    movel   EPCOMPLETE,%d4
    andil   #EP2_BITS,%d4           | d4 = the snapshot: EP2 IN / OUT completions
    beqs    1f
    movel   %d4,EPCOMPLETE          | w1c exactly what was read
1:  movel   %d4,usbmidi_rx_snap     | the decoder trashes d4
    tstb    usbmidi_up
    beqw    9f
    tstl    MSC_MEDIUM
    bnew    9f                      | DISK MODE: cleared, not handled, not re-primed
    btst    #2,%d4
    bnes    2f
    | no OUT completion: re-size the dormant init's still-pending 64-byte dTD
    mvzb    usbmidi_rx_state,%d0
    cmpil   #1,%d0
    bnew    7f
    movel   EP2_RX_TD,%d0
    cmpil   #TD_STOCK64,%d0
    bnew    7f
    bsr     usbmidi_rx_flush
    bsr     usbmidi_rx_prime
    braw    7f
2:  movel   EP2_RX_TD,%d1           | token: remaining<<16, status in 7:0
    movel   %d1,%d2
    swap    %d2
    andil   #0x7fff,%d2             | remaining
    moveq   #64,%d0                 | what the dTD was primed with
    mvzb    usbmidi_rx_state,%d3
    cmpil   #2,%d3
    bnes    3f
    movel   #512,%d0
3:  subl    %d2,%d0                 | bytes received
    andil   #TD_ERRORS,%d1
    beqs    4f
    addql   #1,usbmidi_rx_errs
    bras    5f
4:  tstl    %d0
    bles    5f
    bsr     usbmidi_rx_decode
5:  mvzb    usbmidi_rx_state,%d0
    beqs    6f
    bsr     usbmidi_rx_prime        | high speed: 512-byte dTD
    bras    7f
6:  pea     RX_BUF                  | full speed: the firmware's own 64-byte prime
    jsr     EP2_RX_PRIME
    addql   #4,%sp
7:  movel   usbmidi_rx_snap,%d4
    btst    #18,%d4                 | EP2 IN done: the transfer slot is free, send what waits
    beqs    9f
    clrb    usbmidi_tx_busy
    bsr     usbmidi_tx_kick
9:  moveml  %sp@,%d1-%d5/%a0-%a3
    lea     %sp@(36),%sp
    movel   0xfc0b01ac,%d0          | displaced
    jmp     0x4001e60c

| usbmidi_rx_flush: take the primed EP2 OUT dTD back (ENDPTFLUSH bit 2, until
| the flush and ENDPTSTAT have both cleared, bounded) and clear the overlay.
usbmidi_rx_flush:
    moveq   #4,%d1
    movel   #0x1000,%d2
1:  movel   %d1,ENDPTFLUSH
2:  movel   ENDPTFLUSH,%d0
    andl    %d1,%d0
    beqs    3f
    subql   #1,%d2
    bgts    2b
    bras    4f
3:  movel   ENDPTSTAT,%d0
    andl    %d1,%d0
    beqs    4f
    subql   #1,%d2
    bgts    1b
4:  moveq   #0,%d0
    movel   %d0,QH_EP2OUT_TOK
    rts

| ---- Bus reset and session end ----------------------------------------------
| usbmidi.s sets usbmidi_up at SET_CONFIGURATION and nothing clears it, and
| usbmidi_tx_busy is cleared only by an EP2 IN completion or SET_CONFIGURATION.
| The unit is mains powered, so both outlive a cable pull. Measured on Ignorato's
| MKII (OCTABAM14, macOS and two Windows 10 hosts, 7-9 Oct 2026): transmit
| works on the first connection after boot and never after an unplug and
| replug; a bus reset with the cable in does not do it. Under the port
| (verify_usb_midi_replug) the session end leaves usbmidi_up = 1, the unit
| goes on queueing clock and primes EP2 IN with USBCMD.RS clear, and the
| bytes queued while unplugged go out after the next SET_CONFIGURATION.
| How silicon then loses EP2 IN for good is inferred, not measured: a prime
| the controller has not taken survives a flush, and EP2_INIT rewrites the
| queue head of a primed endpoint (the ChipIdea hazard usbaudio.s guards
| EP3 against).
|
| Installed at the same two sites as USB AUDIO's audio_reset_shim and
| audio_sessend_shim (0x4001e91c, the USBSTS.URI handler; 0x4001e952,
| OTGSC.BSVIS session end); with a USB AUDIO module in the remix those
| override these detours and call usbmidi_rx_bus_end themselves.
| The ISR prologue has saved d0-d2/a0-a4; usbmidi_rx_bus_end saves what it
| uses anyway, and a2 (live on the session-end path) is not touched.
|
| Reset: displaced jsr %pc@(0x4001d6b8); moveq #64,%d0; rejoin 0x4001e922.
usbmidi_rx_reset_shim:
    jsr     0x4001d6b8              | displaced: the stock reset handling (flush, tokens, ENDPTCTRL1)
    bsr     usbmidi_rx_bus_end
    moveq   #64,%d0                 | displaced: USBSTS.URI, written back at 0x4001e922
    jmp     0x4001e922

| Session end: displaced movel 0xfc0b0140,%d0 (USBCMD); rejoin 0x4001e958,
| before the stock code clears USBCMD.RS, so the flush runs on a running
| controller.
usbmidi_rx_sessend_shim:
    bsr     usbmidi_rx_bus_end
    movel   0xfc0b0140,%d0          | displaced
    jmp     0x4001e958

| usbmidi_rx_bus_end: EP2 down until the next SET_CONFIGURATION. The senders
| stop queueing (usbmidi_up = 0), the transfer slot is free (tx_busy = 0),
| what was queued for the old session (accumulator and ring) is dropped by
| usbmidi_tx_reset (a stale clock is worth nothing to the next host), and both
| EP2 directions are flushed. Interrupts are masked for the stores, as
| usbmidi.s masks its own queue. Saves everything it uses.
| usbmidi_tx_kick sets tx_busy and runs the encoder with interrupts unmasked;
| a reset or session end in that window is followed by the encoder's EP2 IN
| prime. The flush here at SET_CONFIGURATION cancels it before EP2_INIT.
usbmidi_rx_bus_end:
    lea     %sp@(-16),%sp
    moveml  %d0-%d3,%sp@
    movew   %sr,%d3
    movew   #0x2700,%sr
    clrb    usbmidi_up
    clrb    usbmidi_tx_busy
    jsr     usbmidi_tx_reset
    movew   %d3,%sr
    bsr     usbmidi_rx_ep2_flush
    moveml  %sp@,%d0-%d3
    lea     %sp@(16),%sp
    rts

| usbmidi_rx_ep2_flush: cancel whatever EP2 has primed, both directions. The
| documented ChipIdea sequence, as usbaudio.s's audio_ep3_flush, plus a wait
| for ENDPTPRIME first: a prime the controller has not yet taken is not
| cancelled by a flush. Then ENDPTFLUSH, until it clears; repeated while
| ENDPTSTAT still shows either bit. Every wait is bounded (16 x 65,536
| polls): a controller that never answers must not wedge the USB ISR.
| Then both queue heads' overlay tokens are cleared (a flushed dTD still
| reads ACTIVE) and any EP2 completion is dropped. Clobbers d0-d3.
usbmidi_rx_ep2_flush:
    movel   #EP2_BITS,%d1
    movel   #0x10000,%d3
1:  movel   ENDPTPRIME,%d0
    andl    %d1,%d0
    beqs    2f
    subql   #1,%d3
    bnes    1b
2:  moveq   #16,%d2                 | attempts
3:  movel   %d1,ENDPTFLUSH
    movel   #0x10000,%d3            | polls
4:  movel   ENDPTFLUSH,%d0
    andl    %d1,%d0
    beqs    5f
    subql   #1,%d3
    bnes    4b
5:  movel   ENDPTSTAT,%d0
    andl    %d1,%d0
    beqs    6f                      | neither direction primed: done
    subql   #1,%d2
    bnes    3b
6:  moveq   #0,%d0
    movel   %d0,QH_EP2OUT_TOK
    movel   %d0,QH_EP2IN_TOK
    movel   %d1,EPCOMPLETE          | w1c: no stale EP2 completion
    rts

| usbmidi_rx_prime: usb_midi_rx_prime with a 512-byte token; state = 2.
usbmidi_rx_prime:
    movel   #TD_512,%d0
    movel   %d0,EP2_RX_TD
    movel   #RX_BUF,%d0
    movel   %d0,EP2_RX_TD+4
    lea     EP2_RX_DTD,%a1
    movel   #0xdead0001,%d0         | next-dTD: terminate
    movel   %d0,%a1@
    moveal  QH_PTR_EP2OUT,%a0
    movel   %a1,%a0@(8)
    lea     ENDPTPRIME,%a0
    movel   %a0@,%d0
    moveq   #4,%d1
    orl     %d1,%d0
    movel   %d0,%a0@
    moveq   #2,%d0
    moveb   %d0,usbmidi_rx_state
    rts

| usbmidi_rx_decode: d0 = byte count (a multiple of 4) at RX_BUF. Event
| packets -> midi_rx_enqueue, as usbmidi.s's decoder does, with room made first
| and each 0xF8 timestamped.
| Trashes d0-d5/a0-a3; d5 = the entry SR.
usbmidi_rx_decode:
    lea     RX_BUF,%a2
    lea     usbmidi_rx_cin_len,%a3
    movel   %d0,%d3
    asrl    #2,%d3                  | event count
    blew    8f
    movew   %sr,%d5
3:  mvzb    %a2@,%d0
    moveq   #15,%d1
    andl    %d1,%d0
    mvzb    %a3@(0,%d0:l),%d4       | MIDI bytes in this event
    beqw    5f
    | A channel message (CIN 8..E) or a two- or three-byte system common one
    | (CIN 2, 3) sets or clears the one framer's running status, which DIN's
    | bytes share: it is parsed with DIN's framer state saved and put back
    | (usbmidi_rx_rs_save / _restore). The FIFO's DIN bytes are framed first,
    | unmasked, so the masked part below has little or nothing to drain.
    moveq   #0,%d1
    cmpil   #8,%d0
    bcss    20f
    cmpil   #14,%d0
    bhis    21f
    moveq   #1,%d1
    bras    21f
20: subql   #2,%d0
    cmpil   #1,%d0
    bhis    21f
    moveq   #1,%d1
21: moveb   %d1,usbmidi_rx_wrap
    beqs    4f
22: tstl    FIFO_COUNT
    beqs    4f
    bsr     usbmidi_rx_run_framer
    bras    22b
4:  movew   #0x2700,%sr
    movel   FIFO_COUNT,%d0
    addl    %d4,%d0
    moveq   #32,%d1
    cmpl    %d0,%d1
    bges    6f                      | the event fits
    movew   %d5,%sr
    bsr     usbmidi_rx_run_framer
    bras    4b
6:  bsr     usbmidi_rx_din_owns
    beqs    10f
    addql   #1,usbmidi_rx_dropped   | DIN is clocking: the event is not enqueued
    bras    11f
10: tstb    usbmidi_rx_wrap
    beqs    13f
    bsr     usbmidi_rx_rs_save
13: moveq   #0,%d2
7:  mvzb    %a2@(1,%d2:l),%d0
    cmpil   #0xf8,%d0
    bnes    9f
    movel   DTCN0,%d1
    movel   %d1,%d0
    subl    CLK_T,%d0
    movel   %d0,CLK_DT
    movel   %d1,CLK_T
    movel   %d1,usbmidi_rx_clk_t
    bsr     usbmidi_clk_push
    mvzb    %a2@(1,%d2:l),%d0       | the 0xF8 again
9:  cmpil   #0xf0,%d0
    bnes    12f
    moveq   #1,%d1                  | a SysEx start came in over USB: usbmidi_rx_sysex
    moveb   %d1,usbmidi_rx_sysex    | tells the SysEx consumer where to answer
12: movel   %d0,%sp@-
    jsr     RX_ENQUEUE
    addql   #4,%sp
    addql   #1,%d2
    cmpl    %d4,%d2
    blts    7b
    tstb    usbmidi_rx_wrap
    beqs    11f
    bsr     usbmidi_rx_rs_restore
11: movew   %d5,%sr
5:  addql   #4,%a2
    subql   #1,%d3
    bgtw    3b
8:  rts

| ---- one interval per tick ------------------------------------------------
| The clock handler (0x40005a48) runs in the MIDI task, after the interrupt, and
| takes its interval from CLK_DT. Two ticks in one packet, or a tick that lands
| while the last one still waits for the task, overwrite it: each of them then
| read the last interval, about 0, the long one before it was lost, and the
| tempo jumped. So each USB tick's interval waits in a ring, and
| usbmidi_clk_tick, in the handler's place in the realtime table (0x400d2db8),
| puts the tick's own back into CLK_DT first. A DIN tick puts none in the ring,
| so with the ring empty CLK_DT is the UART interrupt's, as stock.
| Indexes count up and are masked; write - read is how many wait.

| usbmidi_clk_push: at SR 0x2700, d0 = the interval. A gap past CLK_GAP starts
| the ring again (nothing that old still waits), as the handler starts its own;
| a full ring drops its oldest. Trashes d0-d1/a0.
usbmidi_clk_push:
    cmpil   #CLK_GAP,%d0
    bles    1f
    movel   usbmidi_clk_wr,%d1
    movel   %d1,usbmidi_clk_rd
1:  movel   usbmidi_clk_wr,%d1
    andil   #CLK_RING-1,%d1
    lea     usbmidi_clk_ring,%a0
    movel   %d0,%a0@(0,%d1:l:4)
    addql   #1,usbmidi_clk_wr
    movel   usbmidi_clk_wr,%d1
    subl    usbmidi_clk_rd,%d1
    moveq   #CLK_RING,%d0
    cmpl    %d1,%d0
    bges    2f
    addql   #1,usbmidi_clk_rd
2:  rts

| usbmidi_clk_tick: the realtime table's 0xF8 entry, in the MIDI task.
usbmidi_clk_tick:
    movew   %sr,%d1
    movew   #0x2700,%sr
    movel   usbmidi_clk_rd,%d0
    cmpl    usbmidi_clk_wr,%d0
    beqs    1f
    addql   #1,usbmidi_clk_rd
    andil   #CLK_RING-1,%d0
    lea     usbmidi_clk_ring,%a0
    movel   %a0@(0,%d0:l:4),%d0
    movel   %d0,CLK_DT
1:  movew   %d1,%sr
    jmp     CLK_HANDLER

| usbmidi_rx_din_owns: at SR 0x2700, a2 = the event. Z clear (d0 = 1) when
| the event is a clock or transport message and DIN is clocking: CLK_T is not
| the last stamp this decoder wrote and is under CLK_GAP old. A stale foreign
| CLK_T is adopted as ours, so a DTCN0 wrap (2^32 counts, 380 s) cannot make
| a DIN tick from long ago look recent. Trashes d0-d1.
usbmidi_rx_din_owns:
    mvzb    %a2@(1),%d0
    cmpil   #0xf8,%d0
    beqs    1f
    cmpil   #0xfa,%d0
    bcss    3f                      | below 0xFA (0xF2 is checked below)
    cmpil   #0xfc,%d0
    blss    1f                      | 0xFA, 0xFB, 0xFC
    bras    4f
3:  cmpil   #0xf2,%d0
    bnes    4f
1:  movel   CLK_T,%d0
    cmpl    usbmidi_rx_clk_t,%d0
    beqs    4f                      | the last 0xF8 stamped was ours
    movel   DTCN0,%d1
    subl    %d0,%d1                 | the DIN tick's age
    cmpil   #CLK_GAP,%d1
    blss    5f                      | younger than the gap: DIN owns the clock
    movel   %d0,usbmidi_rx_clk_t    | stale: adopt it
4:  moveq   #0,%d0
    rts
5:  moveq   #1,%d0
    rts

| The framer's state between two bytes (0x40092d60..0x40092e28): the running
| status, the "second data byte pending" flag, and a three-byte message's
| status and first data byte, already stored at the message buffer's write
| index. DIN and USB share it, so a USB message parsed between DIN's bytes
| replaced DIN's running status: a USB program change turned every later
| running-status byte from DIN (the OT's own MIDI out over a cable, a synth,
| a sequencer) into a program change, each one a pattern change (#1248).
| At SR 0x2700, so no DIN byte can arrive between the save and the restore.

| usbmidi_rx_rs_drain: the framer run until the FIFO is empty. Trashes d0/a0.
usbmidi_rx_rs_drain:
1:  tstl    FIFO_COUNT
    beqs    2f
    bsr     usbmidi_rx_run_framer
    bras    1b
2:  rts

| usbmidi_rx_rs_save: DIN's bytes so far framed, then the framer's state kept.
| Trashes d0-d1/a0.
usbmidi_rx_rs_save:
    bsr     usbmidi_rx_rs_drain
    movel   RS_STATUS,%d0
    movel   %d0,usbmidi_rx_rs
    movel   RS_PENDING,%d0
    movel   %d0,usbmidi_rx_pend
    movel   MSG_WIDX,%d0
    lea     MSG_BUF,%a0
    moveb   %a0@(0,%d0:l),%d1
    moveb   %d1,usbmidi_rx_part
    moveb   %a0@(1,%d0:l),%d1
    moveb   %d1,usbmidi_rx_part+1
    rts

| usbmidi_rx_rs_restore: the USB message framed, then DIN's state put back,
| its half-received message at the new write index. A DIN SysEx in progress
| (running status 0xF0) is left as stock leaves it: ended by the status byte.
| Trashes d0-d1/a0.
usbmidi_rx_rs_restore:
    bsr     usbmidi_rx_rs_drain
    movel   usbmidi_rx_rs,%d0
    cmpil   #0xf0,%d0
    beqs    9f
    movel   %d0,RS_STATUS
    movel   usbmidi_rx_pend,%d0
    movel   %d0,RS_PENDING
    beqs    9f
    movel   MSG_WIDX,%d0
    lea     MSG_BUF,%a0
    moveb   usbmidi_rx_part,%d1
    moveb   %d1,%a0@(0,%d0:l)
    moveb   usbmidi_rx_part+1,%d1
    moveb   %d1,%a0@(1,%d0:l)
9:  rts

| usbmidi_rx_run_framer: one pass of the framer, entered as its interrupt
| would: the long exception frame (format 4, vector 0x64, the current SR)
| over a return address, so its rte lands on the rts. Pops one FIFO byte.
usbmidi_rx_run_framer:
    movew   %sr,%d0
    mvzw    %d0,%d0
    oril    #0x41900000,%d0
    lea     1f,%a0
    movel   %a0,%sp@-
    movel   %d0,%sp@-
    jmp     FRAMER
1:  rts

    .balign 2
usbmidi_rx_cin_len:
    .byte   0,0,2,3,3,1,2,3,3,3,3,3,2,2,3,1
usbmidi_rx_state: .byte 0
usbmidi_rx_sysex: .byte 0           | 1 = an F0 arrived over USB since the last read-and-clear (modules/screen)
    .balign 4
usbmidi_rx_errs:  .long 0
usbmidi_rx_snap:  .long 0           | ENDPTCOMPLETE's EP2 bits as read by the current usb_isr entry
usbmidi_rx_clk_t: .long 0           | DTCN0 at the last 0xF8 this decoder stamped
usbmidi_clk_wr:   .long 0           | intervals put in the ring, and taken (usbmidi_clk_push)
usbmidi_clk_rd:   .long 0
usbmidi_clk_ring: .fill CLK_RING,4,0
usbmidi_rx_dropped: .long 0         | USB clock and transport events dropped while DIN clocked
usbmidi_rx_rs:    .long 0           | DIN's framer state across a USB message (usbmidi_rx_rs_save)
usbmidi_rx_pend:  .long 0
usbmidi_rx_part:  .byte 0,0         | a half-received three-byte message: status, first data byte
usbmidi_rx_wrap:  .byte 0           | 1: this event changes the running status
    .balign 4


| ======================================================================
| DISK MODE pause (#1256)
| ======================================================================
| Stock's dormant USB-MIDI buffers sit inside the mass-storage read buffer:
| the SCSI worker (0x4001ee30) serves a READ through one linear buffer from
| 0x4ecb8000, and the encoder's packets (0x4ecc8000) and RX_BUF (0x4ecc9000)
| are 64 and 68 KB into it. A READ longer than 128 sectors stages card bytes
| there, and a packet encoded before the DMA sends them replaces them: a
| clock tick tore the first word of 64 KB blocks read in DISK MODE.
| So while the medium is the host's (MSC_MEDIUM, set by 0x4001eb44) nothing
| is queued (usbmidi_tx_disk counts it), nothing is encoded, EP2 completions
| are not handled and RX is not primed. Entry drops the queue and flushes EP2;
| exit re-primes RX. Host writes use two 64 KB banks at 0x4ec98000, below both.
|
| Displaced: movel %sp@(4),%d0 ; movel %d0,0x460bb422 (the flags of the
| store are re-made with tstl before the rejoin at 0x4001eb4e, a beqs).
    .global usbmidi_medium_shim
usbmidi_medium_shim:
    movel   %sp@(4),%d0
    movel   %d0,MSC_MEDIUM          | displaced: the gates read this from here on
    lea     %sp@(-24),%sp
    moveml  %d0-%d3/%a0-%a1,%sp@
    tstb    usbmidi_up
    beqs    9f                      | no session: nothing to pause or resume
    movew   %sr,%d3
    movew   #0x2700,%sr
    clrb    usbmidi_tx_busy
    tstl    %d0
    beqs    5f
    jsr     usbmidi_tx_reset        | entry: what was queued is dropped
    movew   %d3,%sr
    bsr     usbmidi_rx_ep2_flush    | ... and both EP2 directions flushed
    bras    9f
5:  mvzb    usbmidi_rx_state,%d0    | exit: RX primed as SET_CONFIGURATION left it
    beqs    6f
    bsr     usbmidi_rx_prime        | high speed: 512-byte dTD
    bras    7f
6:  pea     RX_BUF                  | full speed: the firmware's own 64-byte prime
    jsr     EP2_RX_PRIME
    addql   #4,%sp
7:  movew   %d3,%sr
9:  moveml  %sp@,%d0-%d3/%a0-%a1
    lea     %sp@(24),%sp
    tstl    %d0                     | the displaced store's flags
    jmp     0x4001eb4e

| usbmidi_disk_flush: usbmidi_rx_ep2_flush with d0-d3 saved, for callers that
| keep values there.
usbmidi_disk_flush:
    lea     %sp@(-16),%sp
    moveml  %d0-%d3,%sp@
    bsr     usbmidi_rx_ep2_flush
    moveml  %sp@,%d0-%d3
    lea     %sp@(16),%sp
    rts
