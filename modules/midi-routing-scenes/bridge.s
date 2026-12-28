/* MIDI Scenes has its own sequencer CC loop. Keep it unchanged and qualify
 * its producer: a T1..T8 track's scene CCs stay inside (its channel is only
 * a stand-in); every other sender continues through USB MIDI untouched.
 * The manifest pins scenes.s.
 */
    .text
    .global lb_scenes_send, lb_scenes_dest
lb_scenes_send:
    lea -60(%sp),%sp
    movem.l %d0-%d7/%a0-%a6,(%sp)
    move.l 60(%sp),%d0
    cmpi.l #scn_ccnote,%d0
    bcs.s .ordinary
    cmpi.l #scn_clear,%d0
    bcc.s .ordinary
    move.l 64(%sp),%d2
    cmpi.l #3,%d2
    bne.s .ordinary
    move.l 68(%sp),%a0
    moveq #0,%d0
    move.b (%a0),%d0
    andi.l #0xf0,%d0
    cmpi.l #0xb0,%d0
    bne.s .ordinary
    bsr.w lb_scenes_dest
    move.l 64(%sp),%d2
    move.l 68(%sp),%a0
    jsr lb_packet
    movem.l (%sp),%d0-%d7/%a0-%a6
    lea 60(%sp),%sp
    rts
.ordinary:
    movem.l (%sp),%d0-%d7/%a0-%a6
    lea 60(%sp),%sp
    jmp usbmidi_send_shim

/* d7 = source MIDI track; d6 = route: the applied cache, which sends a
 * T1..T8 track's scene CCs to its target and every other track's out. */
lb_scenes_dest:
    moveq #-1,%d6
    rts
